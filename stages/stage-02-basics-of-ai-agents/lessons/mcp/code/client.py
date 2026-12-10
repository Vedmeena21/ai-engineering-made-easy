"""Teaching subset of an MCP stdio client, with a scripted stand-in for the model."""
import json
import subprocess
import sys
from pathlib import Path

NS = "io.modelcontextprotocol/"
VERSION = "2026-07-28"
SERVER = [sys.executable, "-B", str(Path(__file__).with_name("server.py"))]
# Prepared tool choices. A real host would get these from a language model.
SCRIPT = [("find_jar", {"spice": "cumin"}),
          ("find_jar", {"spice": "saffron"}),   # tool execution error
          ("order_spice", {"spice": "cumin"})]  # protocol error


class Client:
    def __init__(self):
        self.proc = subprocess.Popen(SERVER, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, encoding="utf-8")
        self.last_id = 0

    def request(self, method, params=None, version=VERSION):
        self.last_id += 1
        meta = {NS + "protocolVersion": version, NS + "clientCapabilities": {},
                NS + "clientInfo": {"name": "rack-client", "version": "0.1"}}
        line = json.dumps({"jsonrpc": "2.0", "id": self.last_id, "method": method,
                           "params": {**(params or {}), "_meta": meta}})
        print(">>", line, flush=True)
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()
        while True:
            reply = json.loads(self.proc.stdout.readline())
            # Server text is untrusted: json.dumps escapes terminal control characters.
            print("<<", json.dumps(reply), flush=True)
            if "id" in reply or "method" not in reply:  # not a notification
                break
        if reply.get("id") != self.last_id:
            raise RuntimeError("reply id does not match the request")
        if "result" in reply and reply["result"].get("resultType", "complete") != "complete":
            raise RuntimeError("unsupported resultType")
        return reply

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()


def confirm(name, args, tool, ask=input):
    """Safety check: nothing is sent unless the person types y."""
    print("Tool call requested:", json.dumps(name), "arguments:", json.dumps(args))
    if tool:  # the description and annotations are the server's claims, not facts
        print("Server's own description (untrusted):", json.dumps(tool.get("description", "")))
    else:
        print("Warning: this tool is not in the server's list.")
    try:
        return ask("Send it? [y/N] ").strip().lower() == "y"
    except EOFError:
        return False


def run(client, ask=input):
    reply = client.request("server/discover", version="2025-11-25")  # old on purpose
    error = reply.get("error", {})
    if error.get("code") != -32022 or VERSION not in error["data"]["supported"]:
        raise RuntimeError("no shared protocol version")
    found = client.request("server/discover")["result"]
    if "tools" not in found["capabilities"]:
        raise RuntimeError("server did not declare tools")
    tools = {t["name"]: t for t in client.request("tools/list")["result"]["tools"]}
    seen = []  # what a host would hand back to the model, kept as plain data
    for name, args in SCRIPT:
        if not confirm(name, args, tools.get(name), ask):
            seen.append({"tool": name, "outcome": "declined by user"})
            continue
        reply = client.request("tools/call", {"name": name, "arguments": args})
        if "error" in reply:
            seen.append({"tool": name, "outcome": "protocol error",
                         "untrusted_text": reply["error"]["message"]})
        else:
            result = reply["result"]
            seen.append({"tool": name,
                         "outcome": "tool error" if result.get("isError") else "ok",
                         "untrusted_text": [b["text"] for b in result["content"]
                                            if b["type"] == "text"]})
    return seen


if __name__ == "__main__":
    client = Client()
    try:
        for item in run(client):
            print("for the model:", json.dumps(item))
    finally:
        client.close()
