# API requests: retry with backoff and jitter (worked example)

Stdlib only (`time`, `random`). No network call, no API key — a fake
transport function stands in for the server and returns a scripted
sequence of status codes instead of making a socket call. The code shown
is the retry *decision logic*, separated from the mechanics of actually
sending bytes over a network (a real script would make an HTTP client's
own request call, with an explicit timeout, for that part).

## Files

- `api_requests_demo.py` — `call_with_retry` (the retry/backoff/jitter
  loop) and `make_scripted_transport` (a fake transport that replays a
  fixed list of statuses, or raises a dropped connection via the `DROP`
  sentinel).
- `test_api_requests_demo.py` — unittest coverage of all five scenarios.

## Scenarios

1. **500, 500, 200** — the fake transport fails twice, then recovers. The
   loop backs off with a growing, jittered wait between attempts and
   returns the successful response on the third call.
2. **Always 429, with a `Retry-After` value** — the loop waits exactly
   the value the fake response carries, not whatever its own backoff
   formula would have produced.
3. **Always 404** — a 4xx client error. The loop stops after the first
   call and does not retry, since resending the identical request would
   get the identical rejection.
4. **408, 408, 200** — a request timeout is not treated like the other
   4xx codes above. A 408 means the server wants a fresh attempt at the
   same request, not that the request itself was wrong, so the loop
   backs off and retries it the same way it retries a 429, and recovers
   on the third call.
5. **Dropped connection, dropped connection, 200** — the fake transport
   raises `ConnectionError` instead of returning a response at all (no
   status to read). `call_with_retry` catches it, treats it as transient
   exactly like a 5xx (same backoff and jitter), and recovers on the
   third call.

## Run it

```
python3 -B -m unittest -v
python3 -B api_requests_demo.py
```
