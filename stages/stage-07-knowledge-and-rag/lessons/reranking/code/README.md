# Reranking toy example

A small, invented illustration of the first-stage-retriever-plus-reranker
shape used in search and RAG pipelines. Standard library only, no API key,
no real ML library - this is a toy, not a working bi-encoder or
cross-encoder.

## Files

- `rerank.py` - the two scoring stages, a tiny invented document list, and a
  demo in `main()`.
- `test_rerank.py` - unittest coverage for both stages and for the
  reranker's effect on order.

## What it shows

- **Stage 1** (`first_stage_score`, `first_stage_retrieve`) stands in for a
  bi-encoder: it scores each document on its own, by counting how many
  query words it contains, and never looks at the query and the document's
  word positions together.
- **Stage 2** (`second_stage_score`, `rerank`) stands in for a cross-encoder:
  it only runs on the short candidate list stage 1 produced, and scores each
  query/document pair jointly, by how close together and in what order the
  query words sit inside that one document.
- Running the demo over a tiny invented document list shows the reranked
  order differ from the first-stage order: a document that only ties for
  second place on raw word overlap, because its matching words are
  scattered through otherwise unrelated text, drops to last once the
  reranker can see that those words are nowhere near each other.
- A timing section (using `time.perf_counter`, labelled illustrative, not a
  real benchmark) runs stage 1 over a larger invented corpus and compares
  it against running stage 2 on just the short candidate list versus
  running stage 2 over the whole corpus, to show why the slower pair-aware
  pass is only ever run on a short list.

## Run it

```
python3 -B rerank.py
python3 -B -m unittest -v
```

## Sample output

```
Stage 1 (bag-of-words) order:
  doc 1  score=4.00  to reduce database query latency add a composite index on th
  doc 2  score=4.00  database systems are complex and query planning can be trick
  doc 7  score=4.00  database replicas spread read query load across multiple ser
  doc 3  score=2.00  caching frequently read rows in memory can reduce database l

Stage 2 (phrase-proximity) order, same 4 candidates:
  doc 1  score=3.50  to reduce database query latency add a composite index on th
  doc 3  score=1.50  caching frequently read rows in memory can reduce database l
  doc 7  score=1.00  database replicas spread read query load across multiple ser
  doc 2  score=0.50  database systems are complex and query planning can be trick

Timing (illustrative only, NOT a real benchmark - trivial toy work on
invented text, not a real bi-encoder or cross-encoder):
  stage 1 over 2000 docs:        0.00445s
  stage 2 over the 20 candidates: 0.00008s
  stage 2 over all 2000 docs (hypothetical): 0.00447s
```

Doc 1's words sit right next to each other and in the query's own order, so
stage 2 scores it highest. Doc 2 ties doc 1 and doc 7 on stage 1's raw word
count, but its matching words are scattered through unrelated sentences, so
stage 2 drops it to last - the reordering the second pass buys. The timing
numbers show stage 2 costs about the same per document whether it runs on
20 or 2000 of them, so its total time scales with how many documents it
sees, which is why it is only ever run on the short candidate list.
