# Toy embeddings

A hand-built version of the cosine-similarity mechanism behind real embedding
models, using nothing but the Python standard library. No API key, no
machine learning library, no network access.

## Files

- `toy_embeddings.py` — tokenizer, bag-of-words vectors, a hashing-trick
  vector, and a `cosine_similarity()` function written out in full.
- `test_toy_embeddings.py` — unittest tests, including empty vectors,
  zero-vector division, and identical sentences.

## Run it

```
python3 -B -m unittest
python3 -B toy_embeddings.py
```

## What it shows

Four invented sentences are turned into bag-of-words vectors (one count per
distinct word across all four sentences) and compared pairwise with cosine
similarity.

Two of the sentences ("kettle boiling on stove" and "water heating in pan")
describe the same kind of real-world event but share zero exact words.
Bag-of-words scores that pair 0.000 — the same score it gives two sentences
about a completely unrelated topic. Meanwhile two other sentences that just
happen to repeat the literal word "car" score above zero, whether or not
they are otherwise related.

This is the bag-of-words failure mode: counting shared words is not the same
as understanding shared meaning. A trained dense embedding model is built to
place the kettle/stove pair close together anyway, because it learns
meaning rather than counting tokens.

The script also builds the same sentences into fixed-size vectors with a
hashing trick (hash each word into one of 16 slots) instead of a vocabulary
dictionary, to show how a real system can skip knowing the vocabulary ahead
of time, at the cost of occasional hash collisions.
