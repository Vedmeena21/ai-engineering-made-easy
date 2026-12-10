import contextlib
import http.client
import io
import json
import unittest
from unittest import mock

import client
import server


class SignTests(unittest.TestCase):
    def setUp(self):
        self.running = server.start()
        self.addCleanup(self.running.server_close)
        self.addCleanup(self.running.shutdown)
        self.url = self.running.base + server.CARD_PATH
        self.card = client.http_json("GET", self.url)
        self.iface = client.pick_interface(self.url, self.card)

    def send(self, params, method="SendMessage", **kw):
        return client.rpc(self.iface, method, params, **kw)

    def new_task(self, text="Number 7"):
        return self.send(client.message(text))["result"]["task"]

    def code(self, reply):
        return reply["error"]["code"]

    def raw(self, body, headers=None, path="/rpc"):
        """POST raw bytes; return (HTTP status, parsed JSON or None)."""
        conn = http.client.HTTPConnection("127.0.0.1", self.running.server_address[1], timeout=5)
        self.addCleanup(conn.close)
        base = {"A2A-Version": "1.0", "Content-Type": "application/json"}
        conn.request("POST", path, body, {**base, **(headers or {})})
        reply = conn.getresponse()
        data = reply.read()
        return reply.status, json.loads(data) if reply.status == 200 else None

    def test_bound_to_loopback(self):
        self.assertEqual(self.running.server_address[0], "127.0.0.1")

    def test_card_fields(self):
        for key in ("name", "description", "supportedInterfaces", "version", "capabilities",
                    "defaultInputModes", "defaultOutputModes", "skills"):
            self.assertIn(key, self.card)
        self.assertEqual(self.iface["protocolVersion"], "1.0")
        self.assertEqual(self.card["capabilities"],
                         {"streaming": False, "pushNotifications": False})
        for key in ("id", "name", "description", "tags"):
            self.assertTrue(self.card["skills"][0][key])
        self.assertNotIn("securitySchemes", self.card)

    def test_client_refuses_other_origin_and_version(self):
        for change in ({"url": "http://127.0.0.1:1/rpc"}, {"protocolVersion": "0.3"}):
            card = {"supportedInterfaces": [{**self.iface, **change}]}
            with self.assertRaises(RuntimeError):
                client.pick_interface(self.url, card)

    def test_input_required_then_completed_then_get(self):
        task = self.new_task()
        self.assertEqual(task["status"]["state"], "TASK_STATE_INPUT_REQUIRED")
        self.assertEqual(task["status"]["message"]["role"], "ROLE_AGENT")
        self.assertEqual(task["status"]["message"]["parts"], [{"text": "brass or oak?"}])
        self.assertRegex(task["status"]["timestamp"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        done = self.send(client.message("Brass", task))["result"]["task"]
        self.assertEqual((done["id"], done["contextId"]), (task["id"], task["contextId"]))
        self.assertEqual(done["status"]["state"], "TASK_STATE_COMPLETED")
        self.assertEqual(done["artifacts"][0]["parts"][0]["data"],
                         {"wording": "Number 7", "material": "brass", "price": 48})
        self.assertEqual(self.send({"id": task["id"]}, "GetTask")["result"], done)

    def test_unknown_material_stays_input_required(self):
        task = self.new_task()
        again = self.send(client.message("steel", task))["result"]["task"]
        self.assertEqual(again["status"]["state"], "TASK_STATE_INPUT_REQUIRED")
        self.assertIn("brass or oak", again["status"]["message"]["parts"][0]["text"])
        self.assertNotIn("artifacts", again)

    def test_rejected_at_21_characters(self):
        self.assertEqual(self.new_task("x" * 20)["status"]["state"], "TASK_STATE_INPUT_REQUIRED")
        task = self.new_task("x" * 21)
        self.assertEqual(task["status"]["state"], "TASK_STATE_REJECTED")
        self.assertTrue(task["status"]["message"]["parts"][0]["text"])
        self.assertEqual(self.code(self.send(client.message("oak", task))), -32004)

    def test_context_rules(self):
        own = client.message("Number 7")
        own["message"]["contextId"] = "job-1"
        task = self.send(own)["result"]["task"]
        self.assertEqual(task["contextId"], "job-1")
        wrong = client.message("oak", {"id": task["id"], "contextId": "job-2"})
        self.assertEqual(self.code(self.send(wrong)), -32602)
        only_task_id = client.message("oak")
        only_task_id["message"]["taskId"] = task["id"]
        self.assertEqual(self.send(only_task_id)["result"]["task"]["contextId"], "job-1")

    def test_unknown_task(self):
        reply = self.send({"id": "nope"}, "GetTask")
        self.assertEqual(self.code(reply), -32001)
        self.assertEqual(reply["error"]["data"][0]["reason"], "TASK_NOT_FOUND")
        ghost = client.message("oak", {"id": "nope", "contextId": "c"})
        self.assertEqual(self.code(self.send(ghost)), -32001)

    def test_version_header(self):
        for version in (None, "0.3"):
            self.assertEqual(self.code(self.send({"id": "x"}, "GetTask", version=version)), -32009)

    def test_method_errors(self):
        for method, code in (("message/send", -32601), ("CancelTask", -32601),
                             ("SendStreamingMessage", -32004), ("SubscribeToTask", -32004),
                             ("GetTaskPushNotificationConfig", -32003),
                             ("ListTaskPushNotificationConfigs", -32003),
                             ("GetExtendedAgentCard", -32004)):
            self.assertEqual(self.code(self.send({}, method)), code, method)

    def test_bad_messages(self):
        good = client.message("hi")["message"]
        changes = [{"messageId": ""}, {"role": "user"}, {"parts": []}, {"parts": "hi"},
                   {"parts": [7]}, {"parts": [{}]}, {"parts": [{"text": "  "}]},
                   {"taskId": ["a"]}, {"contextId": 5}]
        for change in changes:
            reply = self.send({"message": {**good, **change}})
            self.assertEqual(self.code(reply), -32602, change)
        self.assertEqual(self.code(self.send({"message": {**good, "parts": [{"data": 1}]}})), -32005)
        self.assertEqual(self.code(self.send({})), -32602)
        self.assertEqual(self.code(self.send({"id": {}}, "GetTask")), -32602)
        self.assertEqual(self.code(self.send([1], "GetTask")), -32602)

    def test_malformed_bodies(self):
        for body in (b"", b"{", b"\xff\xfe", b"[" * 10000):
            self.assertEqual(self.raw(body)[1]["error"]["code"], -32700, body[:5])
        for body in (b"[]", b"5", b'{"jsonrpc":"2.0","method":"GetTask"}',
                     b'{"jsonrpc":"2.0","id":{},"method":"GetTask"}'):
            self.assertEqual(self.raw(body)[1]["error"]["code"], -32600, body)

    def test_http_limits_and_paths(self):
        self.assertEqual(self.raw(b"{}", path="/other")[0], 404)
        # Only the headers claim a large body; the server answers without reading it.
        self.assertEqual(self.raw(None, {"Content-Length": str(server.MAX_BODY + 1)})[0], 413)
        for bad in ("-1", "abc"):
            self.assertEqual(self.raw(None, {"Content-Length": bad})[0], 411)
        with self.assertRaises(RuntimeError):
            client.http_json("GET", self.running.base + "/nothing")
        self.assertEqual(self.new_task()["status"]["state"], "TASK_STATE_INPUT_REQUIRED")

    def test_version_patch_and_other_versions(self):
        for version in ("1.0", "1.0.1", "1.0.12"):
            self.assertEqual(self.code(self.send({"id": "x"}, "GetTask", version=version)),
                             -32001, version)
        for version in ("1", "1.1", "2.0", "0.3.0", "1.0.x", "1.00", "11.0"):
            self.assertEqual(self.code(self.send({"id": "x"}, "GetTask", version=version)),
                             -32009, version)

    def test_version_as_request_parameter(self):
        body = b'{"jsonrpc":"2.0","id":1,"method":"GetTask","params":{"id":"x"}}'
        for query, code in (("?A2A-Version=1.0", -32001), ("?A2A-Version=1.0.1", -32001),
                            ("?A2A-Version=0.3", -32009), ("?A2A-Version=", -32009), ("", -32009)):
            reply = self.raw(body, {"A2A-Version": ""}, path="/rpc" + query)[1]
            self.assertEqual(reply["error"]["code"], code, query)

    def test_repeated_message_id(self):
        first = client.message("Number 7")
        task = self.send(first)["result"]["task"]
        self.assertEqual(self.send(first)["result"]["task"], task)
        self.assertEqual(len(self.running.desk.tasks), 1)
        answer = client.message("oak", task)
        done = self.send(answer)["result"]["task"]
        self.assertEqual(done["status"]["state"], "TASK_STATE_COMPLETED")
        self.assertEqual(self.send(answer)["result"]["task"], done)
        self.assertEqual(self.send(first)["result"]["task"], done)
        other = {"message": {**first["message"], "contextId": "elsewhere"}}
        self.assertEqual(self.code(self.send(other)), -32602)
        self.assertEqual(len(self.running.desk.tasks), 1)

    def test_oversized_body_gets_readable_413(self):
        for size in (server.MAX_BODY + 1, 200_000, server.MAX_DRAIN) * 3:
            self.assertEqual(self.raw(b"x" * size)[0], 413, size)
        self.assertEqual(self.raw(b"x" * 200_000, {"Content-Length": "abc"})[0], 411)
        self.assertEqual(self.new_task()["status"]["state"], "TASK_STATE_INPUT_REQUIRED")

    def test_context_id_length(self):
        for size, ok in ((server.MAX_CONTEXT_ID, True), (server.MAX_CONTEXT_ID + 1, False)):
            msg = client.message("Number 7")
            msg["message"]["contextId"] = "c" * size
            self.assertEqual("result" in self.send(msg), ok, size)

    def test_lone_surrogate_and_non_finite_numbers(self):
        msg = client.message("a\ud800")
        self.assertEqual(self.code(self.send(msg)), -32600)
        body = b'{"jsonrpc":"2.0","id":"\\udfff","method":"GetTask","params":{}}'
        self.assertEqual(self.raw(body)[1]["error"]["code"], -32600)
        for number in (b"NaN", b"Infinity", b"-Infinity", b"1e999"):
            body = b'{"jsonrpc":"2.0","id":1,"method":"GetTask","params":{"n":%s}}' % number
            self.assertEqual(self.raw(body)[1]["error"]["code"], -32700, number)
        self.assertEqual(self.running.desk.tasks, {})
        self.assertIn("result", self.send(client.message("Pair \U0001F600")))

    def test_content_type(self):
        for kind in ("text/plain", "", "application/jsonx"):
            self.assertEqual(self.raw(b"{}", {"Content-Type": kind})[0], 415, kind)
        ok = self.raw(b"{}", {"Content-Type": "Application/JSON; charset=utf-8"})
        self.assertEqual(ok[0], 200)

    def test_client_reports_error_replies(self):
        with mock.patch.object(client, "rpc", return_value={"error": {"code": -32603,
                                                                      "message": "boom"}}):
            with self.assertRaisesRegex(RuntimeError, "-32603 boom"):
                client.order(self.iface, "Number 7", lambda q: "oak")

    def test_demo_with_and_without_wire(self):
        for wire in (False, True):
            out = io.StringIO()
            with mock.patch.object(client, "WIRE", wire), contextlib.redirect_stdout(out):
                client.demo(self.running.base, lambda question: "oak")
            self.assertIn("TASK_STATE_COMPLETED", out.getvalue())
            self.assertEqual('"method": "SendMessage"' in out.getvalue(), wire)
            self.assertEqual("<<< HTTP 200" in out.getvalue(), wire)


if __name__ == "__main__":
    unittest.main()
