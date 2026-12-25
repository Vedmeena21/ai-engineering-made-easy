import contextlib
import io
import unittest

from claude_messages_demo import (ACTIONS, THINK, FakeService, append_assistant,
                                  build_request, converse, main, next_step,
                                  reply_of, validate, visible_text)

ASK = [{"role": "user", "content": "hi"}]
TEXT = {"type": "text", "text": "ok"}
CALL = {"type": "tool_use", "id": "a", "name": "f", "input": {}}
RESULT = {"role": "user", "content": [
    {"type": "tool_result", "tool_use_id": "a", "content": "r"}]}


def run(script, tools=None, history=None, **kw):
    service = FakeService(script)
    history = list(ASK) if history is None else history
    with contextlib.redirect_stdout(io.StringIO()):
        out = converse(service, history, "s", tools or {}, **kw)
    return service, history, out


class RequestTests(unittest.TestCase):
    def test_system_is_top_level(self):
        req = build_request(ASK, "be brief", 10)
        self.assertEqual(req["system"], "be brief")
        self.assertEqual([m["role"] for m in req["messages"]], ["user"])
        self.assertIsNone(validate(req))

    def test_required_fields(self):
        for field in ("model", "max_tokens", "messages"):
            req = build_request(ASK, "s", 10)
            del req[field]
            self.assertIn(field, validate(req))

    def test_prefill_rejected(self):
        req = build_request(ASK + [{"role": "assistant", "content": "The"}], "s", 10)
        self.assertIn("prefill", validate(req))

    def test_prefill_as_blocks_rejected_but_issued_turn_allowed(self):
        req = build_request(ASK + [{"role": "assistant", "content": [TEXT]}], "s", 10)
        self.assertIn("prefill", validate(req))
        self.assertIsNone(validate(req, [[TEXT]]))

    def test_consecutive_user_messages_allowed(self):
        self.assertIsNone(validate(build_request(ASK + ASK, "s", 10)))

    def test_changed_turn_in_tool_loop_rejected(self):
        full = [THINK, CALL]
        history = ASK + [{"role": "assistant", "content": full}, RESULT]
        self.assertIsNone(validate(build_request(history, "s", 10), [full]))
        history[1] = {"role": "assistant", "content": [CALL]}
        self.assertIn("changed", validate(build_request(history, "s", 10), [full]))

    def test_dropped_thinking_on_finished_turn_allowed(self):
        history = ASK + [{"role": "assistant", "content": [TEXT]}] + ASK
        self.assertIsNone(validate(build_request(history, "s", 10), [[THINK, TEXT]]))


class ReplyTests(unittest.TestCase):
    def test_text_picked_by_type(self):
        self.assertEqual(visible_text(reply_of("end_turn", THINK, TEXT)), "ok")
        self.assertEqual(visible_text(reply_of("refusal")), "")

    def test_known_stop_reasons(self):
        self.assertEqual(len(ACTIONS), 8)
        for reason, action in ACTIONS.items():
            self.assertEqual(next_step(reply_of(reason, TEXT))[0], action)

    def test_unknown_and_missing_are_discarded(self):
        self.assertEqual(next_step(reply_of("brand_new", TEXT))[0], "discard")
        self.assertEqual(next_step({"content": []})[0], "discard")

    def test_empty_end_turn(self):
        self.assertEqual(next_step(reply_of("end_turn"))[0], "ask_to_continue")

    def test_append_keeps_every_block(self):
        history = []
        append_assistant(history, reply_of("end_turn", THINK, TEXT))
        self.assertEqual(history[0]["content"], [THINK, TEXT])


class LoopTests(unittest.TestCase):
    def test_tool_round_trip(self):
        service, history, out = run(
            [reply_of("tool_use", THINK, CALL), reply_of("end_turn", TEXT)],
            {"f": lambda: "r"})
        self.assertEqual(out, ("done", "ok"))
        self.assertEqual(history[2]["content"][0]["tool_use_id"], "a")
        self.assertEqual(len(service.requests[1]["messages"]), 3)

    def test_cut_off_tool_call_never_runs(self):
        ran = []
        service, _, out = run(
            [reply_of("max_tokens", CALL), reply_of("end_turn", TEXT)],
            {"f": lambda: ran.append(1)}, max_tokens=50)
        self.assertEqual((ran, out[0]), ([], "done"))
        self.assertEqual([r["max_tokens"] for r in service.requests], [50, 100])

    def test_pause_resends_without_new_user_message(self):
        service, _, _ = run([reply_of("pause_turn", TEXT), reply_of("end_turn", TEXT)])
        self.assertEqual([m["role"] for m in service.requests[1]["messages"]],
                         ["user", "assistant"])

    def test_pause_is_capped(self):
        _, _, out = run([reply_of("pause_turn", TEXT)] * 3, max_calls=3)
        self.assertEqual(out[0], "gave_up")

    def test_refused_and_discarded_exchange_removed(self):
        for reason in ("refusal", "new_thing"):
            _, history, _ = run([reply_of("tool_use", CALL), reply_of(reason, TEXT)],
                                {"f": lambda: "r"})
            self.assertEqual(history, [])

    def test_full_window_keeps_question(self):
        _, history, _ = run([reply_of("model_context_window_exceeded", TEXT)])
        self.assertEqual(history, ASK)

    def test_text_before_pause_is_returned(self):
        _, _, out = run([reply_of("pause_turn", {"type": "text", "text": "a "}),
                         reply_of("end_turn", TEXT)])
        self.assertEqual(out, ("done", "a ok"))

    def test_null_container_is_ignored(self):
        first = reply_of("end_turn", {"type": "text", "text": "ok"})
        first["container"] = None
        service = FakeService([first])
        history = [{"role": "user", "content": "hi"}]
        self.assertEqual(converse(service, history, "s", {})[0], "done")

    def test_container_id_sent_back(self):
        first = reply_of("pause_turn", TEXT)
        first["container"] = {"id": "c1"}
        service, _, _ = run([first, reply_of("end_turn", TEXT)])
        self.assertNotIn("container", service.requests[0])
        self.assertEqual(service.requests[1]["container"], "c1")

    def test_failing_and_unknown_tools_return_errors(self):
        for tools in ({"f": lambda: 1 / 0}, {}):
            _, history, out = run(
                [reply_of("tool_use", CALL), reply_of("end_turn", TEXT)], tools)
            self.assertTrue(history[2]["content"][0]["is_error"])
            self.assertEqual(out[0], "done")

    def test_doubling_stops_at_model_maximum(self):
        service, _, out = run([reply_of("max_tokens", TEXT)] * 3, max_tokens=600)
        self.assertEqual([r["max_tokens"] for r in service.requests], [600, 1000])
        self.assertEqual(out[0], "incomplete")

    def test_error_is_not_a_reply(self):
        _, _, out = run([], history=[])
        self.assertEqual(out[0], "error")

    def test_demo_runs(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            main()
        self.assertIn("finished turn: accepted", buf.getvalue())
        self.assertIn("was changed", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
