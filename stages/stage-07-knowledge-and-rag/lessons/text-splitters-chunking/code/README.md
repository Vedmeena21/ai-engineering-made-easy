# Text splitters (chunking) — worked example

Stdlib only (`re`, `string`). No API key, no embeddings, no install.

## What this shows

A tiny invented knowledge base of six short documents about a made-up town
(a library, a cafe, a bus route, a park, a market, and a mixed notice with
no heading). Three splitter functions cut it three different ways:

- `split_fixed_size` — cuts every N characters, ignoring words and sentences.
- `split_sentences` — splits on sentence-ending punctuation, then groups
  whole sentences up to a size limit, never cutting one in half.
- `split_by_heading` — cuts wherever a line starts with `##`.

A toy `best_chunk` function scores each chunk by how many of a question's
words (lowercased, punctuation stripped) it contains, with no embedding
model involved, and returns the chunk with the highest overlap.

## Run it

```
python3 -B chunking.py
```

Prints, for three invented questions, which chunk each of the three
methods would return. The fixed-size method can return a chunk that starts
or ends mid-sentence; the heading method returns a whole, clean section
when the question matches a heading's topic.

## Test it

```
python3 -B -m unittest -v
```

20 tests covering an empty document, a document with no headings, and
keyword-overlap edge cases (empty chunk list, tie, zero overlap).
