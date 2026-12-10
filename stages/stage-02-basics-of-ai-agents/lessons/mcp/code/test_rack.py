import contextlib
import io
import json
import subprocess
import sys
import unittest
from unittest import mock

import client

NS = client.NS
META = {NS + "protocolVersion": client.VERSION, NS + "clientCapabilities": {}}


def request(method, id=1, meta=META, **params):
    if meta is not None:
        params["_meta"] = meta
    return {"jsonrpc": "2.0", "id": id, "method": method, "params": params}


def exchange(*messages):
    """Start the server, send every line, close stdin, return (replies, process)."""
    text = "".join((m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages)
    done = subprocess.run(client.SERVER, input=text, capture_output=True,
                          encoding="utf-8", timeout=10)
    return [json.loads(line) for line in done.stdout.splitlines()], done


def code(message):
    return exchange(message)[0][0]["error"]["code"]


def call(args, name="find_jar"):
    return exchange(request("tools/call", name=name, arguments=args))[0][0]


class ServerTests(unittest.TestCase):
    def test_discover_and_list_fields(self):
        replies, _ = exchange(request("server/discover"), request("tools/list", id="b"))
        self.assertEqual([r["id"] for r in replies], [1, "b"])
        for reply in replies:
            result = reply["result"]
            self.assertEqual(result["resultType"], "complete")
            self.assertEqual(result["cacheScope"], "public")
            self.assertIsInstance(result["ttlMs"], int)
            self.assertIn("name", result["_meta"][NS + "serverInfo"])
        self.assertEqual(replies[0]["result"]["supportedVersions"], [client.VERSION])
        self.assertEqual(replies[0]["result"]["capabilities"], {"tools": {}})
        self.assertEqual(replies[1]["result"]["tools"][0]["inputSchema"]["type"], "object")

    def test_good_call(self):
        result = call({"spice": "cumin"})["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["content"], [{"type": "text", "text": "cumin: shelf 2, 40 g"}])

    def test_tool_execution_errors(self):
        for args in ({"spice": "saffron"}, {"spice": 3}, {"spice": ["cumin"]}, {},
                     {"spice": "cumin", "extra": 1}):
            self.assertTrue(call(args)["result"]["isError"], args)

    def test_protocol_errors(self):
        self.assertEqual(call({}, name="order_spice")["error"]["code"], -32602)
        self.assertEqual(call("cumin")["error"]["code"], -32602)
        self.assertNotEqual(call({}, name="order_spice")["error"]["message"],
                            call("cumin")["error"]["message"])
        self.assertEqual(code(request("resources/list")), -32601)
        self.assertEqual(code(request("tools/list", meta=None)), -32602)
        for key in META:
            partial = {k: v for k, v in META.items() if k != key}
            self.assertEqual(code(request("tools/list", meta=partial)), -32602)

    def test_unsupported_version(self):
        meta = {**META, NS + "protocolVersion": "2025-11-25"}
        error = exchange(request("tools/list", meta=meta))[0][0]["error"]
        self.assertEqual(error["code"], -32022)
        self.assertEqual(error["data"], {"supported": [client.VERSION],
                                         "requested": "2025-11-25"})

    def test_initialize_names_supported_versions(self):
        error = exchange(request("initialize", meta=None))[0][0]["error"]
        self.assertIn(client.VERSION, error["message"])

    def test_bad_input_gets_an_error_without_id(self):
        for line, expected in (("not json", -32700), ("[]", -32600),
                               ('{"jsonrpc":"2.0","id":null,"method":"tools/list"}', -32600),
                               ('{"jsonrpc":"1.0","method":"tools/list"}', -32600)):
            reply = exchange(line)[0][0]
            self.assertEqual(reply["error"]["code"], expected, line)
            self.assertNotIn("id", reply)

    def test_invalid_request_echoes_a_readable_id(self):
        for fields in ({"jsonrpc": "1.0", "id": 1, "method": "tools/list"},
                       {"jsonrpc": "2.0", "id": "a", "method": 5},
                       {"id": 7}):
            reply = exchange(fields)[0][0]
            self.assertEqual(reply["error"]["code"], -32600, fields)
            self.assertEqual(reply["id"], fields["id"])

    def test_unknown_cursor(self):
        error = exchange(request("tools/list", cursor="bogus"))[0][0]["error"]
        self.assertEqual(error["code"], -32602)

    def test_no_state_between_requests(self):
        replies, _ = exchange(request("tools/list"), request("tools/list", id=2, meta=None))
        self.assertEqual(replies[1]["error"]["code"], -32602)

    def test_notification_stderr_and_clean_exit(self):
        replies, done = exchange({"jsonrpc": "2.0", "method": "notifications/cancelled",
                                  "params": {"requestId": 9}})
        self.assertEqual(replies, [])
        self.assertIn("ready", done.stderr)
        self.assertEqual(done.returncode, 0)


class ClientTests(unittest.TestCase):
    def run_with(self, answer):
        host = client.Client()
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                seen = client.run(host, ask=answer)
        finally:
            host.close()
        self.assertEqual(host.proc.returncode, 0)
        return seen, out.getvalue()

    def test_notifications_are_skipped_while_waiting(self):
        fake = ("import json, sys\n"
                "sys.stdin.readline()\n"
                "print(json.dumps({'jsonrpc': '2.0', 'method': 'notifications/progress'}))\n"
                "print(json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': {}}), flush=True)\n")
        with mock.patch.object(client, "SERVER", [sys.executable, "-B", "-c", fake]):
            host = client.Client()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(host.request("tools/list")["id"], 1)
        finally:
            host.close()

    def test_refusal_sends_no_tool_call(self):
        seen, log = self.run_with(lambda prompt: "")
        self.assertEqual({s["outcome"] for s in seen}, {"declined by user"})
        self.assertNotIn('"method": "tools/call"', log)

    def test_end_of_input_counts_as_no(self):
        def closed(prompt):
            raise EOFError
        self.assertNotIn('"method": "tools/call"', self.run_with(closed)[1])

    def test_approval_shows_both_failure_kinds(self):
        seen, log = self.run_with(lambda prompt: "y")
        self.assertEqual([s["outcome"] for s in seen], ["ok", "tool error", "protocol error"])
        self.assertEqual(log.count('"method": "tools/call"'), 3)


if __name__ == "__main__":
    unittest.main()
