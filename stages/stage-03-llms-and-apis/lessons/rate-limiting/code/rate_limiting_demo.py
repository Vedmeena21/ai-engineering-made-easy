"""Rate limiting demo: token buckets, a fake server, and a simulated queue.

Stdlib only. No network and no API key. Time is fake: a FakeClock moves
forward only when something sleeps or the simulation jumps to the next event.
All numbers (limits, header names, token counts) are invented for the demo.
"""
import heapq
import itertools
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

EPS = 1e-9


# ---------- clock ----------

class FakeClock:
    """A clock that only moves when told to. Records every sleep."""

    def __init__(self, start=0.0):
        self._now = float(start)
        self.sleeps = []

    def now(self):
        return self._now

    def sleep(self, seconds):
        if seconds < 0:
            raise ValueError("cannot sleep a negative time")
        self.sleeps.append(seconds)
        self._now += seconds


# ---------- token bucket ----------

class TokenBucket:
    """Holds up to `capacity` units and refills `refill_per_sec` units a second."""

    def __init__(self, capacity, refill_per_sec, clock):
        if capacity <= 0 or refill_per_sec <= 0:
            raise ValueError("capacity and refill rate must be positive")
        self.capacity = float(capacity)
        self.refill_per_sec = float(refill_per_sec)
        self.clock = clock
        self.level = float(capacity)
        self._last = clock.now()

    def _refill(self):
        now = self.clock.now()
        gained = (now - self._last) * self.refill_per_sec
        self.level = min(self.capacity, self.level + gained)
        self._last = now

    def _check_cost(self, cost):
        if cost > self.capacity:
            raise ValueError("cost %s is larger than capacity %s" % (cost, self.capacity))

    def can_afford(self, cost):
        self._check_cost(cost)
        self._refill()
        return self.level >= cost - EPS

    def try_acquire(self, cost=1):
        if not self.can_afford(cost):
            return False
        self.level -= cost
        return True

    def wait_time(self, cost=1):
        """Seconds until `cost` units are available (0 if available now)."""
        if self.can_afford(cost):
            return 0.0
        return (cost - self.level) / self.refill_per_sec + EPS

    def acquire(self, cost=1):
        """Block (on the fake clock) until the cost can be paid."""
        wait = self.wait_time(cost)
        if wait > 0:
            self.clock.sleep(wait)
        if not self.try_acquire(cost):
            raise RuntimeError("bucket still short after waiting")

    def refund(self, amount):
        self._refill()
        self.level = min(self.capacity, self.level + amount)

    def debit(self, amount):
        """Take units without checking. The level may go below zero."""
        self._refill()
        self.level -= amount


# ---------- two-bucket limiter ----------

class TwoBucketLimiter:
    """Requests per minute and tokens per minute, both must have room.

    `safety` shrinks both limits a little so rounding never lets the
    client send a call the server would refuse.
    """

    def __init__(self, rpm, tpm, clock, safety=0.95):
        self.requests = TokenBucket(rpm * safety, rpm * safety / 60.0, clock)
        self.tokens = TokenBucket(tpm * safety, tpm * safety / 60.0, clock)
        self.clock = clock

    def wait_time(self, est_tokens):
        return max(self.requests.wait_time(1), self.tokens.wait_time(est_tokens))

    def try_reserve(self, est_tokens):
        """Reserve 1 request and `est_tokens` tokens, or reserve nothing."""
        if not (self.requests.can_afford(1) and self.tokens.can_afford(est_tokens)):
            return False
        self.requests.try_acquire(1)
        self.tokens.try_acquire(est_tokens)
        return True

    def reserve(self, est_tokens):
        """Sleep on the clock until the reservation fits, then take it."""
        wait = self.wait_time(est_tokens)
        if wait > 0:
            self.clock.sleep(wait)
        if not self.try_reserve(est_tokens):
            raise RuntimeError("limiter still short after waiting")

    def settle(self, est_tokens, actual_tokens):
        """Replace the estimate with real usage once the call returns."""
        diff = est_tokens - actual_tokens
        if diff > 0:
            self.tokens.refund(diff)
        elif diff < 0:
            self.tokens.debit(-diff)


# ---------- headers ----------

@dataclass
class LimitHeaders:
    remaining_requests: Optional[float] = None
    remaining_tokens: Optional[float] = None
    reset_seconds: Optional[float] = None
    retry_after: Optional[float] = None


def _to_number(value):
    """Return a finite, non-negative float, or None for anything else."""
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number) or number < 0:
        return None
    return number


def parse_limit_headers(headers):
    """Read the rate limit headers defensively. Missing or garbage gives None."""
    lowered = {str(k).lower(): v for k, v in (headers or {}).items()}
    return LimitHeaders(
        remaining_requests=_to_number(lowered.get("x-demo-remaining-requests")),
        remaining_tokens=_to_number(lowered.get("x-demo-remaining-tokens")),
        reset_seconds=_to_number(lowered.get("x-demo-reset-seconds")),
        retry_after=_to_number(lowered.get("retry-after")),
    )


def pause_from_headers(limits, low_requests, low_tokens, rpm, tpm):
    """Seconds to pause when the server says it is nearly out, else 0.

    The pause is only as long as needed to regain room, not the full reset.
    Near empty, the reset time is roughly the time to refill the whole limit,
    so regaining `room` units takes about reset_seconds * room / limit. Room is
    the gap between the remaining count and the low-water mark, plus one unit.
    The larger of the request and token fractions wins, capped at 1.
    """
    if limits.reset_seconds is None:
        return 0.0
    fraction = 0.0
    if limits.remaining_requests is not None and limits.remaining_requests <= low_requests:
        fraction = max(fraction, (low_requests - limits.remaining_requests + 1) / rpm)
    if limits.remaining_tokens is not None and limits.remaining_tokens <= low_tokens:
        fraction = max(fraction, (low_tokens - limits.remaining_tokens + 1) / tpm)
    return limits.reset_seconds * min(1.0, fraction)


# ---------- fake server ----------

@dataclass
class Response:
    status: int
    headers: dict = field(default_factory=dict)


class FakeServer:
    """Enforces its own requests-per-minute and tokens-per-minute limits."""

    def __init__(self, clock, rpm, tpm):
        self.requests = TokenBucket(rpm, rpm / 60.0, clock)
        self.tokens = TokenBucket(tpm, tpm / 60.0, clock)
        self.calls_seen = 0

    def _reset_seconds(self):
        """Seconds until both buckets are full again."""
        r = (self.requests.capacity - self.requests.level) / self.requests.refill_per_sec
        t = (self.tokens.capacity - self.tokens.level) / self.tokens.refill_per_sec
        return max(r, t)

    def _headers(self, retry_after=None):
        headers = {
            "x-demo-remaining-requests": str(int(self.requests.level)),
            "x-demo-remaining-tokens": str(int(self.tokens.level)),
            "x-demo-reset-seconds": "%.1f" % self._reset_seconds(),
        }
        if retry_after is not None:
            headers["retry-after"] = "%.2f" % retry_after
        return headers

    def handle(self, tokens_used):
        self.calls_seen += 1
        if tokens_used > self.tokens.capacity:
            raise ValueError("call larger than the whole token limit")
        wait = max(self.requests.wait_time(1), self.tokens.wait_time(tokens_used))
        if wait > 0:
            return Response(429, self._headers(retry_after=math.ceil(wait * 100) / 100))
        self.requests.try_acquire(1)
        self.tokens.try_acquire(tokens_used)
        return Response(200, self._headers())


class FixedWindowServer:
    """Counts in fixed one-minute windows that reset all at once.

    Unlike the bucket server, a burst at the end of one window and another at
    the start of the next both fit, and room only returns at the boundary.
    """

    WINDOW = 60.0

    def __init__(self, clock, rpm, tpm):
        self.clock = clock
        self.rpm = rpm
        self.tpm = tpm
        self.calls_seen = 0
        self._window = 0
        self._requests = 0
        self._tokens = 0

    def _roll(self):
        window = int(self.clock.now() // self.WINDOW)
        if window != self._window:
            self._window, self._requests, self._tokens = window, 0, 0

    def _until_boundary(self):
        return (self._window + 1) * self.WINDOW - self.clock.now()

    def _headers(self, retry_after=None):
        headers = {
            "x-demo-remaining-requests": str(self.rpm - self._requests),
            "x-demo-remaining-tokens": str(self.tpm - self._tokens),
            "x-demo-reset-seconds": "%.1f" % self._until_boundary(),
        }
        if retry_after is not None:
            headers["retry-after"] = "%.2f" % retry_after
        return headers

    def handle(self, tokens_used):
        self.calls_seen += 1
        if tokens_used > self.tpm:
            raise ValueError("call larger than the whole token limit")
        self._roll()
        if self._requests + 1 > self.rpm or self._tokens + tokens_used > self.tpm:
            wait = math.ceil((self._until_boundary() + EPS) * 100) / 100
            return Response(429, self._headers(retry_after=wait))
        self._requests += 1
        self._tokens += tokens_used
        return Response(200, self._headers())


# ---------- simulated queue ----------

@dataclass
class Call:
    id: int
    est_tokens: int
    actual_tokens: int
    latency: float


@dataclass
class SimResult:
    count_429: int = 0
    total_seconds: float = 0.0
    dispatch_order: list = field(default_factory=list)
    completed: list = field(default_factory=list)
    pauses: int = 0
    refunded_tokens: float = 0.0
    debited_tokens: float = 0.0


def make_calls(n, est_tokens=450, est_fraction=None):
    """Deterministic workload. By default actual use is at or under the estimate.

    With `est_fraction`, each estimate is that share of the actual use, so the
    client underestimates and settle has to debit the difference.
    """
    calls = []
    for i in range(n):
        actual = 250 + (i * 37) % 200
        latency = 1.0 + (i % 4) * 0.5
        est = est_tokens if est_fraction is None else round(actual * est_fraction)
        calls.append(Call(i, est, actual, latency))
    return calls


def run_simulation(calls, server, clock, max_in_flight, limiter=None,
                   use_headers=False, low_requests=0, low_tokens=0,
                   rpm=1, tpm=1):
    """Run queued calls in FIFO order with an in-flight cap, using events."""
    result = SimResult()
    start = clock.now()
    queue = deque(calls)
    events = []
    seq = itertools.count()
    in_flight = 0
    pause_until = 0.0

    def push(at, kind, payload):
        heapq.heappush(events, (at, next(seq), kind, payload))

    def send(call):
        resp = server.handle(call.actual_tokens)
        if resp.status == 429:
            result.count_429 += 1
            retry = parse_limit_headers(resp.headers).retry_after or 0.01
            push(clock.now() + retry, "resend", call)
        else:
            push(clock.now() + call.latency, "done", (call, resp))

    def dispatch_ready():
        nonlocal in_flight
        while queue and in_flight < max_in_flight and clock.now() >= pause_until:
            if limiter and not limiter.try_reserve(queue[0].est_tokens):
                return
            call = queue.popleft()
            in_flight += 1
            result.dispatch_order.append(call.id)
            send(call)

    def finish(call, resp):
        nonlocal in_flight, pause_until
        in_flight -= 1
        result.completed.append(call.id)
        if limiter:
            limiter.settle(call.est_tokens, call.actual_tokens)
            diff = call.est_tokens - call.actual_tokens
            result.refunded_tokens += max(diff, 0)
            result.debited_tokens += max(-diff, 0)
        if use_headers:
            pause = pause_from_headers(parse_limit_headers(resp.headers),
                                       low_requests, low_tokens, rpm, tpm)
            if pause > 0:
                pause_until = max(pause_until, clock.now() + pause)
                result.pauses += 1

    def next_wake():
        if not queue or in_flight >= max_in_flight:
            return None
        if clock.now() < pause_until:
            return pause_until
        if limiter:
            return clock.now() + limiter.wait_time(queue[0].est_tokens)
        return None

    while queue or events:
        dispatch_ready()
        times = [t for t in (events[0][0] if events else None, next_wake()) if t is not None]
        if not times:
            break
        clock.sleep(max(0.0, min(times) - clock.now()))
        while events and events[0][0] <= clock.now() + EPS:
            _, _, kind, payload = heapq.heappop(events)
            if kind == "resend":
                send(payload)
            else:
                finish(*payload)
    result.total_seconds = clock.now() - start
    return result


# ---------- demo ----------

RPM, TPM, IN_FLIGHT, N_CALLS = 60, 6000, 8, 40


MODES = ("unthrottled", "headers only", "throttled", "underestimates", "window server")


def run_mode(mode):
    clock = FakeClock()
    server = FixedWindowServer(clock, RPM, TPM) if mode == "window server" \
        else FakeServer(clock, RPM, TPM)
    calls = make_calls(N_CALLS, est_fraction=0.6 if mode == "underestimates" else None)
    if mode == "unthrottled":
        return run_simulation(calls, server, clock, IN_FLIGHT)
    if mode == "headers only":
        return run_simulation(calls, server, clock, IN_FLIGHT, use_headers=True,
                              low_requests=2, low_tokens=450 * IN_FLIGHT,
                              rpm=RPM, tpm=TPM)
    limiter = TwoBucketLimiter(RPM, TPM, clock)
    return run_simulation(calls, server, clock, IN_FLIGHT, limiter=limiter)


def main():
    print("%d calls, %d in flight, server limit %d req/min and %d tokens/min"
          % (N_CALLS, IN_FLIGHT, RPM, TPM))
    print("%-14s %6s %9s %8s %8s" % ("client", "429s", "seconds", "refund", "debit"))
    for mode in MODES:
        r = run_mode(mode)
        print("%-14s %6d %9.1f %8d %8d" % (mode, r.count_429, r.total_seconds,
                                          r.refunded_tokens, r.debited_tokens))


if __name__ == "__main__":
    main()
