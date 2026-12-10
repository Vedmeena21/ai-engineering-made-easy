"""Teaching subset of an MCP stdio server (spec 2026-07-28). Not a full implementation."""
import json
import sys

NS = "io.modelcontextprotocol/"


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        self.body = {"code": code, "message": message}
        if data is not None:
            self.body["data"] = data


VERSION = "2026-07-28"
INFO = {"name": "spice-rack", "version": "0.1"}
RACK = {"cumin": (2, 40), "paprika": (1, 5)}  # spice: (shelf, grams)
CACHE = {"ttlMs": 60000, "cacheScope": "public"}
TOOL = {
    "name": "find_jar",
    "description": "Report the shelf and weight of one spice jar.",
    "inputSchema": {"type": "object", "properties": {"spice": {"type": "string"}},
                    "required": ["spice"], "additionalProperties": False},
    "annotations": {"readOnlyHint": True},  # a hint only, never a guarantee
}


def find_jar(args):
    spice = args.get("spice")
    ok = set(args) == {"spice"} and isinstance(spice, str) and spice in RACK
    if ok:
        text = "%s: shelf %d, %d g" % (spice, *RACK[spice])
    else:  # the call reached the tool and failed: say what to change
        text = "Send only 'spice', one of: " + ", ".join(RACK)
    return {"content": [{"type": "text", "text": text}], "isError": not ok}


def dispatch(method, params):
    if method == "initialize":  # the older handshake
        raise RpcError(-32601, "No initialize here. Supported versions: " + VERSION)
    meta = params.get("_meta") if isinstance(params, dict) else None
    if not (isinstance(meta, dict)
            and isinstance(meta.get(NS + "protocolVersion"), str)
            and isinstance(meta.get(NS + "clientCapabilities"), dict)):
        raise RpcError(-32602, "params._meta needs protocolVersion and clientCapabilities")
    if meta[NS + "protocolVersion"] != VERSION:
        raise RpcError(-32022, "Unsupported protocol version",
                       {"supported": [VERSION], "requested": meta[NS + "protocolVersion"]})
    if method == "server/discover":
        return {"supportedVersions": [VERSION], "capabilities": {"tools": {}}, **CACHE}
    if method == "tools/list":
        if "cursor" in params:  # one page only, so no cursor was ever issued
            raise RpcError(-32602, "Unknown cursor")
        return {"tools": [TOOL], **CACHE}
    if method == "tools/call":
        args = params.get("arguments", {})
        if params.get("name") != TOOL["name"]:
            raise RpcError(-32602, "Unknown tool")
        if not isinstance(args, dict):
            raise RpcError(-32602, "arguments must be an object")
        return find_jar(args)
    raise RpcError(-32601, "Method not found")


def handle(line):
    """Return the reply for one input line, or None when no reply is due."""
    reply = {"jsonrpc": "2.0"}
    try:
        try:
            msg = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            raise RpcError(-32700, "Parse error")
        if isinstance(msg, dict) and type(msg.get("id")) in (str, int):
            reply["id"] = msg["id"]  # echoed on errors too, once it can be read
        if not (isinstance(msg, dict) and msg.get("jsonrpc") == "2.0"
                and isinstance(msg.get("method"), str)):
            raise RpcError(-32600, "Invalid request")
        if "id" not in msg:
            return None  # a notification is never answered
        if "id" not in reply:
            raise RpcError(-32600, "id must be a string or an integer")
        result = dispatch(msg["method"], msg.get("params"))
        reply["result"] = {"resultType": "complete", **result,
                           "_meta": {NS + "serverInfo": INFO}}
    except RpcError as error:
        reply["error"] = error.body
    return reply


if __name__ == "__main__":
    print("spice-rack ready", file=sys.stderr, flush=True)  # logs never go to stdout
    for line in sys.stdin.buffer:  # ends when the client closes stdin
        reply = handle(line)
        if reply:
            print(json.dumps(reply), flush=True)  # one message per line
