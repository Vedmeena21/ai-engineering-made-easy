"""Retry-with-backoff-and-jitter, shown against a fake transport.

No network, no API key, no third-party library. The "server" is a plain
function that hands back a scripted status code (and sometimes a header)
instead of making a socket call. The point of the exercise is the retry
*decision logic*, not the mechanics of sending bytes over a network.

A real call would be an HTTP client's own request call with an explicit
timeout; here the fake transport stands in for that one call.
"""

import random
import time


class FakeResponse:
    """Stand-in for an HTTP response: a status code plus optional headers."""

    def __init__(self, status, headers=None, body=None):
        self.status = status
        self.headers = headers or {}
        self.body = body


class GiveUp(Exception):
    """Raised when the retry budget runs out without a success."""


def call_with_retry(transport, max_attempts=5, base_delay=0.01, max_delay=1.0,
                     sleep=time.sleep, rand=random.random):
    """Call transport() with retry, backoff and jitter.

    transport: returns a FakeResponse, or raises a connection error for a
    dropped connection with no response at all. Returns the FakeResponse
    on success (2xx); raises GiveUp if the attempt budget runs out, or
    re-raises a client error (4xx other than 429 and 408) immediately.
    response.waits lists the waits actually slept, for tests.
    """
    waits = []
    for attempt in range(1, max_attempts + 1):
        try:
            response = transport()
        except ConnectionError:
            # no response at all, but transient like a 5xx: back off and retry
            if attempt == max_attempts:
                break
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            jitter = delay * rand()
            wait = delay + jitter
            sleep(wait)
            waits.append(wait)
            continue

        status = response.status

        if 200 <= status < 300:
            response.waits = waits
            return response

        if status == 429 or status == 408:
            # both ask for the same request again, not a different one
            if attempt == max_attempts:
                break
            retry_after = response.headers.get("Retry-After", base_delay)
            sleep(retry_after)
            waits.append(retry_after)
            continue

        if 400 <= status < 500:
            # client error, not 429 or 408: retrying would get the same result
            raise RuntimeError(f"client error {status}, not retrying")

        # 5xx or anything else: treat as transient, back off and retry
        if attempt == max_attempts:
            break
        delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
        jitter = delay * rand()
        wait = delay + jitter
        sleep(wait)
        waits.append(wait)

    raise GiveUp(f"gave up after {max_attempts} attempts")


DROP = "DROP"  # sentinel: this call drops the connection instead of a status


def make_scripted_transport(statuses, headers_by_call=None):
    """Return a transport that replays a fixed list of statuses in order,
    repeating the last once the list runs out. An entry can be the DROP
    sentinel instead of a status, meaning that call raises ConnectionError.
    headers_by_call: optional list of header dicts matching statuses.
    """
    call_count = [0]

    def transport():
        index = min(call_count[0], len(statuses) - 1)
        call_count[0] += 1
        status = statuses[index]
        if status == DROP:
            raise ConnectionError("connection dropped")
        headers = {}
        if headers_by_call is not None:
            hi = min(index, len(headers_by_call) - 1)
            headers = headers_by_call[hi] or {}
        return FakeResponse(status, headers=headers, body={"status": status})

    transport.call_count = call_count
    return transport


def demo():
    print("Scenario 1: 500, 500, 200 -- recovers on the third call")
    transport = make_scripted_transport([500, 500, 200])
    response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                sleep=lambda s: None)
    print(f"  final status: {response.status}, calls made: "
          f"{transport.call_count[0]}, waits: {[round(w, 4) for w in response.waits]}")

    print("Scenario 2: always 429 with Retry-After -- loop obeys the header")
    transport = make_scripted_transport(
        [429, 429, 200],
        headers_by_call=[{"Retry-After": 0.3}, {"Retry-After": 0.3}, {}],
    )
    response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                sleep=lambda s: None)
    print(f"  final status: {response.status}, waits used: {response.waits} "
          f"(matches the server's Retry-After, not the loop's own backoff)")

    print("Scenario 3: always 404 -- no retry, stops on the first call")
    transport = make_scripted_transport([404])
    try:
        call_with_retry(transport, base_delay=0.01, sleep=lambda s: None)
    except RuntimeError as error:
        print(f"  stopped immediately: {error}, calls made: "
              f"{transport.call_count[0]}")

    print("Scenario 4: 408, 408, 200 -- a request timeout is retried, not rejected")
    transport = make_scripted_transport([408, 408, 200])
    response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                sleep=lambda s: None)
    print(f"  final status: {response.status}, calls made: "
          f"{transport.call_count[0]}, waits: {[round(w, 4) for w in response.waits]}")

    print("Scenario 5: dropped connection, dropped connection, 200 -- "
          "caught and retried like a 5xx")
    transport = make_scripted_transport([DROP, DROP, 200])
    response = call_with_retry(transport, base_delay=0.01, max_delay=0.2,
                                sleep=lambda s: None)
    print(f"  final status: {response.status}, calls made: "
          f"{transport.call_count[0]}, waits: {[round(w, 4) for w in response.waits]}")


if __name__ == "__main__":
    demo()
