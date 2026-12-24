import unittest

from api_requests_demo import (
    DROP,
    GiveUp,
    call_with_retry,
    make_scripted_transport,
)


class RecoversAfterServerErrors(unittest.TestCase):
    def test_succeeds_on_third_call(self):
        transport = make_scripted_transport([500, 500, 200])
        response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                    sleep=lambda s: None)
        self.assertEqual(response.status, 200)
        self.assertEqual(transport.call_count[0], 3)

    def test_waits_grow_between_attempts(self):
        transport = make_scripted_transport([500, 500, 200])
        # fix jitter at 0 so the growth is deterministic
        response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                    sleep=lambda s: None, rand=lambda: 0.0)
        self.assertEqual(len(response.waits), 2)
        self.assertLess(response.waits[0], response.waits[1])

    def test_gives_up_after_budget(self):
        transport = make_scripted_transport([500, 500, 500])
        with self.assertRaises(GiveUp):
            call_with_retry(transport, max_attempts=3, base_delay=0.01,
                             sleep=lambda s: None)


class RespectsRetryAfterOn429(unittest.TestCase):
    def test_uses_server_given_wait_not_own_backoff(self):
        transport = make_scripted_transport(
            [429, 429, 200],
            headers_by_call=[{"Retry-After": 5}, {"Retry-After": 5}, {}],
        )
        response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                    sleep=lambda s: None)
        self.assertEqual(response.status, 200)
        # both waits must equal the server's value, not a backoff formula
        self.assertEqual(response.waits, [5, 5])

    def test_gives_up_if_429_forever(self):
        transport = make_scripted_transport(
            [429, 429, 429],
            headers_by_call=[{"Retry-After": 0.01}] * 3,
        )
        with self.assertRaises(GiveUp):
            call_with_retry(transport, max_attempts=3, sleep=lambda s: None)


class DoesNotRetryClientErrors(unittest.TestCase):
    def test_404_stops_on_first_attempt(self):
        transport = make_scripted_transport([404])
        with self.assertRaises(RuntimeError):
            call_with_retry(transport, max_attempts=5, sleep=lambda s: None)
        self.assertEqual(transport.call_count[0], 1)

    def test_401_also_stops_without_retry(self):
        transport = make_scripted_transport([401, 200])
        with self.assertRaises(RuntimeError):
            call_with_retry(transport, max_attempts=5, sleep=lambda s: None)
        self.assertEqual(transport.call_count[0], 1)


class RetriesRequestTimeout(unittest.TestCase):
    def test_408_is_retried_not_rejected(self):
        transport = make_scripted_transport([408, 408, 200])
        response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                    sleep=lambda s: None)
        self.assertEqual(response.status, 200)
        self.assertEqual(transport.call_count[0], 3)

    def test_gives_up_if_408_forever(self):
        transport = make_scripted_transport([408, 408, 408])
        with self.assertRaises(GiveUp):
            call_with_retry(transport, max_attempts=3, base_delay=0.01,
                             sleep=lambda s: None)


class RecoversAfterDroppedConnection(unittest.TestCase):
    def test_connection_error_is_caught_and_retried_then_recovers(self):
        transport = make_scripted_transport([DROP, DROP, 200])
        response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                    sleep=lambda s: None)
        self.assertEqual(response.status, 200)
        self.assertEqual(transport.call_count[0], 3)
        # two dropped connections, each backed off before the retry
        self.assertEqual(len(response.waits), 2)

    def test_gives_up_if_connection_never_comes_back(self):
        transport = make_scripted_transport([DROP, DROP, DROP])
        with self.assertRaises(GiveUp):
            call_with_retry(transport, max_attempts=3, base_delay=0.01,
                             sleep=lambda s: None)


if __name__ == "__main__":
    unittest.main()
