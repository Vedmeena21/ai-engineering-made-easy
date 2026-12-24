# Context demo

A small, deterministic stand-in for context rot and a select/compress fix.
Standard library only: no network call, no API key, no tokenizer library.

## Files

- `context_demo.py` — the fake model, the filler generator, and the
  select/compress fix. Also runnable as a script.
- `test_context_demo.py` — unit tests for each piece.

## What it shows

A fake "model" answers a question by splitting its context into sentences
and returning the one with the most words in common with the question. It
has no real understanding, which is the point: it shows the mechanical
effect of what is placed in front of it.

1. **Context rot / distraction.** Starting from just the true fact, the
   model answers correctly. Adding growing amounts of unrelated filler
   sentences (some of which happen to share a word or two with the
   question) eventually makes a filler sentence outscore the true fact,
   even though the true fact never left the context.
2. **Context clash.** Appending a second, conflicting sentence about the
   same fact shows that word overlap alone has no reliable way to prefer
   the current statement over the stale one.
3. **The fix.** Filtering the context down to only sentences that mention
   the topic word (select), then keeping only the last statement made
   about that topic (compress), removes the filler and the stale fact
   before scoring ever happens. The answer is then stable no matter how
   much filler is added.

## Run it

```
python3 -B context_demo.py
python3 -B -m unittest
```

## Actual output (this run)

```
=== context rot: growing filler ===
question: what time does the cafe open
true fact: The cafe's hours are 8am to 6pm on weekdays.
filler=   0  correct=True  answer=The cafe's hours are 8am to 6pm on weekdays.
filler=  10  correct=True  answer=The cafe's hours are 8am to 6pm on weekdays.
filler=  50  correct=False  answer=Music time traffic open window river.
filler= 200  correct=False  answer=Music time traffic open window river.

=== context clash: a conflicting fact appended later ===
stand-in answer (highest word overlap): The cafe's hours are 8am to 6pm on weekdays.
note: both sentences share words with the question, so overlap
alone cannot tell which of the two is the current one.

=== fix: select by topic, then compress to the latest value ===
filler=   0  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
filler=  10  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
filler=  50  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
filler= 200  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
```

```
Ran 17 tests in 0.003s

OK
```

Note: the conflicting-fact section compares word-overlap scores and finds
a tie between the two sentences (both share exactly one word with the
question), which is itself the clash problem: overlap gives no safe way
to pick between them.
