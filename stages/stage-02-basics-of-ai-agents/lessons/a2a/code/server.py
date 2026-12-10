"""Sign-engraving agent, a small part of A2A 1.0 over JSON-RPC.

Teaching code: no authentication or authorisation, plain HTTP, localhost only.
"""
import json
import math
import re
import socket
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

CARD_PATH = "/.well-known/agent-card.json"
MAX_BODY, MAX_WORDING, MAX_CONTEXT_ID = 16 * 1024, 20, 128
MAX_DRAIN = 1024 * 1024  # most bytes read and thrown away from a refused request
PRICES = {"brass": 48, "oak": 30}
REASONS = {-32001: "TASK_NOT_FOUND", -32003: "PUSH_NOTIFICATION_NOT_SUPPORTED",
           -32004: "UNSUPPORTED_OPERATION", -32005: "CONTENT_TYPE_NOT_SUPPORTED",
           -32009: "VERSION_NOT_SUPPORTED"}
UNSUPPORTED = {"SendStreamingMessage": -32004, "SubscribeToTask": -32004,
               "GetExtendedAgentCard": -32004,
               **{f"{verb}TaskPushNotificationConfig": -32003
                  for verb in ("Create", "Get", "Delete")},
               "ListTaskPushNotificationConfigs": -32003}


class RpcError(Exception):
    pass  # raised as RpcError(code, text)


def require(ok, text, code=-32602):
    if not ok:
        raise RpcError(code, text)


def card(base):
    skill = {"id": "engrave-plate", "name": "Engrave a plate", "tags": ["engraving"],
             "description": f"Up to {MAX_WORDING} characters, on brass or oak."}
    interface = {"url": base + "/rpc", "protocolBinding": "JSONRPC", "protocolVersion": "1.0"}
    return {"name": "engraving-desk", "description": "Engraves short wording on a door plate.",
            "version": "0.1.0", "supportedInterfaces": [interface], "skills": [skill],
            "capabilities": {"streaming": False, "pushNotifications": False},
            "defaultInputModes": ["text/plain"],
            "defaultOutputModes": ["text/plain", "application/json"]}


def set_status(task, state, text=None):
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    task["status"] = {"state": state, "timestamp": now}
    if text:
        task["status"]["message"] = {
            "messageId": str(uuid.uuid4()), "role": "ROLE_AGENT", "parts": [{"text": text}],
            "taskId": task["id"], "contextId": task["contextId"]}


def read_message(params):
    """Check an incoming message; return it with its first text."""
    msg = params.get("message")
    require(isinstance(msg, dict), "message is required")
    require(isinstance(msg.get("messageId"), str) and msg["messageId"], "messageId is required")
    require(msg.get("role") == "ROLE_USER", "role must be ROLE_USER")
    require(isinstance(msg.get("parts"), list) and msg["parts"], "parts is required")
    for part in msg["parts"]:
        require(isinstance(part, dict), "each part must be an object")
        require(not {"data", "url", "raw"} & part.keys(), "only text is accepted", -32005)
        require(isinstance(part.get("text"), str) and part["text"].strip(), "text is empty")
    for key in ("taskId", "contextId"):
        require(key not in msg or (isinstance(msg[key], str) and msg[key]),
                f"{key} must be a non-empty string")
    require(len(msg.get("contextId", "")) <= MAX_CONTEXT_ID, "contextId is too long")
    return msg, msg["parts"][0]["text"].strip()


class Desk:
    def __init__(self):
        self.tasks, self.wording = {}, {}
        self.seen = {}  # (taskId sent or None, messageId) -> task id, for repeats
        self.lock = threading.Lock()

    def find(self, task_id):
        require(isinstance(task_id, str) and task_id, "task id must be a string")
        require(task_id in self.tasks, "Task not found", -32001)
        return self.tasks[task_id]

    def send(self, params):
        msg, text = read_message(params)
        key = (msg.get("taskId"), msg["messageId"])
        task_id = msg.get("taskId") or self.seen.get(key)
        if task_id is None:  # new order: the server makes the task id
            # There is no authentication, so a contextId chosen by the client
            # is accepted as it is and has no owner.
            task = {"id": str(uuid.uuid4()),
                    "contextId": msg.get("contextId") or str(uuid.uuid4())}
            self.tasks[task["id"]], self.wording[task["id"]] = task, text
            self.seen[key] = task["id"]
            if len(text) > MAX_WORDING:
                set_status(task, "TASK_STATE_REJECTED", f"Limit: {MAX_WORDING} characters.")
            else:
                set_status(task, "TASK_STATE_INPUT_REQUIRED", "brass or oak?")
            return {"task": task}
        task = self.find(task_id)
        require(msg.get("contextId", task["contextId"]) == task["contextId"],
                "contextId does not match the task")
        if key in self.seen:  # a repeated message changes nothing
            return {"task": task}
        require(task["status"]["state"] not in
                ("TASK_STATE_COMPLETED", "TASK_STATE_REJECTED"), "Task is finished", -32004)
        self.seen[key] = task["id"]
        material = text.lower()
        if material not in PRICES:
            set_status(task, "TASK_STATE_INPUT_REQUIRED", "Accepted: brass or oak.")
        else:
            order = {"wording": self.wording[task["id"]], "material": material,
                     "price": PRICES[material]}
            task["artifacts"] = [{"artifactId": "plate-order", "parts": [{"data": order}]}]
            set_status(task, "TASK_STATE_COMPLETED")
        return {"task": task}

    def call(self, method, params):
        require(method not in UNSUPPORTED, "Not supported", UNSUPPORTED.get(method))
        require(method in ("SendMessage", "GetTask"), "Method not found", -32601)
        require(isinstance(params, dict), "params must be an object")
        if method == "SendMessage":
            return self.send(params)
        return self.find(params.get("id"))  # the Task itself, no wrapper


def finite(text):
    number = float(text)
    if not math.isfinite(number):
        raise ValueError("not a finite number")
    return number


def parse(raw):
    try:
        req = json.loads(raw.decode("utf-8"), parse_float=finite, parse_constant=finite)
    except (ValueError, RecursionError):
        raise RpcError(-32700, "Parse error")
    try:  # an unpaired \ud800-style escape cannot be written as UTF-8
        json.dumps(req, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        raise RpcError(-32600, "Invalid text")
    return req


class Handler(BaseHTTPRequestHandler):
    timeout = 5  # seconds; drops a client that stops sending

    def log_message(self, *args):
        pass

    def reply(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def refuse(self, status):
        """Answer first, then discard some of the body so the answer can be read.

        Closing with unread data can reset the connection and lose the reply.
        """
        self.send_error(status)
        try:
            self.connection.shutdown(socket.SHUT_WR)
            left, deadline = MAX_DRAIN, time.monotonic() + self.timeout
            while left > 0 and time.monotonic() < deadline:
                chunk = self.rfile.read1(min(left, 65536))
                if not chunk:
                    break
                left -= len(chunk)
        except OSError:
            pass  # the client has gone or stopped sending

    def do_GET(self):
        if self.path != CARD_PATH:
            return self.send_error(404)
        self.reply(card(self.server.base))

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if not (length.isascii() and length.isdigit()):
            return self.refuse(411)
        if len(length) > 9 or int(length) > MAX_BODY:
            return self.refuse(413)
        raw = self.rfile.read(int(length))
        path, _, query = self.path.partition("?")
        if path != "/rpc":
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        version = (self.headers.get("A2A-Version")
                   or parse_qs(query).get("A2A-Version", [""])[0])
        out = {"jsonrpc": "2.0", "id": None}
        try:
            req = parse(raw)
            require(isinstance(req, dict) and req.get("jsonrpc") == "2.0"
                    and isinstance(req.get("method"), str)
                    and type(req.get("id")) in (str, int), "Invalid request", -32600)
            out["id"] = req["id"]
            require(re.fullmatch(r"1\.0(\.[0-9]+)?", version), "Use A2A-Version 1.0", -32009)
            with self.server.desk.lock:  # one request at a time touches the tasks
                out["result"] = self.server.desk.call(req["method"], req.get("params"))
        except RpcError as err:
            code, text = err.args
            out["error"] = {"code": code, "message": text}
            if code in REASONS:
                out["error"]["data"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo",
                                         "reason": REASONS[code], "domain": "a2a-protocol.org"}]
        except Exception:
            out["error"] = {"code": -32603, "message": "Internal error"}
        self.reply(out)


def start():
    """Serve on a free port of 127.0.0.1 in a background thread."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.desk = Desk()
    server.base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
