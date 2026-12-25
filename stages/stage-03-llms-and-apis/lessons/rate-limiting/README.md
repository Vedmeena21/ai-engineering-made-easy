# Rate limiting

## The idea in a paragraph

A provider gives each account a fixed amount of capacity per unit of time and refuses work that would go over it. Stage 1 (API Requests) covered what to do after a refusal, including backoff and Retry-After. This lesson adds the other half. A client that counts what it spends and paces itself avoids most refusals in the first place, which is cheaper than discovering the limit one 429 at a time. Language model APIs limit two things at once: how many calls you make, and how much text those calls carry. The tool for this is a token bucket, one per limit. The lesson builds a limiter from two of them, reads the signals a server sends back, and compares five clients against simulated servers.

## How it works

### Two limits at once

A request limit counts calls, whatever their size. A token limit counts the amount of text processed. A call can pass one and fail the other, so every active limit must be satisfied together; the tightest decides. Limits vary by account, model, plan tier and time, so every limit in the demo is invented. Real code should read its limits from configuration.

Output length is not known until a call finishes, so something has to be assumed up front. Whether the output ceiling counts at admission varies by provider, so check yours. A ceiling near the realistic answer size is a safe default when you do not know how your provider counts.

### The token bucket

Think of a bucket that holds credits, a word used to keep it apart from a language model token. The parts:

- Capacity, the most it can hold. This sets the largest burst: a quiet client with a full bucket can spend a lot at once.
- Refill rate, credits added per second. This sets the long-run average, whatever the burst size.
- Cost, what one call takes. For a request limit the cost is one. For a token limit it is the estimated token count.
- Level, what is in the bucket right now.

One decision goes like this. Add (elapsed time times refill rate) credits, never above capacity. If the level covers the cost, subtract the cost and allow the call. Otherwise leave the bucket alone and either reject the call or compute the wait, (cost minus level) divided by refill rate, and sleep.

Three details matter. A rejected check must not drain the bucket. A cost larger than capacity can never succeed, so it should raise an error instead of waiting forever. And the clock is a parameter, so tests move fake time instantly.

The class below is the whole mechanism. `FakeClock`, defined earlier in the file, only moves when something sleeps.

```python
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
```

`refund` and `debit` exist for the next piece: correcting a charge once real usage is known. `debit` may push the level below zero, because an overrun that already happened cannot be refused. The default demo workload never overruns its estimates, but one demo row deliberately underestimates, so the debit path runs there. A client that underestimates can still be refused with a 429.

### Reserve and settle with two buckets

The limiter below holds one bucket for requests and one for tokens. `reserve` takes one request and the estimated tokens before the call is sent, and takes nothing if either bucket is short. `settle` runs when the call returns and replaces the estimate with the real count: a refund when the call used less than estimated, an extra debit when it used more.

`safety` shrinks both limits by five percent, because a client that aims exactly at the line crosses it now and then.

```python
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
```

### Reading what the server says

Even a well-paced client gets a 429 sometimes, so read the response. Servers send the remaining budget, when it is replenished, and how long to wait. Names, units and presence differ between vendors, and the shared header standard is still a draft. Parse defensively:

- Treat every header as optional; missing or malformed means unknown.
- Look names up in lower case; header names are case-insensitive.
- Convert to one unit and reject negative or absurd values.
- Treat remaining counts as hints, not promises.
- Keep vendor-specific names behind a small adapter.

Reset describes replenishment, not when to retry. The demo uses invented `x-demo-` names.

Retry-After may be a number of seconds or an HTTP date. `parse_limit_headers` returns None for a date, so a date counts as unknown.

```python
def parse_limit_headers(headers):
    """Read the rate limit headers defensively. Missing or garbage gives None."""
    lowered = {str(k).lower(): v for k, v in (headers or {}).items()}
    return LimitHeaders(
        remaining_requests=_to_number(lowered.get("x-demo-remaining-requests")),
        remaining_tokens=_to_number(lowered.get("x-demo-remaining-tokens")),
        reset_seconds=_to_number(lowered.get("x-demo-reset-seconds")),
        retry_after=_to_number(lowered.get("retry-after")),
    )
```

Not every 429 means wait. With some providers, an exhausted quota or spending cap also comes back as a 429, and waiting does not fix it. Read the error code or body, not just the status, and if the cause is spend or quota, stop and surface the error to a person.

### Queueing and concurrency

Rate control answers how fast work may start, and the token bucket does that. Concurrency control answers how many calls may be in flight at once, and a semaphore does that. They are different tools. A semaphore knows nothing about time or tokens, so it does not limit rate. A bucket alone does not bound open connections or the pile-up when responses get slow. Use both.

Work that cannot go yet waits in a queue in front of the limiter. The demo queue is first in, first out, a design choice of this demo that keeps a large request from being starved by a stream of small ones. The cost is head-of-line blocking: one big request at the front delays smaller ones that would fit.

An in-process bucket protects one process; several processes sharing an account need a shared store or central limiter. When the required wait exceeds what you can afford, fail or defer the work. Semaphore leaks, multi-process limiting and stacked retries are described here only, not demonstrated; the demo uses a plain in-flight counter instead of a semaphore.

## A small version in code

The `code/` folder holds `rate_limiting_demo.py` and its tests. It uses only the Python standard library, makes no network call and needs no API key. Time is fake, so the run finishes instantly and prints the same output every time.

The file also has a `FakeServer` that enforces its own request and token limits with two buckets and answers 200 or 429, with Retry-After on a 429 and invented remaining and reset headers on both. It uses the same bucket idea as the client's limiter, so zero 429s for the throttled client is a property of two matching models, not evidence about real servers. `FixedWindowServer` breaks that match: it counts in fixed one-minute windows that reset all at once. `make_calls` builds a fixed workload. By default actual token use is at or under the estimate. With `est_fraction` the estimate is a share of actual use, so the client underestimates.

The simulation core, `run_simulation` in the code file, runs calls through a FIFO queue with an in-flight cap, advancing the fake clock from event to event. With a `limiter`, `dispatch_ready` sends the front call only if `try_reserve` succeeds, and `finish` settles the estimate. On a 429, `send` resends after the Retry-After value, or after a fixed 0.01 seconds when there is none, with no backoff. A real client would fall back to Stage 1 backoff there. With `use_headers`, `finish` pauses dispatching when the headers say the budget is nearly gone, using the function below. The pause is only as long as needed: near empty the reset time is about the time to refill the whole limit, so regaining a smaller amount of room takes the matching fraction of it.

```python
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
```

The demo runs five clients against the same 40 calls:

```python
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
```

The unthrottled client sends as fast as the cap allows. The headers-only client pauses when remaining counts get low, for the share of the reset time that regains the missing room. The throttled client uses `TwoBucketLimiter` and ignores headers. The underestimating client uses the same limiter but reserves only 60 percent of each call's real tokens, so `settle` has to debit the rest. The last row is the throttled client against `FixedWindowServer`. Running `python3 rate_limiting_demo.py` in the `code/` folder printed this. The refund and debit columns are token totals the limiter settled.

```text
40 calls, 8 in flight, server limit 60 req/min and 6000 tokens/min
client           429s   seconds   refund    debit
unthrottled       147      81.1        0        0
headers only        0     102.3        0        0
throttled           0      90.0     4140        0
underestimates      3      86.1        0     5544
window server      14     122.5     4140        0
```

All limits are invented: 60 requests and 6000 tokens per minute, 8 calls in flight, 40 calls.

### What the output shows

The unthrottled client collected 147 refusals. That count is a simulated-run figure: it is what this fake server, this workload and this client produced, not a measurement of any real provider. It still finished in the least simulated time, 81.1 seconds, because every refusal came with an exact wait.

The throttled client had no refusals and finished in 90.0 seconds. Both it and the unthrottled client are bounded by the token limit, and the request limit never binds. The gap to the unthrottled client is almost all the five percent safety margin: a separate run with `safety=1.0` finished in 82.7 seconds, still with no refusals. The remaining difference comes from reserving on estimates that exceed actual use until `settle` refunds them. The zero is circular, though. Client and server use the same bucket model, so the match is built in.

The headers-only client had no refusals and finished in 102.3 seconds, about twelve seconds behind the bucket client. Its pause is proportional to the room it needs, not the whole reset, so it is a fairer comparison than a rule that waits for the full reset. Likely it still trails because it reacts after the budget is already low, from responses that arrive late, while the bucket client tracks reservations as it sends. The run did not measure that cause.

The underestimating client reserved 60 percent of the real tokens. Its debit column shows 5544 tokens charged back at settle time, so the debit path ran. It took 3 refusals, fewer than the unthrottled 147 but not zero. Underestimating lets calls out slightly too early, and the correction arrives only when a call returns. The bucket level goes negative, so the next reservations wait longer.

The last row breaks the match between client and server. The window server resets everything at once, and the bucket client does not know where the boundary is, so it took 14 refusals and 122.5 seconds. The gap between this row and the bucket server row shows how much of the zero-refusal result depended on the model matching. Margins and header checks reduce that risk, not remove it.

### Running the tests

From the `code/` folder, run `python3 -m unittest`. The tests use the fake clock and finish in milliseconds. They cover burst then wait, oversize cost, all-or-nothing reservation, settle refund and overrun, garbage headers, the proportional pause, both server models, the debit path in the demo, FIFO order and the in-flight cap.

## Where it goes wrong

- Counting only requests and ignoring tokens, or the reverse. The tightest limit decides, so both need a bucket.
- Treating every 429 as retryable. A spend or quota cause is not fixed by waiting.
- Retrying without backoff (see Stage 1), or assuming headers are present and identical across vendors.
- Charging the bucket on a rejected check, or letting a cost larger than capacity wait forever.
- Releasing a semaphore permit only on success, which leaks permits on errors (described here, not demonstrated), or believing a semaphore limits rate.
- Running one limiter per process when several processes share an account.
- Stacking retries on top of a client library that already retries, which multiplies attempts.
- Setting an enormous output ceiling just in case, or reading a remaining count as a promise.
- Trusting the demo's numbers as real-service speed.

## Check yourself

1. Why can one client pass the request limit and still be refused?
2. What does the capacity of a token bucket control, and what does the refill rate control?
3. A call costs more than the bucket holds right now. What should the limiter do, and what must it not do?
4. Why is the clock passed into the limiter instead of read inside it?
5. How do a semaphore and a token bucket differ in what they protect?
6. Where are the retry hint and backoff covered?
7. Why must header parsing be defensive?
8. A 429 arrives with no wait hint and the message mentions a spending cap. Should the client retry?
9. In the demo output, the throttled client has zero refusals but finishes later than the unthrottled one. Why is that not a contradiction of the lesson, and why does the zero not prove the limiter works against real servers?

<details>
<summary>Answers</summary>

1. A token limit is tracked alongside the request limit, and the tightest limit decides. A call can fit the count of calls and still carry too much text.
2. Capacity bounds the largest burst. The refill rate bounds the long-run average.
3. It should leave the bucket unchanged and wait for (cost minus level) divided by the refill rate. It must not deduct anything on the failed check.
4. Tests can then advance time instantly and deterministically, and the logic does not depend on real time.
5. The semaphore caps how many calls are in flight at once. The bucket caps how fast work may start.
6. In Stage 1; this lesson is about avoiding 429s.
7. Names, units and presence differ between vendors, and the shared header standard is a draft, not final, so a missing or odd value is normal.
8. No. Waiting does not fix a spend or quota cause. Stop and surface the error to a person.
9. The lesson claims pacing avoids refusals, not that it is faster. In this simulation the unthrottled client was quicker because the fake server gave exact waits, but it paid 147 refusals, a simulated-run figure, and the limiter adds a safety margin. The trade is a few seconds against refused calls. The zero comes from client and server sharing one bucket model; the window server row shows refusals returning when they differ.

</details>
