# Rate limiting demo

Stdlib only. No network, no API key. Time is fake, so runs are instant and repeatable.

    python3 rate_limiting_demo.py      # prints the comparison
    python3 -m unittest -v             # runs the tests

Parts in `rate_limiting_demo.py`: `FakeClock`, `TokenBucket`, `TwoBucketLimiter`
(requests and tokens per minute, reserve then settle), `FakeServer` (bucket model,
returns 429 with Retry-After), `FixedWindowServer` (fixed one-minute windows),
`parse_limit_headers`, `pause_from_headers` (pause proportional to the room needed),
and `run_simulation` (FIFO queue with a max-in-flight cap, driven by events).
The demo prints five rows: unthrottled, headers only, throttled, a client that
underestimates tokens (exercises the debit path), and the throttled client against
the window server. Limits, header names and numbers are invented.
