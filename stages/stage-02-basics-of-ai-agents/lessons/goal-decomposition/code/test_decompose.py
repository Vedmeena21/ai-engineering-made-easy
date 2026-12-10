# Written for this repo.
import json
import os
import tempfile
import unittest
from unittest import mock

from decompose import (RULES, TOOLS, ScriptedPlanner, branched_plan, check_plan,
                       goal_problem, item, run, weak_plan)

START = {"currencies": ["CHF", "EUR", "GBP"]}
RATES = {"rate:EUR": 100, "rate:CHF": 105, "rate:GBP": 117}


def quiet(_):
    pass


class DecomposeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "progress.json")

    def state(self):
        with open(self.path) as f:
            return json.load(f)

    def test_check_plan_rejects_bad_plans(self):
        load = item("load", "load_receipts")
        self.assertIsNone(check_plan(weak_plan(START)))
        self.assertEqual(check_plan([]), "empty plan")
        self.assertIn("arguments", check_plan([item("a", "get_rate")]))
        self.assertIn("unknown tool", check_plan([item("a", "pay_everyone")]))
        self.assertIn("missing item", check_plan([item("a", "load_receipts", ["z"])]))
        unlinked = [load, item("c", "convert", ["load"], currency="CHF")]
        self.assertIn("rate:CHF", check_plan(unlinked))
        cycle = [item("a", "load_receipts", ["b"]), item("b", "load_receipts", ["a"])]
        self.assertEqual(check_plan(cycle), "dependency cycle")
        self.assertIn("too many", check_plan([item(str(n), "load_receipts") for n in range(13)]))

    def test_full_run_branches_replans_and_meets_goal(self):
        planner, log = ScriptedPlanner(RULES), []
        self.assertEqual(run(planner, self.path, log=log.append), "goal_met")
        self.assertIn("ready together: rate_CHF, rate_EUR, rate_GBP", log)
        # GBP is a branch of its own: the other conversions go ahead while its rate is redone.
        self.assertIn("ready together: convert_CHF, convert_EUR, rate_GBP", log)
        failed_big, failed_rate = planner.reports[1], planner.reports[2]
        self.assertEqual(failed_big["failed"]["id"], "settle")
        self.assertEqual(failed_rate["failed"]["id"], "rate_GBP")
        self.assertEqual(failed_rate["error"], "no rate for GBP")
        self.assertIn("merge", [i["id"] for i in failed_rate["previous_plan"]])
        self.assertEqual(log.count("  done load"), 1)

    def test_resume_after_failure_keeps_replan_count_and_report(self):
        with self.assertRaises(IndexError):  # the planner dies after the first failure
            run(ScriptedPlanner([weak_plan]), self.path, log=quiet)
        self.assertEqual(self.state()["replans"], 1)
        planner = ScriptedPlanner(RULES[1:])
        self.assertEqual(run(planner, self.path, log=quiet), "goal_met")
        self.assertEqual(planner.reports[0]["failed"]["id"], "settle")
        self.assertEqual(self.state()["replans"], 2)

    def test_restart_does_not_refill_the_budget(self):
        empty = lambda report: []
        planner = ScriptedPlanner([empty] * 5)
        self.assertEqual(run(planner, self.path, log=quiet), "replan_limit")
        self.assertEqual((len(planner.reports), self.state()["replans"]), (3, 3))
        again = ScriptedPlanner([branched_plan])
        self.assertEqual(run(again, self.path, log=quiet), "replan_limit")
        self.assertEqual(again.reports, [])

    def test_goal_check_rejects_wrong_transfers(self):
        right = [("Tao", "Ines", 2691), ("Bram", "Ines", 1546)]
        self.assertIsNone(goal_problem({**RATES, "transfers": right}))
        wrong_amount = [("Tao", "Ines", 2600), ("Bram", "Ines", 1546)]
        wrong_payer = [("Bram", "Ines", 2691), ("Tao", "Ines", 1546)]
        for moves in (wrong_amount, wrong_payer):
            self.assertIn("unequal", goal_problem({**RATES, "transfers": moves}))

    def test_goal_check_catches_a_faulty_tool(self):
        func, *rest = TOOLS["convert"]

        def wrong_payer(receipts, rate, currency):
            return [(rid, "Bram", cents) for rid, _, cents in func(receipts, rate, currency)]

        with mock.patch.dict(TOOLS, {"convert": (wrong_payer, *rest)}):
            self.assertEqual(run(ScriptedPlanner(RULES), self.path, log=quiet), "goal_failed")
        self.assertTrue(all(i["status"] == "done" for i in self.state()["plan"]))


if __name__ == "__main__":
    unittest.main()
