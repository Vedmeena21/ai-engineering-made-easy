# Async demo: warehouse stock checks

Stdlib only (`asyncio`, `time`). No API key, no network. Every delay is a
few hundredths of a second, so the whole thing runs in well under a
second.

`check_stock(item, delay)` stands in for any slow round trip (a network
call, an LLM API call) by awaiting `asyncio.sleep(delay)` instead of doing
real I/O.

Three runs over the same three fake checks:

- `run_sequential` awaits each check one after another. Total time is
  roughly the sum of every delay.
- `run_concurrent` starts all three checks together with
  `asyncio.gather`. Total time is roughly the single longest delay,
  because the waiting overlaps.
- `run_broken` is the same as `run_concurrent`, except one check calls
  the blocking `time.sleep()` instead of `asyncio.sleep()`. That one
  change freezes the whole single-threaded event loop for the length of
  the blocking call, so the other two checks are delayed too, even
  though they were never touched.

Two more problems show up once several checks run together, or even on
their own:

- `run_gather_default` / `run_gather_safe` run a batch where one check
  raises an exception (`check_stock_or_fail`). By default,
  `asyncio.gather` lets the first exception propagate out and cancels
  every other check still running in that batch. Passing
  `return_exceptions=True` instead collects the exception as an entry
  in the results list, in that check's own position, and lets the
  other checks finish normally.
- `run_with_timeout` bounds a single call with `asyncio.wait_for`. This
  has nothing to do with how many checks run at once: even one call on
  its own can hang (`check_stock_hangs` stands in for a stuck network
  request). `wait_for` cuts it off after a fixed number of seconds by
  raising `asyncio.TimeoutError`, instead of waiting forever. A call
  that finishes before the timeout just returns its result as usual.

## Run it

```
python3 async_demo.py
```

## Test it

```
python3 -m unittest -v
```
