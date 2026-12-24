import unittest

from self_critique_demo import (
    Criterion,
    FakeModel,
    LOOKUP,
    RUN_A_CRITERIA,
    RUN_B_CRITERIA,
    RUN_C_CRITERIA,
    critique,
    revise,
    run_loop,
    run_pipeline,
    missing_unit,
    not_round,
)


class TestCriteria(unittest.TestCase):
    def test_missing_unit_flags_bare_number(self):
        self.assertTrue(missing_unit("12"))

    def test_missing_unit_passes_number_with_unit(self):
        self.assertFalse(missing_unit("12 km"))

    def test_not_round_flags_non_multiple_of_five(self):
        self.assertTrue(not_round("23"))

    def test_not_round_passes_multiple_of_five(self):
        self.assertFalse(not_round("25"))


class TestDraftCritiqueRevise(unittest.TestCase):
    def test_draft_is_looked_up_deterministically(self):
        model = FakeModel()
        self.assertEqual(model.draft("warehouse_distance"), "12")
        self.assertEqual(model.draft("parts_needed"), "23")

    def test_critique_returns_empty_when_nothing_violated(self):
        notes = critique("12 km", RUN_A_CRITERIA)
        self.assertEqual(notes, [])

    def test_revise_with_no_notes_is_a_no_op(self):
        self.assertEqual(revise("12 km", [], RUN_A_CRITERIA), "12 km")


class TestRunA(unittest.TestCase):
    """A genuine criterion should correctly fix a wrong answer."""

    def setUp(self):
        self.result = run_pipeline("warehouse_distance", RUN_A_CRITERIA)

    def test_draft_was_wrong(self):
        self.assertFalse(self.result["was_correct"])

    def test_critique_flagged_the_real_problem(self):
        self.assertEqual(self.result["notes"], ["missing_unit"])

    def test_revision_matches_the_correct_answer(self):
        self.assertEqual(self.result["final"], "12 km")
        self.assertTrue(self.result["now_correct"])


class TestRunB(unittest.TestCase):
    """A badly-chosen criterion should break an already-correct answer."""

    def setUp(self):
        self.result = run_pipeline("parts_needed", RUN_B_CRITERIA)

    def test_draft_was_already_correct(self):
        self.assertTrue(self.result["was_correct"])

    def test_critique_flagged_a_cosmetic_non_problem(self):
        self.assertEqual(self.result["notes"], ["prefer_rounder_numbers"])

    def test_revision_is_now_wrong(self):
        self.assertEqual(self.result["final"], "25")
        self.assertFalse(self.result["now_correct"])


class TestRunLoop(unittest.TestCase):
    """run_loop should repeat critique -> revise, not just do one pass."""

    def test_converges_before_budget_exhausted(self):
        # draft has two separate real problems; fixing both takes two
        # rounds, and a budget of 5 is more than enough to see that happen
        result = run_loop(
            LOOKUP["team_size"]["question"],
            LOOKUP["team_size"]["draft"],
            LOOKUP["team_size"]["correct"],
            RUN_C_CRITERIA,
            max_rounds=5,
        )
        self.assertEqual(result["final"], "8 people")
        self.assertTrue(result["now_correct"])
        self.assertEqual(result["rounds_used"], 2)
        self.assertEqual(result["stop_reason"], "converged")

    def test_exhausts_budget_without_converging(self):
        # a pair of criteria that each undo the other: one flags "A" and
        # rewrites it to "B", the other flags "B" and rewrites it back to
        # "A", so the loop never runs out of things to flag
        flip_to_b = Criterion("flip_to_b", lambda a: a == "A", lambda a: "B")
        flip_to_a = Criterion("flip_to_a", lambda a: a == "B", lambda a: "A")
        oscillating = [flip_to_b, flip_to_a]

        result = run_loop("never settles", "A", "Z", oscillating, max_rounds=3)

        self.assertEqual(result["rounds_used"], 3)
        self.assertEqual(result["stop_reason"], "budget spent")
        self.assertFalse(result["now_correct"])


if __name__ == "__main__":
    unittest.main()
