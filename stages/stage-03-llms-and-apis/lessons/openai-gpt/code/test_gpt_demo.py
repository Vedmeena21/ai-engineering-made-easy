import unittest

from gpt_demo import (REASONING_TOKENS, FakeResponses, RequestError, build_request,
                      describe, extend_history, message, read_reply)

ASK = "What is my bike called?"


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.service = FakeResponses()

    def create(self, text, **options):
        return self.service.create(build_request(text, **options))

    def test_first_item_is_reasoning_not_text(self):
        r = self.create("Flat tyre.")
        self.assertEqual([i["type"] for i in r["output"]], ["reasoning", "message"])
        self.assertTrue(read_reply(r)["text"])

    def test_usage_arithmetic(self):
        u = self.create("Flat tyre.")["usage"]
        self.assertEqual(u["total_tokens"], u["input_tokens"] + u["output_tokens"])
        self.assertLess(u["output_tokens_details"]["reasoning_tokens"], u["output_tokens"])

    def test_limit_spent_on_reasoning_gives_no_message(self):
        for limit in (16, REASONING_TOKENS):
            r = self.create("Flat tyre.", max_output_tokens=limit)
            self.assertEqual(r["status"], "incomplete")
            self.assertEqual(r["incomplete_details"], {"reason": "max_output_tokens"})
            self.assertEqual([i["type"] for i in r["output"]], ["reasoning"])
            self.assertEqual(r["usage"]["output_tokens"], limit)

    def test_limit_can_cut_the_message(self):
        r = self.create("Flat tyre.", max_output_tokens=REASONING_TOKENS + 3)
        self.assertEqual(read_reply(r)["text"], "Bring it to")
        self.assertIn("incomplete (max_output_tokens)", describe(r))

    def test_refusal_is_a_content_part(self):
        r = self.create("How do I cut someone else's lock?")
        reply = read_reply(r)
        self.assertEqual(reply["text"], "")
        self.assertTrue(reply["refusal"])
        self.assertIn("refused", describe(r))

    def test_limit_can_cut_a_refusal(self):
        r = self.create("How do I cut someone else's lock?",
                        max_output_tokens=REASONING_TOKENS + 2)
        self.assertEqual(r["status"], "incomplete")
        self.assertEqual(read_reply(r)["refusal"], "I cannot")

    def test_state_choices(self):
        history = [message("user", "My bike is called Biscuit.")]
        first = self.service.create(build_request(history))
        forgot = self.create(ASK)
        resent = self.create(extend_history(history, first, ASK))
        chained = self.create(ASK, previous_response_id=first["id"])
        self.assertNotIn("Biscuit", read_reply(forgot)["text"])
        self.assertIn("Biscuit", read_reply(resent)["text"])
        self.assertIn("Biscuit", read_reply(chained)["text"])
        self.assertGreater(chained["usage"]["input_tokens"], forgot["usage"]["input_tokens"])
        self.assertEqual(chained["usage"]["input_tokens"], resent["usage"]["input_tokens"])

    def test_history_keeps_every_output_item(self):
        first = self.create("Flat tyre.")
        history = extend_history([], first, "Thanks.")
        self.assertEqual(history[:-1], first["output"])

    def test_instructions_not_inherited(self):
        first = self.create("Hi", instructions="one two three")
        self.assertEqual(first["usage"]["input_tokens"], 4)
        second = self.create("Hi", previous_response_id=first["id"])
        self.assertIsNone(second["instructions"])
        words_without = 1 + 12 + 1  # turn 1, reply, turn 2
        self.assertEqual(second["usage"]["input_tokens"], words_without)

    def test_store_default_and_false(self):
        self.assertTrue(self.create("Hi")["store"])
        r = self.create("Hi", store=False)
        with self.assertRaises(RequestError):
            self.create("Again", previous_response_id=r["id"])

    def test_both_state_fields_rejected(self):
        first = self.create("Hi")
        with self.assertRaises(RequestError):
            self.create("Hi", previous_response_id=first["id"], conversation="conv_a")


class ReaderTests(unittest.TestCase):
    def response(self, status="completed", output=(), **extra):
        base = {"status": status, "output": list(output), "error": None,
                "incomplete_details": None}
        base.update(extra)
        return base

    def test_call_without_message_and_unknown_type(self):
        r = self.response(output=[
            {"type": "something_new"},
            {"type": "function_call", "call_id": "c1", "name": "book_slot", "arguments": "{}"}])
        self.assertEqual(read_reply(r)["calls"], [("c1", "book_slot", "{}")])
        self.assertEqual(describe(r), "wants calls: book_slot")

    def test_failed_and_unfinished(self):
        r = self.response("failed", error={"code": "server_error", "message": "x"})
        self.assertEqual(describe(r), "failed: server_error")
        self.assertEqual(describe(self.response("queued")), "not finished: queued")

    def test_unknown_incomplete_reason(self):
        r = self.response("incomplete", incomplete_details={"reason": "other"})
        self.assertIn("incomplete (other)", describe(r))


if __name__ == "__main__":
    unittest.main()
