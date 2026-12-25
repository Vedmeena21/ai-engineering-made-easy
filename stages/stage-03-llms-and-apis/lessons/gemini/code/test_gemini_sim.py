import unittest

import gemini_sim as sim


def run(name):
    service = sim.ScriptedGemini(sim.SCENARIOS[name])
    return service, sim.ask(service, "Can my bike come in?")


class GeminiSimTest(unittest.TestCase):
    def test_each_scenario_outcome(self):
        expected = {
            "plain answer": "answer", "thinking used the budget": "cut_off",
            "cut sentence": "cut_off", "safety stop": "withheld",
            "unfamiliar reason": "unknown", "prompt blocked": "prompt_refused",
            "rate limited": "retry_later", "tool call": "answer",
        }
        for name, outcome in expected.items():
            with self.subTest(name):
                self.assertEqual(run(name)[1][0], outcome)

    def test_model_turn_and_signature_are_echoed_unchanged(self):
        service, _ = run("tool call")
        history = service.requests[1]["contents"]
        self.assertEqual(history[1], {"role": "model", "parts": [sim.CALL]})
        self.assertEqual(history[2]["role"], "user")
        self.assertEqual(history[2]["parts"][0]["functionResponse"]["id"], "call-1")

    def test_billed_output_adds_thoughts_and_covers_both_calls(self):
        self.assertEqual(run("tool call")[1][2], 101)
        self.assertEqual(sim.billed_output({}), 0)

    def test_bad_request_is_not_retried(self):
        error = {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "bad"}}
        service = sim.ScriptedGemini([(400, error)])
        self.assertEqual(sim.ask(service, "hi")[0], "fix_request")
        self.assertEqual(len(service.requests), 1)

    def test_missing_content_and_thought_parts(self):
        _, body = sim.reply("STOP")
        self.assertEqual(sim.read_reply(body)[0], "unknown")
        _, body = sim.reply("STOP", [{"text": "hmm", "thought": True}, {"text": "Done."}])
        self.assertEqual(sim.read_reply(body), ("answer", "Done."))

    def test_bad_arguments_and_unknown_names_return_an_error(self):
        for call in ({"name": "check_slot", "args": {}},
                     {"name": "delete_all", "args": {"day": "Tuesday"}}):
            self.assertIn("error", sim.run_tool(call))

    def test_image_filter_stop_is_withheld(self):
        _, body = sim.reply("IMAGE_SAFETY")
        self.assertEqual(sim.read_reply(body)[0], "withheld")


if __name__ == "__main__":
    unittest.main()
