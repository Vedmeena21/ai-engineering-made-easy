import unittest

from system_prompt_demo import (
    BROKEN_PROMPT,
    CLEAN_PROMPT,
    DEFAULT_ANSWER,
    FIXED_PROMPT,
    FIXED_TIME,
    FULL_EXPLANATION,
    REVIEWER_EXPLAIN_PROMPT,
    REVIEWER_TERSE_PROMPT,
    SHORT_ANSWER,
    TUTOR_EXPLAIN_PROMPT,
    TUTOR_TERSE_PROMPT,
    detect_role,
    detect_tone,
    labeled_parse,
    legacy_parse,
    respond_labeled,
    respond_legacy,
    respond_role_tone,
)


class LegacyParserTests(unittest.TestCase):
    def test_clean_prompt_gives_time_only(self):
        self.assertEqual(respond_legacy(CLEAN_PROMPT, "what time is it?"), FIXED_TIME)

    def test_broken_prompt_loses_the_buried_format_rule(self):
        # The format rule sits in the middle of BROKEN_PROMPT, but the
        # "under ten words" line comes after it, so the single slot ends
        # up holding "under_ten" instead of "format_time".
        self.assertEqual(legacy_parse(BROKEN_PROMPT), "under_ten")
        self.assertEqual(respond_legacy(BROKEN_PROMPT, "what time is it?"), SHORT_ANSWER)

    def test_tie_break_is_whichever_line_is_last(self):
        first_order = "Always explain your reasoning in full.\nKeep every answer under ten words.\n"
        second_order = "Keep every answer under ten words.\nAlways explain your reasoning in full.\n"
        self.assertEqual(legacy_parse(first_order), "under_ten")
        self.assertEqual(legacy_parse(second_order), "explain_full")

    def test_empty_system_prompt_gives_default(self):
        self.assertIsNone(legacy_parse(""))
        self.assertEqual(respond_legacy("", "hello"), DEFAULT_ANSWER)


class LabeledParserTests(unittest.TestCase):
    def test_fixed_prompt_restores_time_only(self):
        self.assertEqual(respond_labeled(FIXED_PROMPT, "what time is it?"), FIXED_TIME)

    def test_format_outranks_length_even_when_length_is_parsed_later(self):
        directives = labeled_parse(FIXED_PROMPT)
        self.assertEqual(directives["format"], "time_only")
        self.assertEqual(directives["length"], "under_ten")
        # respond_labeled still picks format over length.
        self.assertEqual(respond_labeled(FIXED_PROMPT, "hi"), FIXED_TIME)

    def test_section_order_does_not_change_the_result(self):
        reordered = """\
LENGTH: keep every answer under ten words.
FORMAT: output only the current time, in the format HH:MM, with nothing else in the response.
"""
        self.assertEqual(respond_labeled(reordered, "hi"), FIXED_TIME)

    def test_length_only_section_without_format(self):
        length_only = "LENGTH: always explain your reasoning in full before answering.\n"
        self.assertEqual(respond_labeled(length_only, "hi"), FULL_EXPLANATION)

    def test_empty_system_prompt_gives_default(self):
        self.assertEqual(labeled_parse(""), {})
        self.assertEqual(respond_labeled("", "hello"), DEFAULT_ANSWER)


class RoleAndToneTests(unittest.TestCase):
    def test_detect_role_reviewer_and_tutor_and_neutral(self):
        self.assertEqual(detect_role(REVIEWER_TERSE_PROMPT), "reviewer")
        self.assertEqual(detect_role(TUTOR_EXPLAIN_PROMPT), "tutor")
        self.assertEqual(detect_role("You are a helpful assistant."), "neutral")

    def test_detect_tone_one_sentence_and_explanation_and_neutral(self):
        self.assertEqual(detect_tone(REVIEWER_TERSE_PROMPT), "one_sentence")
        self.assertEqual(detect_tone(TUTOR_EXPLAIN_PROMPT), "explanation_example")
        self.assertEqual(detect_tone("You are a helpful assistant."), "neutral")

    def test_reviewer_terse_is_short_and_plain(self):
        self.assertEqual(
            respond_role_tone(REVIEWER_TERSE_PROMPT, "does this handle an empty list?"),
            "Looks correct; no issues found.",
        )

    def test_tutor_explain_is_friendly_and_has_an_example(self):
        answer = respond_role_tone(
            TUTOR_EXPLAIN_PROMPT, "does this handle an empty list?"
        )
        self.assertIn("for example", answer.lower())
        self.assertIn("!", answer)

    def test_changing_only_tone_changes_the_answer_role_fixed(self):
        # REVIEWER_TERSE_PROMPT and REVIEWER_EXPLAIN_PROMPT share the same
        # role; only the tone instruction differs between them.
        terse = respond_role_tone(REVIEWER_TERSE_PROMPT, "q")
        explained = respond_role_tone(REVIEWER_EXPLAIN_PROMPT, "q")
        self.assertNotEqual(terse, explained)
        self.assertEqual(detect_role(REVIEWER_TERSE_PROMPT), detect_role(REVIEWER_EXPLAIN_PROMPT))

    def test_changing_only_role_changes_the_answer_tone_fixed(self):
        # REVIEWER_TERSE_PROMPT and TUTOR_TERSE_PROMPT share the same
        # tone; only the role instruction differs between them.
        reviewer = respond_role_tone(REVIEWER_TERSE_PROMPT, "q")
        tutor = respond_role_tone(TUTOR_TERSE_PROMPT, "q")
        self.assertNotEqual(reviewer, tutor)
        self.assertEqual(detect_tone(REVIEWER_TERSE_PROMPT), detect_tone(TUTOR_TERSE_PROMPT))

    def test_neutral_role_and_tone_gives_a_plain_default(self):
        self.assertEqual(respond_role_tone("No role or tone instruction here.", "q"), "Yes, that works.")


if __name__ == "__main__":
    unittest.main()
