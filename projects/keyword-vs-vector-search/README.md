# Keyword search vs vector search, side by side

An original, standalone project. It is not derived from any lesson, repo
or other project. Everything here, including the fictional company and
its documents, was written fresh for this demo.

## What this is

A small search engine demo over 18 invented documents (product manuals,
FAQ entries and policy notes for a made-up appliance company), indexed
two different ways:

- **Keyword search**: a real BM25 implementation (`bm25.py`), the
  standard keyword-ranking formula used by search engines, with the
  usual `k1` (term-frequency saturation) and `b` (length normalization)
  tuning constants exposed.
- **Vector search**: a toy hashing-trick bag-of-words index with cosine
  similarity (`vector_index.py`). This is explicitly a stand-in for a
  real embedding model, not one: it has no training and no understanding
  of word meaning, it only counts which words a document and a query
  share.

`search_demo.py` builds both indexes over the same documents and runs a
query through each, printing the two ranked lists side by side along
with a short note on which one did better and why.

The point of the demo is the comparison itself. BM25 gives every word a
weight based on how rare it is across the collection (idf); the toy
vector index does not, so it treats a rare product code and a common
word like "charge" the same way. Running the 8 built-in queries shows
exactly where that difference helps and where it does not.

## Files

- `documents.py` - the 18 fictional documents.
- `bm25.py` - tokenizer plus the BM25 index.
- `vector_index.py` - the hashing-trick bag-of-words index.
- `search_demo.py` - builds both indexes, runs queries, prints the
  side-by-side comparison and the built-in analysis.
- `test_search_demo.py` - unit tests.

## Running it

Stdlib only. No API key, no network call, no third-party package.

```
python3 search_demo.py
```

runs the 8 built-in example queries and prints the full comparison and
analysis for each.

```
python3 search_demo.py --query "late payment fee"
```

runs one query of your own. Add `--k 6` to see more results per ranker,
or `--k1` / `--b` to try different BM25 tuning.

Run the tests with:

```
python3 -m unittest test_search_demo -v
```

## Sample output

One query from the built-in set (`SB-200 jam`), taken from an actual run:

```
query: 'SB-200 jam'
  keyword / BM25                             vector (toy)
  1. [3] SB-200 Blender: clearing a blade  6.93 1. [3] SB-200 Blender: clearing a blade  0.27
  2. [1] SB-200 Blender quick start guide  3.51 2. [4] CM-310 Coffee maker user manual   0.18
  3. [2] SB-200 Blender troubleshooting:   3.26 3. [1] SB-200 Blender quick start guide  0.16
  4. [4] CM-310 Coffee maker user manual   0.00 4. [2] SB-200 Blender troubleshooting:   0.15
  -> Both rankers agree: document 3 (SB-200 Blender: clearing a blade jam).
  why: Both rankers find the right document, but keyword wins on
  confidence. 'SB-200' and 'jam' are both uncommon across this
  collection (3 documents for 'SB-200', only 1 for 'jam'), so BM25's
  idf weight on both terms makes the right document score almost
  twice the runner up. The vector index has no idf, so it weighs
  every shared word the same regardless of how rare it is, and its
  lead over the runner up is much thinner.
```

And one where the toy vector index wins (`fill the tank before you brew
a pot`), also from an actual run:

```
query: 'fill the tank before you brew a pot'
  keyword / BM25                             vector (toy)
  1. [5] CM-310 Coffee maker descaling in  5.82 1. [4] CM-310 Coffee maker user manual   0.44
  2. [4] CM-310 Coffee maker user manual   5.67 2. [3] SB-200 Blender: clearing a blade  0.41
  3. [1] SB-200 Blender quick start guide  3.42 3. [1] SB-200 Blender quick start guide  0.38
  4. [3] SB-200 Blender: clearing a blade  1.72 4. [5] CM-310 Coffee maker descaling in  0.31
  -> They disagree: keyword picked document 5 (CM-310 Coffee maker
  descaling instructions), vector picked document 4 (CM-310 Coffee
  maker user manual). Vector matches the expected answer.
  why: Vector wins, narrowly. The right document and the descaling
  document for the same coffee maker share almost every word in this
  query, so it is a genuinely close call. BM25's additive score happens
  to tip very slightly toward the descaling document, while the vector
  index's length-normalized cosine score favors the user manual
  instead, which is the better answer here.
```

## What the 8 built-in queries actually show

Running all 8 queries gives a mixed, honest picture rather than a clean
"vector always wins on paraphrase" story. It is worth separating two
different things the output shows: cases where the two rankers land on
a different top document, and cases where they agree on the document
but differ in how confident each one is.

**Both rankers pick the same document, keyword more confidently**
(`SB-200 jam`, `late payment fee`, `can I cancel my order after it
ships`): rare or uncommon query words get an idf boost from BM25 that
the vector index has no equivalent for, so the keyword ranker's lead
over the runner-up document is much wider. The vector index is not
wrong here. It is just less decisive, and a small change in wording is
more likely to flip its answer than BM25's.

**The two rankers actually disagree on the top document:**

- A single rare word with almost nothing else in the query
  (`descale`) and a near-quote from one document (`runs for forty
  minutes on a full charge`) both go to BM25, because idf rewards rare
  query words directly. BM25 is still a bag-of-words scorer with no
  notion of word order, so neither case is really about recognizing a
  phrase; it is about the rare words the phrase happens to contain.
  Both losses for the vector index trace back to the same cause: a
  256-bucket hash packs multiple unrelated words into one bucket, so
  an unrelated document that happens to land in the same buckets as
  the query can outscore the actual match, and the vector has no way
  to tell a real word match from an accidental one sharing a bucket.
- One genuinely close call between two sibling documents (`fill the
  tank before you brew a pot`) goes to the vector index, because its
  cosine score is normalized by document length while BM25's score is
  additive and tips the other way by a hair. This is the one case
  where the toy vector index gets the better answer.
- A paraphrase of a specific sentence (`drops with age after a couple
  of years`) goes to BM25, because the paraphrase keeps two uncommon
  words intact; the toy vector index, lacking idf, gets outvoted by an
  unrelated document that shares more ordinary words.
- A fully generic phrase that two unrelated documents happen to share
  word for word (`every three months`) is effectively a tie for both
  rankers, with neither confident, and both land on the same document
  by a razor-thin margin.

Counting only the four cases where the rankers actually disagree:
keyword wins three, the vector index wins one, and even then it is a
narrow margin rather than a clean sweep either way.

The honest takeaway: a real BM25 implementation is a strong baseline,
and a bag-of-words vector with no idf and no training is a weak stand-in
for a real embedding model. That gap, not a tidy "keyword vs vector"
split, is itself the useful thing to see from running this demo.
