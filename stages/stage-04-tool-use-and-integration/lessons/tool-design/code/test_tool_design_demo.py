import unittest

import tool_design_demo as demo


def run(tools, jobs, draft, chooser=demo.overlap_chooser):
    return demo.evaluate(tools, jobs, demo.cases_for(draft), chooser)


class LintTests(unittest.TestCase):
    def test_draft_1_findings(self):
        findings = demo.lint(demo.DRAFT_1)
        self.assertIn("search: vague name", findings)
        self.assertIn("update.data: untyped catch-all", findings)
        self.assertNotIn("update.data: should be an enum", findings)
        self.assertIn("search.q: no description", findings)
        self.assertIn("get_item / search: descriptions overlap", findings)

    def test_draft_2_still_has_one_overlap(self):
        self.assertEqual(demo.lint(demo.DRAFT_2),
                         ["find_costumes / reserve_costume: descriptions overlap"])


class EvaluationTests(unittest.TestCase):
    def test_scores_are_separate_and_draft_2_still_fails_some(self):
        rows, _ = run(demo.DRAFT_2, demo.JOBS_2, 2)
        (tool_ok, tool_all), (args_ok, args_all) = demo.totals(rows)
        self.assertEqual((tool_all, args_all), (11, 8))
        self.assertLess(tool_ok, tool_all)
        self.assertLess(args_ok, args_all)

    def test_right_tool_can_have_wrong_argument(self):
        rows, _ = run(demo.DRAFT_2, demo.JOBS_2, 2)
        torn = next(r for r in rows if "torn" in r[0])
        self.assertEqual((torn[3], torn[4]), (True, False))

    def test_argument_order_is_ignored_and_extra_values_are_wrong(self):
        answers = {request: (job, args) for request, job, args in demo.cases_for(2)}

        def perfect(extra):
            def chooser(request, tools):
                job, args = answers[request]
                if job is None:
                    return None, {}
                name = next(iter(demo.JOBS_2[job]))
                return name, {**dict(reversed(list(args.items()))), **extra}
            return chooser

        rows, _ = run(demo.DRAFT_2, demo.JOBS_2, 2, perfect({}))
        self.assertEqual(demo.totals(rows), ((11, 11), (8, 8)))
        rows, _ = run(demo.DRAFT_2, demo.JOBS_2, 2, perfect({"note": "x"}))
        self.assertEqual(demo.totals(rows), ((11, 11), (0, 8)))

    def test_missing_date_is_left_out_and_reported(self):
        rows, _ = run(demo.DRAFT_2, demo.JOBS_2, 2)
        row = next(r for r in rows if r[0] == "Reserve VIC-02 for me")
        self.assertEqual(row[2:], ("reserve_costume", True, True, ["show_date"]))

    def test_asking_is_right_only_when_a_value_is_missing(self):
        rows, _ = run(demo.DRAFT_2, demo.JOBS_2, 2, lambda r, t: (demo.ASK, {}))
        self.assertEqual(demo.totals(rows), ((1, 11), (1, 8)))

    def test_confused_pairs_match_failures(self):
        for tools, jobs, draft in ((demo.DRAFT_1, demo.JOBS_1, 1),
                                   (demo.DRAFT_2, demo.JOBS_2, 2)):
            rows, confused = run(tools, jobs, draft)
            self.assertEqual(sum(confused.values()), sum(not r[3] for r in rows))

    def test_chooser_is_passed_in(self):
        rows, confused = run(demo.DRAFT_2, demo.JOBS_2, 2, lambda r, t: (None, {}))
        self.assertEqual(demo.totals(rows), ((3, 11), (0, 8)))
        self.assertEqual(sum(confused.values()), 8)

    def test_no_shared_word_means_none(self):
        self.assertEqual(demo.overlap_chooser("zebra", demo.DRAFT_2), (None, {}))


DATE = "2027-03-12"


class BookingTests(unittest.TestCase):
    def test_booked_date_names_a_search_that_returns_free_costumes(self):
        bookings = {("VIC-01", DATE): "choir"}
        result = demo.reserve_costume(bookings, "VIC-01", DATE, "drama club")
        self.assertFalse(result["ok"])
        self.assertEqual(result["next_tool"], "find_costumes")
        self.assertEqual(demo.find_costumes(bookings, **result["next_arguments"]),
                         ["VIC-02"])

    def test_nothing_free_does_not_send_the_caller_searching(self):
        bookings = {("VIC-01", DATE): "choir", ("VIC-02", DATE): "choir"}
        result = demo.reserve_costume(bookings, "VIC-01", DATE, "drama club")
        self.assertNotIn("next_tool", result)
        self.assertIn("another date", result["next_step"])

    def test_same_call_twice_is_already_done(self):
        bookings = {}
        demo.reserve_costume(bookings, "VIC-01", DATE, "drama club")
        result = demo.reserve_costume(bookings, "VIC-01", DATE, "drama club")
        self.assertTrue(result["ok"] and result["already_done"])
        self.assertEqual(len(bookings), 1)

    def test_unknown_code_and_bad_date(self):
        bad = demo.reserve_costume({}, "XXX-99", DATE, "drama club")
        self.assertEqual(bad["value"], "XXX-99")
        bad = demo.reserve_costume({}, "VIC-01", "2027-02-30", "drama club")
        self.assertEqual(bad["value"], "2027-02-30")

    def test_scripted_retry_succeeds(self):
        first, free, second, again = demo.scripted_retry()
        self.assertFalse(first["ok"])
        self.assertEqual(free, ["VIC-02"])
        self.assertTrue(second["ok"] and again["already_done"])


if __name__ == "__main__":
    unittest.main()
