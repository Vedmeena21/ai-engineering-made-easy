"""Tests for the simulated provider service. Cost units are invented."""

import unittest

import prompt_cache_demo as demo


def words(count):
    return [f"w{i}" for i in range(count)]


def reads(rows):
    return [usage.read for _, usage in rows]


class BlockKeyTests(unittest.TestCase):
    def test_only_full_blocks_get_keys(self):
        self.assertEqual(len(demo.block_keys("t", words(3))), 0)
        self.assertEqual(len(demo.block_keys("t", words(11))), 2)

    def test_change_alters_that_key_and_all_later_ones(self):
        changed = words(16)
        changed[5] = "X"
        old = demo.block_keys("t", words(16))
        new = demo.block_keys("t", changed)
        self.assertEqual(old[0], new[0])
        for a, b in zip(old[1:], new[1:]):
            self.assertNotEqual(a, b)


class AccountingTests(unittest.TestCase):
    def test_minimum_prefix(self):
        rows = demo.scenario_minimum()
        self.assertEqual(reads(rows), [0, 0, 0, 8])
        self.assertEqual(rows[1][1].written, 0)
        self.assertEqual(rows[3][1].plain, 2)

    def test_parts_add_up_and_reads_are_whole_blocks(self):
        for size in range(1, 30):
            usage = demo.send_after_warmup(words(size), words(size))
            self.assertEqual(usage.read % demo.BLOCK, 0)
            self.assertEqual(usage.read + usage.written + usage.plain, size)

    def test_edit_position_limits_the_read(self):
        for position in range(24):
            changed = words(24)
            changed[position] = "X"
            usage = demo.send_after_warmup(words(24), changed)
            self.assertLessEqual(usage.read, position // demo.BLOCK * demo.BLOCK)

    def test_cold_then_warm(self):
        cold, warm = [u for _, u in demo.scenario_cold_then_warm()]
        self.assertEqual(cold.read, 0)
        self.assertGreater(warm.read, 0)
        self.assertLess(warm.units, cold.units)


class LifetimeTests(unittest.TestCase):
    def test_read_refreshes_then_expiry(self):
        self.assertEqual(reads(demo.scenario_lifetime()), [0, 16, 16, 0])

    def test_entry_expires_exactly_at_ttl(self):
        clock = demo.Clock()
        cache = demo.Cache(clock)
        cache.send("t", words(16))
        clock.advance(demo.TTL)
        self.assertEqual(cache.send("t", words(16)).read, 0)

    def test_pending_entry_is_not_delayed_by_later_calls(self):
        clock = demo.Clock()
        cache = demo.Cache(clock)
        cache.send("t", words(16))
        clock.advance(demo.WARMUP - 1)
        self.assertEqual(cache.send("t", words(16)).read, 0)
        clock.advance(1)
        self.assertEqual(cache.send("t", words(16)).read, 16)

    def test_long_lifetime_wins_for_spaced_calls(self):
        short = demo.total_for_spaced_calls(demo.TTL)
        long = demo.total_for_spaced_calls(demo.LONG_TTL)
        self.assertEqual((short, long), (8320, 4160))


class BreakpointTests(unittest.TestCase):
    def test_setup_puts_time_inside_a_full_block(self):
        self.assertEqual(len(demo.STABLE) % demo.BLOCK, 2)

    def test_marker_before_changing_line_reads(self):
        results = demo.timed_calls(True, True)
        self.assertEqual([u.read for u in results], [0, 12, 12])

    def test_marker_after_changing_line_writes_every_time(self):
        results = demo.timed_calls(False, True)
        self.assertEqual([u.read for u in results], [0, 0, 0])
        self.assertEqual([u.written for u in results], [16, 16, 16])

    def test_every_block_storage_still_reads_earlier_blocks(self):
        results = demo.timed_calls(False, False)
        self.assertEqual([u.read for u in results], [0, 12, 12])


class LookbackTests(unittest.TestCase):
    def second_read(self, added_blocks, lookback):
        clock = demo.Clock()
        cache = demo.Cache(clock, lookback=lookback)
        cache.send("t", words(16))
        clock.advance(demo.WARMUP)
        return cache.send("t", words(16 + added_blocks * demo.BLOCK)).read

    def test_default_is_unlimited(self):
        self.assertIsNone(demo.Cache(demo.Clock()).lookback)
        self.assertEqual(self.second_read(50, None), 16)

    def test_limit_counts_the_last_boundary(self):
        self.assertEqual(self.second_read(0, 1), 16)
        self.assertEqual(self.second_read(2, 3), 16)
        self.assertEqual(self.second_read(3, 3), 0)

    def test_scenario(self):
        rows = demo.scenario_lookback()
        self.assertEqual(reads(rows), [16, 0, 16])
        self.assertEqual(rows[1][1].written, 36)


class InvalidatorTests(unittest.TestCase):
    def setUp(self):
        self.results = {label: (demo.send_after_warmup(old, new).read, old, new)
                        for label, old, new in demo.invalidator_cases()}

    def read(self, label):
        return self.results[label][0]

    def test_early_changes_lose_everything(self):
        for label in ("time at the front, t=0 then t=3", "two tools swapped",
                      "JSON key order, unsorted"):
            self.assertEqual(self.read(label), 0, label)

    def test_sorted_keys_restore_the_full_hit(self):
        _, old, new = self.results["JSON key order, sorted"]
        self.assertEqual(old, new)
        self.assertEqual(self.read("JSON key order, sorted"),
                         len(new) // demo.BLOCK * demo.BLOCK)

    def test_late_edit_keeps_more_than_early_edit(self):
        self.assertLess(self.read("early turn edited"), self.read("late turn edited"))
        self.assertLess(self.read("late turn edited"),
                        self.read("turn appended instead"))


class DiagnosticTests(unittest.TestCase):
    def test_identical_and_extended(self):
        self.assertIsNone(demo.first_divergence(words(5), words(5)))
        self.assertIsNone(demo.first_divergence(words(5), words(8)))

    def test_changed_and_shortened(self):
        self.assertEqual(demo.first_divergence(["a", "b"], ["a", "c"]), 1)
        self.assertEqual(demo.first_divergence(words(8), words(5)), 5)
        self.assertIn("token 5 (block 1)", demo.diagnose(words(8), words(5)))


class ScopeAndConcurrencyTests(unittest.TestCase):
    def test_no_cross_tenant_read(self):
        self.assertEqual(reads(demo.scenario_tenants()), [0, 0, 16])

    def test_cold_burst_all_write(self):
        results = demo.concurrent_cold_start()
        self.assertEqual([u.written for u in results], [16] * 5)
        self.assertEqual(sum(u.read for u in results), 0)

    def test_warm_first_is_cheaper(self):
        results = demo.warm_first()
        self.assertEqual([u.read for u in results], [0, 16, 16, 16, 16])
        self.assertLess(sum(u.units for u in results),
                        sum(u.units for u in demo.concurrent_cold_start()))


class BreakEvenTests(unittest.TestCase):
    def test_formula_matches_simulated_totals(self):
        for ttl, rate, expected in ((demo.TTL, demo.WRITE, 2),
                                    (demo.LONG_TTL, demo.LONG_WRITE, 3)):
            self.assertEqual(demo.break_even(rate), expected)
            for uses in range(1, 6):
                plain, cached = demo.totals_for_uses(uses, ttl)
                self.assertEqual(cached < plain, uses >= expected)


class DeterminismTests(unittest.TestCase):
    def test_same_results_on_every_run(self):
        for scenario in (demo.scenario_cold_then_warm, demo.scenario_lifetime,
                         demo.scenario_breakpoint, demo.scenario_tenants):
            self.assertEqual(scenario(), scenario())


if __name__ == "__main__":
    unittest.main()
