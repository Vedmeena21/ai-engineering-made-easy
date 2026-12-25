import unittest

from rate_limiting_demo import (
    FakeClock, FakeServer, FixedWindowServer, TokenBucket, TwoBucketLimiter, make_calls,
    parse_limit_headers, pause_from_headers, run_mode, run_simulation,
)


class BucketTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()

    def test_refill_and_cap(self):
        b = TokenBucket(10, 2, self.clock)
        self.assertTrue(b.try_acquire(10))
        self.clock.sleep(2)
        self.assertTrue(b.try_acquire(4))
        self.assertFalse(b.try_acquire(1))
        self.clock.sleep(1000)
        b._refill()
        self.assertEqual(b.level, 10)

    def test_burst_then_wait(self):
        b = TokenBucket(5, 1, self.clock)
        for _ in range(5):
            self.assertTrue(b.try_acquire(1))
        self.assertFalse(b.try_acquire(1))
        self.assertAlmostEqual(b.wait_time(1), 1.0, places=3)
        b.acquire(1)
        self.assertAlmostEqual(self.clock.now(), 1.0, places=3)
        self.assertEqual(len(self.clock.sleeps), 1)

    def test_oversize_cost_raises(self):
        b = TokenBucket(5, 1, self.clock)
        for call in (b.try_acquire, b.wait_time, b.acquire):
            with self.assertRaises(ValueError):
                call(6)

    def test_negative_sleep_rejected(self):
        with self.assertRaises(ValueError):
            self.clock.sleep(-1)


class LimiterTests(unittest.TestCase):
    def test_refund_after_settle(self):
        clock = FakeClock()
        lim = TwoBucketLimiter(60, 1000, clock, safety=1.0)
        lim.reserve(400)
        self.assertEqual(lim.tokens.level, 600)
        lim.settle(400, 150)
        self.assertEqual(lim.tokens.level, 850)

    def test_settle_charges_overrun(self):
        clock = FakeClock()
        lim = TwoBucketLimiter(60, 1000, clock, safety=1.0)
        lim.reserve(100)
        lim.settle(100, 160)
        self.assertEqual(lim.tokens.level, 840)

    def test_reservation_is_all_or_nothing(self):
        clock = FakeClock()
        lim = TwoBucketLimiter(60, 1000, clock, safety=1.0)
        lim.tokens.level = 10
        self.assertFalse(lim.try_reserve(500))
        self.assertEqual(lim.requests.level, 60)

    def test_reserve_sleeps_on_clock(self):
        clock = FakeClock()
        lim = TwoBucketLimiter(60, 600, clock, safety=1.0)
        lim.reserve(600)
        lim.reserve(100)
        self.assertGreater(clock.now(), 0)


class HeaderTests(unittest.TestCase):
    def test_good_headers(self):
        h = parse_limit_headers({"X-Demo-Remaining-Requests": "7",
                                 "x-demo-remaining-tokens": " 1200 ",
                                 "x-demo-reset-seconds": "4.5",
                                 "Retry-After": "2"})
        self.assertEqual((h.remaining_requests, h.remaining_tokens,
                          h.reset_seconds, h.retry_after), (7, 1200, 4.5, 2))

    def test_garbage_and_missing(self):
        h = parse_limit_headers({"x-demo-remaining-requests": "lots",
                                 "x-demo-remaining-tokens": "-5",
                                 "x-demo-reset-seconds": "nan",
                                 "retry-after": "inf"})
        self.assertEqual((h.remaining_requests, h.remaining_tokens,
                          h.reset_seconds, h.retry_after), (None,) * 4)
        self.assertIsNone(parse_limit_headers(None).reset_seconds)
        self.assertIsNone(parse_limit_headers({}).remaining_tokens)

    def test_pause_rules(self):
        h = parse_limit_headers({"x-demo-remaining-tokens": "100",
                                 "x-demo-reset-seconds": "30"})
        # room = 500 - 100 + 1 = 401 of 1000 tokens, so 40.1 percent of the reset
        self.assertAlmostEqual(pause_from_headers(h, 0, 500, 60, 1000), 30 * 0.401)
        self.assertEqual(pause_from_headers(h, 0, 50, 60, 1000), 0)
        self.assertEqual(pause_from_headers(parse_limit_headers({}), 5, 5, 60, 1000), 0)

    def test_pause_never_exceeds_reset_and_shrinks_with_room(self):
        empty = parse_limit_headers({"x-demo-remaining-tokens": "0",
                                     "x-demo-reset-seconds": "30"})
        nearly = parse_limit_headers({"x-demo-remaining-tokens": "400",
                                      "x-demo-reset-seconds": "30"})
        self.assertEqual(pause_from_headers(empty, 0, 5000, 60, 1000), 30)
        self.assertLess(pause_from_headers(nearly, 0, 500, 60, 1000),
                        pause_from_headers(empty, 0, 500, 60, 1000))

    def test_pause_uses_request_limit_too(self):
        h = parse_limit_headers({"x-demo-remaining-requests": "0",
                                 "x-demo-reset-seconds": "60"})
        self.assertAlmostEqual(pause_from_headers(h, 1, 0, 60, 1000), 60 * 2 / 60)


class ServerTests(unittest.TestCase):
    def test_429_has_retry_after_and_headers(self):
        clock = FakeClock()
        server = FakeServer(clock, rpm=2, tpm=1000)
        self.assertEqual(server.handle(100).status, 200)
        self.assertEqual(server.handle(100).status, 200)
        resp = server.handle(100)
        self.assertEqual(resp.status, 429)
        h = parse_limit_headers(resp.headers)
        self.assertGreater(h.retry_after, 0)
        self.assertEqual(h.remaining_requests, 0)
        clock.sleep(h.retry_after)
        self.assertEqual(server.handle(100).status, 200)


class FixedWindowServerTests(unittest.TestCase):
    def test_refuses_until_boundary_then_resets(self):
        clock = FakeClock()
        server = FixedWindowServer(clock, rpm=2, tpm=1000)
        self.assertEqual(server.handle(100).status, 200)
        self.assertEqual(server.handle(100).status, 200)
        clock.sleep(50)
        resp = server.handle(100)
        self.assertEqual(resp.status, 429)
        h = parse_limit_headers(resp.headers)
        self.assertAlmostEqual(h.retry_after, 10.0, places=1)
        self.assertEqual(h.remaining_requests, 0)
        clock.sleep(h.retry_after)
        self.assertEqual(server.handle(100).status, 200)

    def test_token_limit_counts_in_window(self):
        server = FixedWindowServer(FakeClock(), rpm=100, tpm=500)
        self.assertEqual(server.handle(300).status, 200)
        self.assertEqual(server.handle(300).status, 429)


class SimulationTests(unittest.TestCase):
    def test_fifo_dispatch_order(self):
        r = run_mode("throttled")
        self.assertEqual(r.dispatch_order, list(range(40)))
        self.assertEqual(sorted(r.completed), list(range(40)))

    def test_throttled_zero_unthrottled_many(self):
        self.assertEqual(run_mode("throttled").count_429, 0)
        self.assertGreater(run_mode("unthrottled").count_429, 10)

    def test_unthrottled_still_finishes_every_call(self):
        self.assertEqual(sorted(run_mode("unthrottled").completed), list(range(40)))

    def test_header_pause_triggers(self):
        r = run_mode("headers only")
        self.assertGreater(r.pauses, 0)
        self.assertEqual(r.count_429, 0)

    def test_headers_only_is_shorter_than_full_reset_pauses(self):
        r = run_mode("headers only")
        self.assertLess(r.total_seconds, 135.1)
        self.assertEqual(sorted(r.completed), list(range(40)))

    def test_underestimate_exercises_debit_path(self):
        r = run_mode("underestimates")
        self.assertGreater(r.debited_tokens, 0)
        self.assertEqual(r.refunded_tokens, 0)
        self.assertEqual(sorted(r.completed), list(range(40)))

    def test_underestimate_beats_unthrottled_but_not_zero(self):
        r, u = run_mode("underestimates"), run_mode("unthrottled")
        self.assertGreater(r.count_429, 0)
        self.assertLess(r.count_429, u.count_429)

    def test_default_workload_refunds_never_debits(self):
        r = run_mode("throttled")
        self.assertGreater(r.refunded_tokens, 0)
        self.assertEqual(r.debited_tokens, 0)

    def test_window_server_can_refuse_a_matched_client(self):
        r = run_mode("window server")
        self.assertGreater(r.count_429, 0)
        self.assertEqual(sorted(r.completed), list(range(40)))

    def test_make_calls_est_fraction(self):
        for c in make_calls(10, est_fraction=0.6):
            self.assertEqual(c.est_tokens, round(c.actual_tokens * 0.6))

    def test_in_flight_cap(self):
        clock = FakeClock()
        server = FakeServer(clock, 600, 600000)
        r = run_simulation(make_calls(6), server, clock, max_in_flight=1)
        # one at a time: total time is the sum of the latencies
        self.assertAlmostEqual(r.total_seconds, sum(c.latency for c in make_calls(6)))

    def test_deterministic(self):
        a, b = run_mode("throttled"), run_mode("throttled")
        self.assertEqual((a.count_429, a.total_seconds, a.completed),
                         (b.count_429, b.total_seconds, b.completed))
        u1, u2 = run_mode("unthrottled"), run_mode("unthrottled")
        self.assertEqual((u1.count_429, u1.total_seconds), (u2.count_429, u2.total_seconds))


if __name__ == "__main__":
    unittest.main()
