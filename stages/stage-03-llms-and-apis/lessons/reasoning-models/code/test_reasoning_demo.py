"""Tests for the SIMULATED demo. Nothing here says anything about real models."""
import contextlib
import io
import random
import unittest

import reasoning_demo as d

SHAPES = ("inside", "separate")


def fixed(thinking=600, shape="inside"):
    return lambda limit: d.respond(shape, thinking, "1234", limit)


class NormaliseTest(unittest.TestCase):
    def test_both_shapes_give_the_same_record_and_cost(self):
        for limit in (100, 620, 1000):
            a, b = (d.normalise(d.respond(s, 600, "1234", limit)) for s in SHAPES)
            self.assertEqual(a, b)
            self.assertEqual(d.cost(a), d.cost(b))

    def test_thinking_not_counted_twice(self):
        record = d.normalise(fixed()(1000))
        self.assertEqual(d.cost(record), 100 * d.PRICE_IN + 640 * d.PRICE_OUT)

    def test_empty_and_partial(self):
        for shape in SHAPES:
            self.assertEqual(d.normalise(fixed(shape=shape)(600))["status"], "empty")
            partial = d.normalise(fixed(shape=shape)(620))
            self.assertEqual((partial["status"], partial["answer"]), ("partial", "12"))
            self.assertEqual(d.normalise(fixed(shape=shape)(640))["status"], "answered")

    def test_malformed(self):
        good = fixed()(1000)
        bad = [None, {}, {"usage": {}}, {**good, "stop": "???"}, {**good, "items": None},
               {**good, "usage": {**good["usage"], "output_tokens": 10}},
               {"state": "completed", "steps": []}]
        for raw in bad:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                d.normalise(raw)


class RetryTest(unittest.TestCase):
    def test_all_attempts_are_paid_for(self):
        record, spent, limits = d.call_with_retry(fixed(), 200, 4000)
        self.assertEqual((record["status"], limits), ("answered", [200, 400, 800]))
        self.assertEqual(spent, 3 * 100 + (200 + 400 + 640) * d.PRICE_OUT)
        self.assertGreater(spent, d.call_with_retry(fixed(), 1000, 4000)[1])

    def test_partial_is_retried(self):
        record, _, limits = d.call_with_retry(fixed(), 620, 4000)
        self.assertEqual((record["status"], limits), ("answered", [620, 1240]))

    def test_ceiling_reached(self):
        record, spent, limits = d.call_with_retry(fixed(), 100, 350)
        self.assertEqual((record["status"], limits), ("empty", [100, 200, 350]))
        self.assertEqual(spent, 300 + 650 * d.PRICE_OUT)

    def test_finished_response_without_text_is_not_retried(self):
        call = lambda limit: d.respond("inside", 600, "", limit)
        record, _, limits = d.call_with_retry(call, 1000, 4000)
        self.assertEqual((record["status"], limits), ("no_text", [1000]))

    def test_bad_limits(self):
        for limit, ceiling in ((0, 10), (20, 10)):
            with self.assertRaises(ValueError):
                d.call_with_retry(fixed(), limit, ceiling)


class PickerTest(unittest.TestCase):
    tasks = d.make_tasks(random.Random(0), 30)

    def model(self, rates):
        return d.make_model(random.Random(0), dict(zip(d.THINKING_NEEDED, rates)))

    def test_cheapest_level_meeting_bar(self):
        self.assertEqual(d.pick(self.model((1, 1, 1)), self.tasks, 0.9)[0], "low")
        self.assertEqual(d.pick(self.model((0, 1, 1)), self.tasks, 0.9)[0], "medium")

    def test_no_level_meets_bar(self):
        self.assertIsNone(d.pick(self.model((0, 0, 0)), self.tasks, 0.9)[0])
        counts, below = d.selection_study(5, 0.9, 3, dict.fromkeys(d.HIDDEN_PASS, 0))
        self.assertEqual((counts[None], below), (3, 0))

    def test_truncation_is_a_fail_even_with_matching_text(self):
        record = {"status": "partial", "answer": "7"}
        self.assertFalse(d.check((2, 3, 1), record))
        self.assertTrue(d.check((2, 3, 1), {**record, "status": "answered"}))
        result = d.evaluate(self.model((1, 1, 1)), self.tasks, "high", limit=100)
        self.assertEqual((result["rate"], result["cut"]), (0, 30))

    def test_picker_does_not_read_hidden_rates(self):
        saved = dict(d.HIDDEN_PASS)
        model = self.model((0, 1, 1))
        d.HIDDEN_PASS.clear()
        try:
            self.assertEqual(d.pick(model, self.tasks, 0.9)[0], "medium")
        finally:
            d.HIDDEN_PASS.update(saved)


class RunTest(unittest.TestCase):
    def test_larger_eval_set_picks_below_bar_less_often(self):
        self.assertGreater(d.selection_study(10, 0.85, 200)[1],
                           d.selection_study(200, 0.85, 200)[1])

    def test_output_is_deterministic_and_labelled(self):
        outputs = []
        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                d.main()
            outputs.append(out.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        self.assertTrue(outputs[0].startswith("SIMULATED"))


if __name__ == "__main__":
    unittest.main()
