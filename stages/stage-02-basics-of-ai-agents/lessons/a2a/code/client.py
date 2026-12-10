"""Order a door plate from the engraving agent.

Run: python3 -B client.py [--wire]   (--wire prints the JSON sent and received)
"""
import http.client
import json
import sys
import uuid
from urllib.parse import urlsplit

import server

WIRE = False


def show(title, data=None):
    if WIRE:
        print(title)
        if data is not None:
            print(json.dumps(data, indent=2))



def http_json(method, url, body=None, headers=None):
    parts = urlsplit(url)  # http.client follows no redirects and uses no proxy
    conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
    try:
        sent = "".join(f"\n{name}: {value}" for name, value in (headers or {}).items())
        show(f">>> {method} {url}{sent}", json.loads(body) if body else None)
        conn.request(method, parts.path, body, headers or {})
        reply = conn.getresponse()
        if reply.status != 200:
            raise RuntimeError(f"HTTP {reply.status} from {url}")
        data = json.loads(reply.read(64 * 1024))
        show(f"<<< HTTP {reply.status}", data)
        return data
    finally:
        conn.close()


def pick_interface(card_url, card):
    """Take JSONRPC 1.0 on the card's own host and port (this example's caution)."""
    for item in card["supportedInterfaces"]:
        if (item["protocolBinding"], item["protocolVersion"]) == ("JSONRPC", "1.0") \
                and urlsplit(item["url"])[:2] == urlsplit(card_url)[:2]:
            return item
    raise RuntimeError("no usable interface on the card")


def rpc(interface, method, params, version="1.0"):
    if "tenant" in interface:
        params = {**params, "tenant": interface["tenant"]}
    headers = {"Content-Type": "application/json", **({"A2A-Version": version} if version else {})}
    body = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method, "params": params}
    return http_json("POST", interface["url"], json.dumps(body), headers)


def result(reply):
    if "error" in reply:
        raise RuntimeError(f"{reply['error']['code']} {reply['error']['message']}")
    return reply["result"]


def error_code(reply):
    if "error" not in reply:
        raise RuntimeError("expected an error reply")
    return reply["error"]["code"]


def message(text, task=None):
    msg = {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": text}]}
    if task:
        msg.update(taskId=task["id"], contextId=task["contextId"])
    return {"message": msg}


def order(interface, wording, ask):
    """Place one order, answering up to three questions; return the task."""
    got = result(rpc(interface, "SendMessage", message(wording)))
    for _ in range(3):
        if "task" not in got:
            raise RuntimeError("the agent replied with a message, not a task")
        task = got["task"]
        if task["status"]["state"] != "TASK_STATE_INPUT_REQUIRED":
            break
        answer = ask(task["status"]["message"]["parts"][0]["text"])
        got = result(rpc(interface, "SendMessage", message(answer, task)))
    return got["task"]


def demo(base, ask):
    card_url = base + server.CARD_PATH
    card = http_json("GET", card_url)
    print("Agent's own claim (untrusted):", repr(card["skills"][0]["description"]))
    interface = pick_interface(card_url, card)
    task = order(interface, "The Okafors", ask)
    stored = result(rpc(interface, "GetTask", {"id": task["id"]}))
    print("Stored state:", stored["status"]["state"])
    for artifact in stored.get("artifacts", []):
        print("Artifact:", artifact["parts"][0]["data"])
    refused = order(interface, "The Okafor family and their two cats", ask)
    print("Second order:", refused["status"]["state"])
    if stored["status"]["state"] == "TASK_STATE_COMPLETED":
        print("Message to a finished task:",
              error_code(rpc(interface, "SendMessage", message("oak", task))))
    old = rpc(interface, "GetTask", {"id": task["id"]}, version=None)
    print("No version header:", error_code(old))


if __name__ == "__main__":
    WIRE = "--wire" in sys.argv[1:]
    running = server.start()
    try:
        demo(running.base, lambda question: input(f"Agent asks: {question} ").strip() or "?")
    finally:
        running.shutdown()
        running.server_close()
