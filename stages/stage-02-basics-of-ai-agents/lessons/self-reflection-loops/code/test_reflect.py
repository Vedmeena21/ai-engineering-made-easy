import contextlib
import io
import unittest

from reflect import (BUSY, TASK, Replay, check, demo, loop, minutes,
                     one_conversation, scripted_model, weak_check)

TWO = ("14:00", "15:00")
ELEVEN = ("11:30", "12:30")


def is_free(slot):
    """Second opinion from the raw data: test the meeting minute by minute."""
    wanted = set(range(minutes(slot[0]), minutes(slot[1])))
    return all(wanted.isdisjoint(range(minutes(a), minutes(b)))
               for blocks in BUSY.values() for a, b in blocks)


class Runs(unittest.TestCase):
    def test_self_judge_accepts_a_wrong_slot(self):
        seen = []

        def model(chat):
            seen.append((chat, chat[-1].copy()))
            return scripted_model(chat)

        out = loop(*one_conversation(model))
        self.assertEqual((out["status"], out["slot"], out["rounds"]),
                         ("passed", TWO, 1))
        self.assertFalse(is_free(out["slot"]))
        # One model, one conversation: the review follows its own proposal.
        (chat, propose), (same_chat, review) = seen
        self.assertIs(chat, same_chat)
        self.assertEqual((propose["ask"], review["ask"]), ("propose", "review"))
        self.assertEqual(chat[1]["reply"], review["slot"])
        for name, blocks in BUSY.items():
            for start, end in blocks:
                self.assertIn(f"{start}-{end}", review["task"])
            self.assertIn(f"{name} busy", review["task"])

    def test_code_check_rejects_then_passes(self):
        shown = []

        def check_and_record(slot):
            shown.append(slot)
            return check(slot)

        out = loop(one_conversation(scripted_model)[0], check_and_record)
        self.assertEqual((out["status"], out["slot"], out["rounds"]),
                         ("passed", ELEVEN, 2))
        self.assertEqual(shown, [TWO, ELEVEN])
        self.assertTrue(is_free(out["slot"]))

    def test_the_problem_list_causes_the_revision(self):
        def second_try(problems):
            generate = one_conversation(scripted_model)[0]
            self.assertEqual(generate(TASK, None, []), TWO)
            return generate(TASK, TWO, problems)

        self.assertEqual(second_try(["Noor busy 14:30-15:30"]), ELEVEN)
        self.assertEqual(second_try(["Noor busy 14:30-15:30",
                                     "Ben busy 11:00-12:00"]), ("15:30", "16:30"))
        self.assertEqual(second_try(["try harder"]), TWO)
        out = loop(one_conversation(scripted_model)[0], lambda slot: ["try harder"])
        self.assertEqual((out["status"], out["rounds"]), ("no_progress", 2))

    def test_list_and_tuple_are_the_same_attempt(self):
        out = loop(Replay([TWO, list(TWO)]), check, max_rounds=10)
        self.assertEqual((out["status"], out["rounds"]), ("no_progress", 2))

    def test_repeated_attempt_stops_as_no_progress(self):
        out = loop(Replay([TWO]), check, max_rounds=10)
        self.assertEqual((out["status"], out["slot"], out["rounds"]),
                         ("no_progress", None, 2))

    def test_new_bad_slots_hit_the_round_limit(self):
        model = Replay([("09:00", "10:00"), ("10:00", "11:00"),
                               ("13:00", "14:00"), ELEVEN])
        out = loop(model, check)
        self.assertEqual((out["status"], out["slot"], out["rounds"]),
                         ("round_limit", None, 3))
        self.assertEqual(len(model.calls), 3)

    def test_pass_on_the_last_allowed_round(self):
        out = loop(Replay([TWO, ELEVEN]), check, max_rounds=2)
        self.assertEqual(out["status"], "passed")

    def test_weak_check_wrongly_passes(self):
        out = loop(Replay([TWO]), weak_check)
        self.assertEqual((out["status"], out["slot"]), ("passed", TWO))
        self.assertTrue(check(TWO))

    def test_demo_prints_all_runs(self):
        with contextlib.redirect_stdout(io.StringIO()) as text:
            demo()
        self.assertEqual(text.getvalue().count("=="), 5)


class Boundaries(unittest.TestCase):
    def test_touching_meetings_are_not_clashes(self):
        self.assertEqual(check(ELEVEN), [])  # starts as Ben's block ends
        self.assertEqual(check(("12:00", "13:00")), [])  # ends as Asha's starts

    def test_one_minute_of_overlap_is_a_clash(self):
        self.assertEqual(check(("11:29", "12:29")), ["Ben busy 10:00-11:30"])
        self.assertEqual(check(("12:01", "13:01")), ["Asha busy 13:00-14:00"])

    def test_office_hours_and_length(self):
        self.assertEqual(check(("16:00", "17:00")), [])
        self.assertIn("outside office hours 09:00-17:00",
                      check(("16:01", "17:01")))
        self.assertIn("outside office hours 09:00-17:00",
                      check(("08:00", "09:00")))
        for slot in [("11:30", "12:00"), ("12:30", "11:30")]:
            self.assertIn("meeting must last one hour", check(slot))


class BadInput(unittest.TestCase):
    BAD = [None, 14, 14.0, "14:00", b"14", (), ("14:00",), {"a": 1, "b": 2},
           ("11:30", "12:30", "13:30"), (1130, 1230), (None, None),
           ("9:00", "10:00"), ("25:00", "26:00"), ("11:60", "12:60"),
           ("11:30\n", "12:30"), ([], {}), object()]

    def test_checks_report_instead_of_crashing(self):
        for bad in self.BAD:
            with self.subTest(bad=bad):
                self.assertTrue(check(bad))
                self.assertTrue(weak_check(bad))

    def test_loop_survives_a_bad_proposal(self):
        out = loop(Replay([None, ELEVEN]), check)
        self.assertEqual((out["status"], out["rounds"]), ("passed", 2))

    def test_unusable_verdicts_never_pass(self):
        for verdict in [None, True, "", "PASS", 0, ()]:
            with self.subTest(verdict=verdict):
                out = loop(Replay([TWO]), lambda slot: verdict)
                self.assertIsNone(out["slot"])

    def test_only_an_exact_pass_counts(self):
        def verdict(reply):
            return one_conversation(lambda chat: reply)[1](TWO)

        for reply in ["PASS", "  PASS\n"]:
            with self.subTest(reply=reply):
                self.assertEqual(verdict(reply), [])
        for reply in [None, 1, "", "pass", "PASS.", "PASSABLE", "PASS: but Noor",
                      "PASS but check Noor", "PASS\nactually no", "FAIL",
                      "I think it will PASS", b"PASS"]:
            with self.subTest(reply=reply):
                self.assertTrue(verdict(reply))

    def test_bad_round_limit(self):
        for limit in [0, -1, 2.5, "3", None, True]:
            with self.subTest(limit=limit):
                model = Replay([ELEVEN])
                out = loop(model, check, max_rounds=limit)
                self.assertEqual((out["status"], out["slot"], model.calls),
                                 ("bad_limit", None, []))


class Errors(unittest.TestCase):
    def fail_on_second_call(self, first):
        calls = []

        def call(*args):
            calls.append(args)
            if len(calls) > 1:
                raise RuntimeError("model down")
            return first(*args)

        return call

    def test_generator_error_keeps_history(self):
        out = loop(self.fail_on_second_call(Replay([TWO])), check)
        self.assertEqual((out["status"], out["slot"], out["rounds"]),
                         ("error", None, 1))
        self.assertEqual(out["history"], [(TWO, ["Noor busy 14:30-15:30"])])
        self.assertIn("generator", out["error"])

    def test_judge_error_keeps_history_and_never_passes(self):
        out = loop(Replay([TWO, ELEVEN]), self.fail_on_second_call(check))
        self.assertEqual((out["status"], out["slot"], out["rounds"]),
                         ("error", None, 2))
        self.assertEqual(out["history"][1], (ELEVEN, ["not judged"]))
        self.assertIn("judge", out["error"])


if __name__ == "__main__":
    unittest.main()
