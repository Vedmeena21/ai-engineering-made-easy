# Prompt caching demo

A small, runnable version of the ideas in the prompt caching lesson. It
**simulates a provider service**: no model runs, no network call is made and
no API key is needed. Only the accounting is modelled (tokens read from the
cache, written to it, or processed as ordinary input). All cost units, block
sizes and lifetimes are invented and are not any provider's figures.

## Files

- `prompt_cache_demo.py` - the simulated cache, the example scenarios and the divergence diagnostic
- `test_prompt_cache_demo.py` - unittest coverage

## Run it

Python 3, nothing to install.

```
python3 -B prompt_cache_demo.py
python3 -B -m unittest
```

## What is in the code

- `block_keys` - one chained hash per full block, with the tenant in the first
- `Cache.send` - minimum prefix, longest match, refresh on read, delayed
  readiness of new entries, read / written / plain accounting, and an optional
  look-back limit (`Cache(..., lookback=N)`; default unlimited)
- `first_divergence` and `diagnose` - where two serialised requests first differ
- `break_even` - uses needed before a write premium pays for itself

## What the demo run shows

- A second call with the same opening reads most of its input from the cache.
- A prefix under the minimum is never cached, and a part-block is never reused.
- A read renews an entry; after a long enough gap it is written again. For
  calls spaced past the short lifetime, short caching costs more than none and
  the long lifetime costs less.
- With saving only at a marker, a marker placed after a changing line writes
  on every call and never reads. Saving every full block still reads the
  stable blocks.
- A time stamp at the front, swapped tools or reordered JSON keys lose the
  whole prefix. A late edit keeps more than an early one.
- Another tenant reads nothing from the first tenant's entry.
- Five calls sent at once on an empty cache all pay the write; one call
  followed by four after the warm-up does not.
- With a look-back limit of 3 boundaries, a turn that adds 5 blocks reads
  nothing although nothing earlier changed; adding 2 blocks still hits.

## Simplifications

Tokens are whitespace-separated words. Matching finds the longest saved
opening; by default it has no limit on how far back it looks. Each call has one
lifetime and at most one breakpoint.
Routing, eviction under memory pressure, hidden service tokens and effects on
reply quality are not modelled.
