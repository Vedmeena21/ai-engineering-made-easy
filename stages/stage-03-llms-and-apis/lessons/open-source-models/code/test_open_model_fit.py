import contextlib
import io
import unittest

import open_model_fit as m


class SizeTests(unittest.TestCase):
    def test_weight_bytes(self):
        self.assertEqual(m.weight_bytes(6_000_000_000, 4), 3 * m.GB)
        self.assertEqual(m.weight_bytes(6_000_000_000, 16), 12 * m.GB)

    def test_cache_bytes_per_token(self):
        self.assertEqual(m.kv_cache_bytes(24, 8, 128, 1, 1, 2), 98_304)

    def test_cache_grows_with_tokens_and_requests(self):
        one = m.kv_cache_bytes(24, 8, 128, 8192, 1, 2)
        self.assertEqual(one, 805_306_368)
        self.assertEqual(m.kv_cache_bytes(24, 8, 128, 8192, 4, 2), 4 * one)

    def test_quantised_weights_leave_cache_unchanged(self):
        low = m.fit(m.DENSE, 8 * m.GB)
        high = m.fit(dict(m.DENSE, bits=16), 8 * m.GB)
        self.assertEqual(low["cache"], high["cache"])


class FitTests(unittest.TestCase):
    def test_verdicts(self):
        self.assertTrue(m.fit(m.DENSE, 8 * m.GB)["fits"])
        self.assertTrue(m.fit(m.DENSE, 8 * m.GB, headroom=0)["fits"])
        self.assertFalse(m.fit(dict(m.DENSE, requests=4), 7 * m.GB)["fits"])

    def test_exact_budget_fits(self):
        total = m.fit(m.DENSE, m.GB)["total"]
        self.assertTrue(m.fit(m.DENSE, total)["fits"])
        self.assertFalse(m.fit(m.DENSE, total - 1)["fits"])

    def test_headroom_changes_verdict(self):
        bare = m.fit(m.DENSE, m.GB, headroom=0)["total"]
        self.assertFalse(m.fit(m.DENSE, bare)["fits"])

    def test_moe_uses_total_parameters(self):
        result = m.fit(m.MOE, 8 * m.GB)
        self.assertEqual(result["weights"], 20 * m.GB)
        self.assertFalse(result["fits"])


class QuantiseTests(unittest.TestCase):
    def test_error_grows_as_bits_shrink(self):
        errors = [m.mean_error(m.TOY_WEIGHTS, b) for b in (8, 4, 2)]
        self.assertLess(errors[0], errors[1])
        self.assertLess(errors[1], errors[2])

    def test_round_trip_within_half_step(self):
        integers, scale = m.quantise(m.TOY_WEIGHTS, 4)
        self.assertTrue(all(-7 <= i <= 7 for i in integers))
        for before, after in zip(m.TOY_WEIGHTS, m.dequantise(integers, scale)):
            self.assertLessEqual(abs(before - after), scale / 2 + 1e-12)

    def test_all_zero(self):
        self.assertEqual(m.mean_error([0.0, 0.0], 8), 0.0)


class ValidationTests(unittest.TestCase):
    def test_bad_inputs(self):
        bad = [
            lambda: m.weight_bytes(0, 4),
            lambda: m.weight_bytes(10, 4.5),
            lambda: m.weight_bytes(True, 4),
            lambda: m.kv_cache_bytes(24, -8, 128, 1, 1, 2),
            lambda: m.fit(m.DENSE, 0),
            lambda: m.fit(m.DENSE, m.GB, headroom=-0.1),
            lambda: m.quantise([], 8),
            lambda: m.quantise([1.0], 1),
        ]
        for call in bad:
            with self.assertRaises(ValueError):
                call()


class DemoTests(unittest.TestCase):
    def test_demo_is_deterministic_and_labelled(self):
        runs = []
        for _ in range(2):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                m.main()
            runs.append(out.getvalue())
        self.assertEqual(runs[0], runs[1])
        self.assertIn("estimates", runs[0])
        self.assertIn("assumed 20%", runs[0])


if __name__ == "__main__":
    unittest.main()
