# Query refinement demo

Standard library only. No API key, no network call, no real embedding model.

## What it shows

A plant-care keyword index with five entries: four about different causes
of plant trouble (overwatering, nitrogen deficiency, low light, pest
damage) and one distractor about a cactus watering schedule, unrelated to
the question being asked.

A vague query ("my plant's leaves are turning yellow, what's wrong") is
scored against the index with a plain keyword-overlap counter. The index
entries use technical vocabulary (chlorosis, waterlogged, nutrient
deficiency) rather than the everyday words the query uses, so the raw
query scores zero against every entry — nothing comes back.

A scripted function (`fake_rewrite_model`) stands in for an LLM call: it
takes the vague query and returns 2-3 rewritten queries written in the
index's own vocabulary. Each rewritten query is scored against the index
separately, and the resulting ranked lists are merged with reciprocal
rank fusion (summing 1/(rank+k) per document across lists). The fused
result surfaces all three relevant entries (out of 3) and keeps the
distractor out of the top ranks, where the single raw query found nothing
at all.

## Files

- `query_refine.py` — the index, the scorer, the fake rewrite model, and
  reciprocal rank fusion. Run directly for a demo: `python3 query_refine.py`
- `test_query_refine.py` — unit tests, including empty query, no-match
  query, and malformed index entries.

## Run it

```
python3 -B query_refine.py
python3 -B -m unittest -v
```

## Where this stops being a toy

The keyword-overlap scorer stands in for a real retriever (keyword index
or embedding similarity). The rewrite model stands in for an LLM call.
Swap either one out and the rest of the pipeline — rewrite, retrieve each
variant separately, fuse the rankings — stays the same.
