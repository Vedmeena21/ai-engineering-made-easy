import unittest

from compare import (CASES, FakeModel, agent, careless_compare, compare, hybrid,
                     workflow)

DESIGNS = (workflow, agent, hybrid)
OLD, NEW, UNSURE = "inkpress: too old", "inkpress: ok", "inkpress: unknown"


def run(design, files, careless=False):
    model = FakeModel(careless)
    return design(model, files), model.calls


class CompareTest(unittest.TestCase):
    def test_versions_compare_as_numbers(self):
        self.assertEqual(compare("2.9", need="2.10"), "too old")
        self.assertEqual(compare("2.10", need="2.9"), "ok")
        self.assertEqual(compare("2.9.1"), "too old")
        self.assertEqual(compare("2.10"), "ok")
        self.assertEqual(compare("10.0"), "ok")

    def test_unreadable_versions(self):
        for bad in ("", "abc", "2..1", ".2", "2.", "-1", "2.10.0rc1",
                    "2.*", "9" * 5000):
            self.assertEqual(compare(bad), "unknown", bad[:20])


class CaseTest(unittest.TestCase):
    def test_answers_and_call_counts(self):
        expected = {  # (answer, calls) for workflow, agent, hybrid
            "flat": [(OLD, 2), (OLD, 3), (OLD, 2)],
            "nested": [(UNSURE, 2), (OLD, 4), (OLD, 5)],
            "careless": [(OLD, 2), (NEW, 2), (OLD, 2)],
            "stale comment": [(NEW, 2), (NEW, 3), (NEW, 2)],
        }
        self.assertEqual(set(expected), set(CASES))
        for case, (files, careless) in CASES.items():
            got = [run(design, files, careless) for design in DESIGNS]
            self.assertEqual(got, expected[case], case)


class PinTest(unittest.TestCase):
    def check(self, text, answer):
        for design in DESIGNS:
            got = run(design, {"requirements.txt": text})[0]
            self.assertEqual(got, answer, (design.__name__, text))

    def test_other_packages_are_ignored(self):
        for name in ("other-inkpress", "other_inkpress", "other.inkpress",
                     "myinkpress"):
            self.check(name + "==9.0\n", UNSURE)
            self.check(name + "==9.0\ninkpress==2.9.1\n", OLD)

    def test_spaces_and_letter_case(self):
        self.check("inkpress == 2.12.0\n", NEW)
        self.check("Inkpress==2.12.0\n", NEW)
        self.check("INKPRESS == 2.9.1\n", OLD)

    def test_careless_compare_is_wrong_on_purpose(self):
        self.assertEqual(careless_compare("2.9.1", "2.10.0"), "ok")
        self.assertEqual(compare("2.9.1", "2.10.0"), "too old")


class MalformedInputTest(unittest.TestCase):
    def test_bad_files_give_unknown(self):
        bad = [
            {},
            {"requirements.txt": ""},
            {"requirements.txt": "\x00 not a requirements file"},
            {"requirements.txt": "inkpress==\n"},
            {"requirements.txt": "inkpress==two.ten\n"},
            {"requirements.txt": "inkpress==2..1\n"},
            {"requirements.txt": "-r \n"},
            {"requirements.txt": "-r missing.txt\n"},
            {"requirements.txt": "-r requirements.txt\n"},  # include cycle
        ]
        for files in bad:
            for design in DESIGNS:
                answer, calls = run(design, files)
                self.assertEqual(answer, UNSURE, (design.__name__, files))
                self.assertLessEqual(calls, 7)
                # The careless model may give a wrong answer, but must not crash.
                self.assertIn(run(design, files, True)[0], (OLD, NEW, UNSURE))


if __name__ == "__main__":
    unittest.main()
