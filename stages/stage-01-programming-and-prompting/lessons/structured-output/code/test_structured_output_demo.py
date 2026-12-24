import json
import unittest

from structured_output_demo import (
    ALLOWED_STATUS,
    STYLES,
    fake_model,
    run_extraction,
    strip_fence,
    validate,
    validate_semantics,
)


class TestFakeModel(unittest.TestCase):
    def test_cycles_through_styles_deterministically(self):
        first_pass = [fake_model("x", i) for i in range(len(STYLES))]
        second_pass = [fake_model("x", i) for i in range(len(STYLES))]
        self.assertEqual(first_pass, second_pass)

    def test_cycle_repeats_after_len_styles(self):
        self.assertEqual(fake_model("x", 0), fake_model("x", len(STYLES)))


class TestStripFence(unittest.TestCase):
    def test_leaves_bare_json_alone(self):
        raw = '{"a": 1}'
        self.assertEqual(strip_fence(raw), raw)

    def test_strips_fence_and_language_tag(self):
        raw = 'Sure, here you go:\n```json\n{"a": 1}\n```'
        # strip_fence only removes a fence that wraps the *entire* text
        wrapped = '```json\n{"a": 1}\n```'
        self.assertEqual(strip_fence(wrapped), '{"a": 1}')
        # leading prose outside the fence is left for validate() to fail on
        self.assertNotEqual(strip_fence(raw), '{"a": 1}')


class TestValidate(unittest.TestCase):
    def test_valid_style_passes(self):
        raw = fake_model("x", 0)
        ok, obj, note = validate(raw)
        self.assertTrue(ok)
        self.assertEqual(obj["status"], "done")
        self.assertEqual(note, "ok")

    def test_fenced_style_passes_after_stripping(self):
        raw = fake_model("x", 1)
        ok, obj, note = validate(raw)
        self.assertTrue(ok)
        self.assertEqual(obj["name"], "batch-7")

    def test_truncated_style_fails_as_parse_error(self):
        raw = fake_model("x", 2)
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIsNone(obj)
        self.assertTrue(note.startswith("parse_error"))

    def test_wrong_type_style_fails_with_type_note(self):
        raw = fake_model("x", 3)
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIn("wrong_type", note)
        self.assertIn("count", note)

    def test_enum_drift_style_passes_and_normalizes(self):
        raw = fake_model("x", 4)
        ok, obj, note = validate(raw)
        self.assertTrue(ok)
        self.assertEqual(obj["status"], "done")
        self.assertIn(obj["status"], ALLOWED_STATUS)
        self.assertIn("normalized enum case", note)

    def test_missing_key_fails(self):
        raw = json.dumps({"name": "x", "count": 1})
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIn("missing_key", note)

    def test_unrecognized_enum_value_fails(self):
        raw = json.dumps({"name": "x", "count": 1, "status": "archived", "tags": []})
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIn("invalid_enum", note)

    def test_non_object_top_level_fails(self):
        ok, obj, note = validate(json.dumps([1, 2, 3]))
        self.assertFalse(ok)
        self.assertIn("not a JSON object", note)

    def test_negative_count_style_still_passes_shape_check(self):
        # structurally the reply is fine (count is still an int); only
        # validate_semantics() is meant to catch that it is non-positive
        raw = fake_model("x", 5)
        ok, obj, note = validate(raw)
        self.assertTrue(ok)
        self.assertEqual(obj["count"], -1)

    def test_tags_must_be_a_list(self):
        raw = json.dumps({"name": "x", "count": 1, "status": "done", "tags": "not-a-list"})
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIn("wrong_type", note)
        self.assertIn("tags", note)

    def test_tags_must_contain_only_strings(self):
        raw = json.dumps({"name": "x", "count": 1, "status": "done", "tags": ["ok", 7]})
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIn("tags", note)

    def test_tags_may_be_empty(self):
        raw = json.dumps({"name": "x", "count": 1, "status": "done", "tags": []})
        ok, obj, note = validate(raw)
        self.assertTrue(ok)
        self.assertEqual(obj["tags"], [])

    def test_extra_keys_style_fails_with_unexpected_keys_note(self):
        # index 6 (extra_keys): every required key is present and well-typed,
        # but an unrequested "debug" field rides along, which the
        # required-keys-present check alone would never catch
        raw = fake_model("x", 6)
        ok, obj, note = validate(raw)
        self.assertFalse(ok)
        self.assertIsNone(obj)
        self.assertIn("unexpected_keys", note)
        self.assertIn("debug", note)

    def test_object_with_only_schema_keys_passes_no_false_positive(self):
        # exactly the required keys plus tags, nothing more: the new check
        # must not reject a perfectly ordinary valid object
        raw = json.dumps({"name": "x", "count": 1, "status": "done", "tags": ["a", "b"]})
        ok, obj, note = validate(raw)
        self.assertTrue(ok)
        self.assertEqual(note, "ok")
        self.assertEqual(obj["tags"], ["a", "b"])


class TestValidateSemantics(unittest.TestCase):
    def test_positive_count_passes(self):
        ok, note = validate_semantics({"count": 3})
        self.assertTrue(ok)
        self.assertEqual(note, "ok")

    def test_zero_count_fails(self):
        ok, note = validate_semantics({"count": 0})
        self.assertFalse(ok)
        self.assertIn("semantic_error", note)

    def test_negative_count_fails_with_distinct_note(self):
        ok, note = validate_semantics({"count": -5})
        self.assertFalse(ok)
        self.assertIn("semantic_error", note)
        self.assertIn("-5", note)


class TestRunExtraction(unittest.TestCase):
    def test_recovers_after_two_real_failures(self):
        # starting at index 2 (truncated): truncated(fail) -> wrong_type(fail)
        # -> enum_drift(pass with normalization), so it should take 3 tries
        obj, attempts = run_extraction(start_index=2, budget=4)
        self.assertIsNotNone(obj)
        self.assertEqual(attempts, 3)
        self.assertEqual(obj["status"], "done")

    def test_gives_up_once_budget_is_exhausted(self):
        # starting at index 2 (truncated) with a budget of only 1 attempt,
        # the loop must fail without ever reaching a passing style
        obj, attempts = run_extraction(start_index=2, budget=1)
        self.assertIsNone(obj)
        self.assertEqual(attempts, 1)

    def test_succeeds_immediately_when_first_attempt_is_valid(self):
        obj, attempts = run_extraction(start_index=0, budget=4)
        self.assertIsNotNone(obj)
        self.assertEqual(attempts, 1)

    def test_recovers_after_a_structurally_valid_but_semantic_failure(self):
        # index 5 (negative_count) passes validate() but fails
        # validate_semantics(); index 6 (extra_keys) fails validate() itself;
        # index 7 wraps back to style 0 (valid)
        obj, attempts = run_extraction(start_index=5, budget=3)
        self.assertIsNotNone(obj)
        self.assertEqual(attempts, 3)
        self.assertEqual(obj["count"], 3)

    def test_semantic_only_failure_exhausts_budget_without_a_shape_error(self):
        obj, attempts = run_extraction(start_index=5, budget=1)
        self.assertIsNone(obj)
        self.assertEqual(attempts, 1)

    def test_recovers_after_an_extra_keys_failure(self):
        # index 6 (extra_keys) fails validate() with an unexpected_keys note;
        # index 7 wraps back to style 0 (valid), so recovery takes 2 tries
        obj, attempts = run_extraction(start_index=6, budget=2)
        self.assertIsNotNone(obj)
        self.assertEqual(attempts, 2)
        self.assertEqual(obj["status"], "done")
        self.assertNotIn("debug", obj)

    def test_extra_keys_failure_exhausts_budget_without_recovering(self):
        obj, attempts = run_extraction(start_index=6, budget=1)
        self.assertIsNone(obj)
        self.assertEqual(attempts, 1)


if __name__ == "__main__":
    unittest.main()
