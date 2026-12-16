# Hybrid search toy example

A small, standalone demonstration of hybrid search: a keyword scorer and a
vector scorer run over the same toy query, and their two ranked lists are
fused with reciprocal rank fusion (RRF). Standard library only, no API key.

## Files

- `hybrid_search.py` - the toy document collection, the keyword scorer, the
  vector scorer, RRF fusion, and a runnable demo.
- `test_hybrid_search.py` - unittest tests for each piece and for the
  worked example's outcome.

## What the toy scorers are, and are not

- `keyword_score()` is a plain term-overlap ratio (shared query terms
  divided by document length). It is not real BM25: no term frequency
  saturation, no inverse document frequency, no normalization against a
  collection's average document length.
- Each toy document carries a hand-assigned 3-number "embedding" (made-up
  topic weights), not output from a trained model. `cosine_similarity()` is
  the real formula, using only `math.sqrt` from the standard library.
- Fusion uses the real canonical RRF formula from the paper that introduced
  it: `score(d) = sum over ranked lists of 1 / (k + rank)`, with `k = 60`
  and ranks starting at 1.

## The point the toy collection is built to show

The query is `"nebula signal probe"`. One toy document, `sky_report`,
shares no words with the query at all, so its keyword score is exactly 0,
but its hand-assigned embedding sits close to the query's embedding. Another
toy document, `zorblax_log`, shares the rare word "signal" with the query,
so it scores well on keywords, but its embedding sits far from the query's.

Run alone:
- the keyword-only ranking scores `sky_report` at 0, tied with the fully
  irrelevant documents - it is not distinguished from noise.
- the vector-only ranking puts `zorblax_log` dead last, below the fully
  irrelevant documents.

Run fused with RRF, both documents land in the top three, ahead of the two
fully irrelevant documents. Neither scorer alone surfaces both; the fusion
does.

## Running it

```
python3 -B hybrid_search.py       # prints all three rankings
python3 -B -m unittest            # runs the tests
```

Sample output from the demo (fused ranking, rounded scores):

```
0.032787  probe_log     probe signal found near the nebula
0.032002  sky_report    astronomers spotted a glowing cloud drifting through space
0.031514  zorblax_log   zorblax code appeared in the signal transmission
0.031258  park_note     children played soccer in the park on saturday
0.031250  bakery_note   the bakery sold fresh bread every morning
```
