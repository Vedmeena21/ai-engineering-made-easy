# RAG basics: a small version in code

Stdlib only. No API key, no network call.

## What this shows

A tiny in-memory RAG pipeline over six invented community garden rules:

- `chunk_document` splits each document into sentence-sized chunks.
- `build_vector` and `cosine_similarity` build a hand-built bag-of-words
  vector per chunk and score a query against it by hand, using only
  Python's `math` module.
- `TinyStore.keyword_search` runs a plain exact-word lookup alongside the
  vector search, so both retrieval methods run on the same data and the
  file comments point out where one catches something the other misses.
- `scripted_generate` is a rule-based function that looks for key terms in
  the retrieved text and fills a template. It is not a real model.
- `BROKEN_DOC` and the `TestBrokenChunkBoundary` tests show the
  chunk-boundary failure on purpose: a fact ("the fee is $15") and the
  thing it refers to ("a missed watering shift") sit in two different
  sentences. The query only shares words with the first sentence, so
  retrieval never reaches the one with the dollar amount, and the answer
  comes back incomplete even though both facts exist in the source text.

## Run it

```
python3 -B -m unittest
python3 -B rag_basics.py
```

The first command runs 13 tests covering chunking, cosine similarity,
vector and keyword retrieval, the scripted generator, and the broken
chunk-boundary case. The second runs the demo and prints each retrieval
and answer, including the broken case, to the terminal.
