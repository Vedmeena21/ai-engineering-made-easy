"""Tests for the toy_model prompt-engineering demo.

The true answer for "-1, 2; -3 4" is always the same: the numbers are
-1, 2, -3, 4, there are two negatives, so the count is EVEN. These tests
check that toy_model's answer for that same underlying input flips
between wrong and right (and between a single word and a worked trace)
purely because of how the surrounding prompt is worded.
"""

import unittest

from prompt_demo import toy_model, _naive_numbers, _robust_numbers


class TestParsers(unittest.TestCase):
    def test_naive_parser_drops_non_comma_tokens(self):
        # "-3 4" is attached to "2;" by a non-comma separator, so the
        # naive comma-only parser fails to turn that whole chunk into an
        # int and silently drops it.
        self.assertEqual(_naive_numbers("-1, 2; -3 4"), [-1])

    def test_robust_parser_finds_every_integer(self):
        self.assertEqual(_robust_numbers("-1, 2; -3 4"), [-1, 2, -3, 4])


class TestClarityTechnique(unittest.TestCase):
    def test_vague_zero_shot_gives_wrong_answer(self):
        prompt = "Check the numbers below and tell me the answer.\nInput: -1, 2; -3 4"
        # naive parser only sees [-1] -> one negative -> ODD, which is wrong
        self.assertEqual(toy_model(prompt), "ODD")

    def test_clear_instructions_fix_the_same_input(self):
        prompt = (
            "Count the negative numbers below. Extract every integer, "
            "regardless of punctuation. Answer with exactly one word: "
            "ODD or EVEN.\nInput: -1, 2; -3 4"
        )
        # robust parser sees all four numbers, two negatives -> EVEN, correct
        self.assertEqual(toy_model(prompt), "EVEN")


class TestFewShotTechnique(unittest.TestCase):
    def test_zero_shot_vague_prompt_fails(self):
        prompt = "Check the numbers below and tell me the answer.\nInput: -1, 2; -3 4"
        self.assertEqual(toy_model(prompt), "ODD")  # wrong, see above

    def test_few_shot_examples_fix_the_same_vague_prompt(self):
        prompt = (
            "Check the numbers below and tell me the answer.\n"
            "Example: 1; -2, 3 -> ODD\n"
            "Example: -5, -6; 7 -> EVEN\n"
            "Input: -1, 2; -3 4"
        )
        # the examples can only be reproduced with the robust parser, so
        # the model copies that pattern onto the real input and gets it right
        self.assertEqual(toy_model(prompt), "EVEN")

    def test_examples_that_do_not_need_the_robust_parser_do_not_help(self):
        prompt = (
            "Check the numbers below and tell me the answer.\n"
            "Example: 1, 2, 3 -> EVEN\n"
            "Input: -1, 2; -3 4"
        )
        # the example only uses plain comma-separated ints, so it is
        # reproducible by the naive parser too; it carries no evidence that
        # the robust pattern is needed, so the vague default still applies
        self.assertEqual(toy_model(prompt), "ODD")


class TestShowStepsTechnique(unittest.TestCase):
    def test_direct_answer_framing_gives_single_word(self):
        prompt = (
            "Count the negative numbers below. Extract every integer, "
            "regardless of punctuation. Answer with exactly one word: "
            "ODD or EVEN.\nInput: -1, 2; -3 4"
        )
        self.assertEqual(toy_model(prompt), "EVEN")

    def test_show_your_steps_framing_gives_a_worked_trace(self):
        prompt = (
            "Count the negative numbers below. Extract every integer, "
            "regardless of punctuation. Show your steps, then give the "
            "final verdict.\nInput: -1, 2; -3 4"
        )
        result = toy_model(prompt)
        self.assertIn("1: -1 is negative", result)
        self.assertIn("2: 2 is non-negative", result)
        self.assertIn("3: -3 is negative", result)
        self.assertIn("4: 4 is non-negative", result)
        self.assertTrue(result.endswith("negative count = 2 -> EVEN"))

    def test_steps_trace_is_multi_line_not_a_single_word(self):
        prompt = (
            "List each number before answering.\nInput: -1, 2; -3 4"
        )
        result = toy_model(prompt)
        self.assertGreater(len(result.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
