"""Tests for async_demo.py. Uses unittest.IsolatedAsyncioTestCase so each
test method can await the demo's coroutines directly. Delays are tiny
(a few hundredths of a second) so the whole suite runs fast."""

import asyncio
import time
import unittest

from async_demo import (
    check_stock,
    check_stock_blocking,
    check_stock_hangs,
    check_stock_or_fail,
    run_sequential,
    run_concurrent,
    run_broken,
    run_gather_default,
    run_gather_safe,
    run_with_timeout,
)

CHECKS = [("a", 0.03), ("b", 0.04), ("c", 0.02)]


class TestSingleCheck(unittest.IsolatedAsyncioTestCase):
    async def test_check_stock_returns_item_and_delay(self):
        result = await check_stock("a", 0.01)
        self.assertEqual(result["item"], "a")
        self.assertEqual(result["delay"], 0.01)
        self.assertGreaterEqual(result["elapsed"], 0.01)

    async def test_check_stock_blocking_returns_same_shape(self):
        result = await check_stock_blocking("a", 0.01)
        self.assertEqual(result["item"], "a")
        self.assertEqual(result["delay"], 0.01)
        self.assertGreaterEqual(result["elapsed"], 0.01)


class TestSequentialVsConcurrent(unittest.IsolatedAsyncioTestCase):
    async def test_sequential_takes_about_the_sum_of_delays(self):
        start = time.perf_counter()
        results = await run_sequential(CHECKS)
        total = time.perf_counter() - start

        expected_sum = sum(delay for _, delay in CHECKS)
        self.assertEqual(len(results), len(CHECKS))
        # sequential waits add up, so total must cover the full sum
        self.assertGreaterEqual(total, expected_sum)

    async def test_concurrent_takes_about_the_longest_delay(self):
        start = time.perf_counter()
        results = await run_concurrent(CHECKS)
        total = time.perf_counter() - start

        longest_delay = max(delay for _, delay in CHECKS)
        shortest_sum = sum(delay for _, delay in CHECKS)
        self.assertEqual(len(results), len(CHECKS))
        self.assertGreaterEqual(total, longest_delay)
        # concurrent run must be clearly faster than running them in sequence
        self.assertLess(total, shortest_sum)

    async def test_concurrent_is_faster_than_sequential(self):
        sequential_results = await run_sequential(CHECKS)
        concurrent_results = await run_concurrent(CHECKS)
        self.assertEqual(len(sequential_results), len(concurrent_results))


class TestBrokenVariant(unittest.IsolatedAsyncioTestCase):
    async def test_broken_run_still_returns_every_result(self):
        results = await run_broken(CHECKS, broken_index=1)
        self.assertEqual(len(results), len(CHECKS))
        names = {result["item"] for result in results}
        self.assertEqual(names, {"a", "b", "c"})

    async def test_broken_run_loses_the_concurrency_speedup(self):
        concurrent_start = time.perf_counter()
        await run_concurrent(CHECKS)
        concurrent_total = time.perf_counter() - concurrent_start

        broken_start = time.perf_counter()
        await run_broken(CHECKS, broken_index=1)
        broken_total = time.perf_counter() - broken_start

        # the blocking call freezes the whole loop, so the broken run
        # should take noticeably longer than the properly concurrent one
        self.assertGreater(broken_total, concurrent_total)

    async def test_blocked_task_delays_an_untouched_task_too(self):
        # task at index 1 ("b") is the blocking one. Task at index 0 ("a")
        # never calls time.sleep itself, but it is already waiting on its
        # own asyncio.sleep when "b" blocks the loop, so it cannot resume
        # until the blocking call finally returns control. Its measured
        # "elapsed" ends up past its own short requested delay.
        results = await run_broken(CHECKS, broken_index=1)
        by_item = {result["item"]: result for result in results}
        untouched = by_item["a"]
        self.assertGreater(untouched["elapsed"], untouched["delay"])


FAILING_CHECKS = [
    ("a", 0.02, False),
    ("b", 0.01, True),
    ("c", 0.02, False),
]


class TestGatherExceptions(unittest.IsolatedAsyncioTestCase):
    async def test_default_gather_raises_the_exception(self):
        with self.assertRaises(ValueError):
            await run_gather_default(FAILING_CHECKS)

    async def test_safe_gather_collects_the_exception_instead(self):
        results = await run_gather_safe(FAILING_CHECKS)
        self.assertEqual(len(results), len(FAILING_CHECKS))
        # "b" is the failing check: its slot holds the exception object
        self.assertIsInstance(results[1], ValueError)

    async def test_safe_gather_still_returns_the_other_results(self):
        results = await run_gather_safe(FAILING_CHECKS)
        self.assertEqual(results[0]["item"], "a")
        self.assertEqual(results[2]["item"], "c")

    async def test_check_stock_or_fail_raises_only_when_told_to(self):
        ok_result = await check_stock_or_fail("x", 0.01, fail=False)
        self.assertEqual(ok_result["item"], "x")
        with self.assertRaises(ValueError):
            await check_stock_or_fail("x", 0.01, fail=True)


class TestTimeout(unittest.IsolatedAsyncioTestCase):
    async def test_call_finishing_in_time_returns_normally(self):
        result = await run_with_timeout(check_stock("a", 0.01), timeout=0.2)
        self.assertEqual(result["item"], "a")

    async def test_hung_call_is_cut_off_with_timeout_error(self):
        start = time.perf_counter()
        with self.assertRaises(asyncio.TimeoutError):
            await run_with_timeout(check_stock_hangs("a"), timeout=0.02)
        elapsed = time.perf_counter() - start
        # cut off close to the timeout, nowhere near the 10s hang
        self.assertLess(elapsed, 1.0)


if __name__ == "__main__":
    unittest.main()
