import unittest

from tool_calling_demo import (REGISTRY, call, execute_call, run_conversation,
                               scripted_model, validate)

SCHEMA = REGISTRY["convert_length"]["input_schema"]
GOOD = {"value": 3, "from_unit": "mi", "to_unit": "km"}


def run(script, **kw):
    return run_conversation(scripted_model(script), REGISTRY, "hi", **kw)


class ValidatorTests(unittest.TestCase):
    def test_valid_arguments_pass(self):
        self.assertEqual(validate(GOOD, SCHEMA), [])

    def test_missing_required(self):
        self.assertIn("missing required argument 'to_unit'", validate({"value": 1, "from_unit": "m"}, SCHEMA))

    def test_unknown_argument(self):
        self.assertIn("unknown argument 'speed'", validate({**GOOD, "speed": 1}, SCHEMA))

    def test_wrong_type(self):
        self.assertIn("'value' must be a number", validate({**GOOD, "value": "3"}, SCHEMA))

    def test_bool_is_not_a_number(self):
        self.assertTrue(validate({**GOOD, "value": True}, SCHEMA))

    def test_enum(self):
        self.assertTrue(any("one of" in p for p in validate({**GOOD, "from_unit": "furlongs"}, SCHEMA)))

    def test_bounds(self):
        self.assertTrue(validate({**GOOD, "value": -1}, SCHEMA))
        self.assertTrue(validate({**GOOD, "value": 2e9}, SCHEMA))


class ExecuteTests(unittest.TestCase):
    def test_success(self):
        text, is_error = execute_call(call("1", "convert_length", **GOOD), REGISTRY, [])
        self.assertFalse(is_error)
        self.assertEqual(text, "3 mi = 4.828 km")

    def test_unknown_tool_lists_valid_names(self):
        text, is_error = execute_call(call("1", "drop_tables"), REGISTRY, [])
        self.assertTrue(is_error)
        self.assertIn("convert_length", text)

    def test_malformed_json_arguments(self):
        text, is_error = execute_call({"id": "1", "name": "convert_length", "arguments": "{oops"}, REGISTRY, [])
        self.assertTrue(is_error)

    def test_json_string_arguments_work(self):
        c = {"id": "1", "name": "convert_length",
             "arguments": '{"value": 1, "from_unit": "km", "to_unit": "m"}'}
        self.assertFalse(execute_call(c, REGISTRY, [])[1])

    def test_exception_is_hidden_from_model(self):
        log = []
        text, is_error = execute_call(call("1", "lookup_rate", currency="EUR"), REGISTRY, log)
        self.assertTrue(is_error)
        self.assertNotIn("hunter2", text)
        self.assertNotIn("db.internal", text)
        self.assertIn("hunter2", log[0])


class LoopTests(unittest.TestCase):
    def test_plain_text_ends_loop(self):
        messages, final = run([{"text": "hello"}])
        self.assertEqual(final, "hello")
        self.assertEqual(len(messages), 2)

    def test_results_match_ids_for_two_calls(self):
        script = [{"tool_calls": [call("a", "convert_length", value=1, from_unit="km", to_unit="m"),
                                  call("b", "convert_length", value=1, from_unit="m", to_unit="cm")]},
                  {"text": "done"}]
        messages, _ = run(script)
        results = messages[2]["results"]
        self.assertEqual([r["tool_call_id"] for r in results], ["a", "b"])
        self.assertIn("1000.0 m", results[0]["content"])
        self.assertIn("100.0 cm", results[1]["content"])

    def test_one_bad_call_does_not_stop_the_other(self):
        script = [{"tool_calls": [call("a", "nope"), call("b", "convert_length", **GOOD)]}, {"text": "ok"}]
        results = run(script)[0][2]["results"]
        self.assertEqual([r["is_error"] for r in results], [True, False])

    def test_round_cap(self):
        script = [{"tool_calls": [call(f"r{i}", "convert_length", **GOOD)]} for i in range(20)]
        messages, final = run(script, max_rounds=3)
        self.assertIn("Stopped after 3 rounds", final)
        self.assertEqual(sum(m["role"] == "assistant" for m in messages), 3)

    def test_error_then_retry_succeeds(self):
        script = [{"tool_calls": [call("1", "convert_length", **{**GOOD, "from_unit": "x"})]},
                  {"tool_calls": [call("2", "convert_length", **GOOD)]}, {"text": "fixed"}]
        messages, final = run(script)
        self.assertEqual(final, "fixed")
        self.assertTrue(messages[2]["results"][0]["is_error"])
        self.assertFalse(messages[4]["results"][0]["is_error"])


if __name__ == "__main__":
    unittest.main()
