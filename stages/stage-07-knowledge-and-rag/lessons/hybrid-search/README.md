# Hybrid search

## The idea in a paragraph

A search system can look for documents in two very different ways. It can match literal words (keyword search), or it can match meaning (vector search). Each way fails on a different kind of query. Keyword search cannot find a document that says "refund process" when someone asks "how do I get my money back", because the two phrases share no important words. Vector search can fail on an exact product code or an error message, because an embedding model has no strong reason to place a rare or made-up token anywhere precise in its space, so an exact match can end up ranked below a document that is merely close in meaning. Hybrid search runs both methods on the same query and merges their two separate ranked lists into one. The word "hybrid" describes combining the two retrieval methods. It does not name one specific merging formula; there is more than one way to merge, and that choice is separate from the decision to go hybrid in the first place.

## How it works

### Two retrieval methods, two different failure modes

Keyword search represents the query and every document as the literal terms they contain, after some normalizing such as lower-casing or stemming; a document matches a query term because that term is actually present. The standard scoring function here is BM25, described below. Keyword search is the reliable way to retrieve things that must match verbatim: product codes, error messages, specific names, numbers.

Vector search represents the query and every document as a point in a high-dimensional space, produced by an embedding model, and ranks documents by how close their point is to the query's point, usually with cosine similarity or a related dot product. This exists because meaning is not always carried by shared words, and only a method that turns meaning into geometry can catch a paraphrase.

Put the two together and their blind spots barely overlap. Keyword search misses paraphrase and synonyms, having no notion of "close in meaning", only "contains this token." Vector search misses exact or rare tokens, because a general-purpose embedding model has little reason to place an uncommon proper noun or a product code precisely anywhere useful. Combining the two helps specifically because the two failure modes are close to disjoint; merging two methods that fail the same way would add cost without adding coverage.

### BM25, the standard keyword scorer

BM25 scores a document for a query by summing a per-term weight over every query term the document contains, and three ideas go into that weight.

A term that appears in very few documents across the whole collection is more informative than a term appearing everywhere, so the weight includes an inverse-document-frequency factor built from the total document count and how many documents contain the term.

A document repeating the query term ten times should not score ten times higher than one mentioning it once, so the contribution of raw term frequency has to level off, and a long document can rack up high term counts purely by being long rather than by being more relevant, so that same term-frequency contribution also has to be weighed against the document's length relative to the collection's average. BM25 does not treat these as two separate steps bolted together; both live inside one combined saturating term, with `k1` controlling how fast the curve flattens and `b` (between 0 and 1) controlling how strongly length enters it. Written for one query term, with `tf` the term's count in the document, `dl` the document's length, and `avdl` the collection's average document length:

```
weight(term) = ( tf / ( k1 * ((1 - b) + b * dl / avdl) + tf ) ) * IDF(term)
```

and a document's BM25 score for a query is this weight summed over every query term that appears in it. A more commonly seen presentation elsewhere multiplies the numerator by `(k1 + 1)`, which caps each term's contribution at `IDF * (k1 + 1)` instead of `IDF * 1` as term frequency grows without bound; the two forms are not identical, and this lesson uses the simpler one. Typical published ranges for the two constants are roughly `1.2 < k1 < 2` and `0.5 < b < 0.8`, though there is no principled way to pick exact values, since the best values vary by corpus and query type. Published systems vary the formula slightly, some adding a within-query term-frequency component or a constant offset for compatibility with an older weighting scheme, so BM25 is better understood as a family of closely related scoring functions sharing this same shape, not one single fixed formula.

### Fusion: three different patterns, not one

Once the keyword method and the vector method have each produced their own ranked list, and usually their own score, something has to turn two lists into one. The two raw scores are not on comparable scales to begin with: BM25 is unbounded and depends on how many documents exist in the collection, while cosine similarity is bounded, commonly between -1 and 1. There are three distinct patterns for turning two lists into one, and they are not interchangeable.

Rank fusion ignores the raw scores entirely and works only from where each document landed in each list. Reciprocal rank fusion (RRF) is the standard example, covered in full below.

Weighted score fusion normalizes each method's scores onto a shared scale first, then combines them with a weight, often written as `alpha * vector_score + (1 - alpha) * keyword_score`. A single tunable value like this lets one extreme be pure vector search and the other pure keyword search. Which fusion method a system treats as its default, plain rank-based or this kind of relative-score approach, varies between systems and can change as a system matures.

Fusion by reranking skips merging-by-formula altogether. Both retrievers run to produce a combined pool of candidates, and a separate, heavier model, commonly a cross-encoder, scores every candidate directly; the final ranking comes from that model's score, not from any arithmetic on the two original lists. This is a recognised hybrid pipeline pattern: a keyword retriever and a dense retriever run in parallel and are merged by a reranker rather than by a fusion formula.

Rank and score fusion are plain arithmetic once both lists exist; reranking needs one extra model call per candidate in the pool, a real cost once that pool is large. A fusion method such as RRF is a specific formula, not a synonym for hybrid search itself.

### Reciprocal rank fusion, step by step

RRF ignores the actual relevance scores entirely and uses only where a document ranked in each list. For a document at rank `r` in one ranked list, with ranks starting at 1 for the top result, that list contributes `1 / (k + r)` to the document's fused score. A document's final score is the sum of that contribution over every ranked list it appears in; a list it is missing from simply contributes nothing. Documents are then sorted by that summed score, highest first. Written out, with `d` for a document and the sum running over every ranked list `r` that contains it:

```
RRFscore(d) = sum over every ranked list r that contains d of  1 / (k + rank_r(d))
```

The standard constant used is `k = 60`. This constant has been adopted as a default across multiple production search systems, making it an effective, well-tested choice even though the exact value is not critical within a range: changing k by some amount does not dramatically change the rankings. It is an empirically convenient constant rather than a theoretically derived one, chosen because it balances simplicity with effectiveness.

### Two open disagreements worth naming directly

Not every implementation agrees on these two points, and this lesson presents both sides rather than picking one.

The first is the exact RRF formula itself. Different sources in the wild state RRF with different constants and offsets: the canonical form used in production systems is `score = 1 / (k + rank)` with `k = 60`, but simplified teaching versions sometimes use `score = 1 / (k + rank + 1)` with `k = 1`. Both forms exist in published material and educational resources. The lesson implements the `k = 60` version, the standard in production systems, but the teaching variant represents a real, documented difference you may encounter.

The second disagreement is about which fusion method should be the default. Different search systems and vendors default to different fusion approaches. Some use rank-based fusion (like RRF) because it makes no assumptions about the raw scores. Others use score-based fusion because they trust that the raw scores carry meaningful information about relative relevance. Neither approach is universally correct: the right choice depends on your specific system, your scores' reliability, and whether you have a way to evaluate the fusion method against your own queries and judgments.

### When hybrid search is, and is not, worth the extra cost

Hybrid search helps most when a realistic query population mixes both needs: some queries depend on an exact term that an embedding model has no reason to place precisely, and other queries depend on paraphrase that no literal overlap could ever catch. Running only one retrieval method means deciding in advance which kind of query you are willing to fail on.

It is less likely to help, or simply adds cost, when the query population is already homogeneous for one method. A catalog search where users almost always type exact product names needs little more than keyword search. A pure similarity-matching task with no literal-term signal at all gets little benefit from maintaining a keyword index alongside the vector one. Running two retrieval systems and a fusion step is also more expensive than running one: two indexes to build and keep in sync, two queries per request, and, specifically for reranking-based fusion, one extra model call per candidate. Going hybrid is a cost-and-benefit decision for a given set of queries, not a change that is strictly better in every situation.

## A small version in code

The code below is in `code/hybrid_search.py`. It uses only the Python standard library: no API key, no real BM25 implementation, and no real embedding model. A tiny made-up collection of five one-line documents stands in for a real index:

```python
DOCUMENTS = {
    "probe_log": "probe signal found near the nebula",
    "sky_report": "astronomers spotted a glowing cloud drifting through space",
    "zorblax_log": "zorblax code appeared in the signal transmission",
    "bakery_note": "the bakery sold fresh bread every morning",
    "park_note": "children played soccer in the park on saturday",
}
```

Each document also carries a hand-assigned 3-number "embedding", standing in for what a real model would learn from data:

```python
TOY_EMBEDDINGS = {
    "probe_log": (0.85, 0.75, 0.10),
    "sky_report": (0.80, 0.60, 0.15),
    "zorblax_log": (0.01, 0.08, 0.995),
    "bakery_note": (0.05, 0.05, 0.95),
    "park_note": (0.10, 0.05, 0.90),
}
```

Two documents in this set are built to make the lesson's point directly. `zorblax_log` shares the rare word "signal" with the query, so keyword search scores it well, but its embedding sits far from the query's embedding, so vector search ranks it last. `sky_report` shares no words at all with the query, so keyword search gives it a score of exactly 0, but its embedding sits close to the query's, so vector search ranks it near the top. Only one method finds each of these two documents; the other method misses it.

The keyword scorer is deliberately simplified, not real BM25:

```python
def keyword_score(query_terms, doc_text):
    """Toy keyword scorer: NOT real BM25.

    Counts how many query terms appear in the document, divided by the
    document's own token count. No IDF, no term-frequency saturation, no
    collection length normalization - those are what real BM25 adds on top
    of this plain overlap idea (see the lesson's "how it works" section).
    """
    doc_tokens = tokenize(doc_text)
    if not doc_tokens:
        return 0.0
    overlap = sum(1 for term in query_terms if term in doc_tokens)
    return overlap / len(doc_tokens)
```

The vector scorer is plain cosine similarity, implemented with nothing more than `math.sqrt`:

```python
def cosine_similarity(vec_a, vec_b):
    """Plain cosine similarity using only stdlib math, no NumPy."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
```

The fusion step is the real canonical RRF formula, not a simplified stand-in:

```python
def reciprocal_rank_fusion(*ranked_lists, k=RRF_K):
    """Real canonical RRF: score(d) = sum over lists of 1 / (k + rank).

    Each ranked_list is a list of (doc_id, rank) pairs, ranks starting at 1.
    A doc missing from a list simply contributes nothing from that list.
    """
    fused = {}
    for ranked_list in ranked_lists:
        for doc_id, rank in ranked_list:
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + rank)
    ordered_ids = sorted(fused.keys(), key=lambda doc_id: -fused[doc_id])
    return [(doc_id, fused[doc_id]) for doc_id in ordered_ids]
```

`RRF_K` is set to 60, matching the production defaults discussed above, not the teaching-course variant.

Running `python3 -B hybrid_search.py` against the query `"nebula signal probe"` prints this:

```text
Keyword-only ranking (rank, doc):
           1  probe_log     probe signal found near the nebula
           2  zorblax_log   zorblax code appeared in the signal transmission
           3  sky_report    astronomers spotted a glowing cloud drifting through space
           4  bakery_note   the bakery sold fresh bread every morning
           5  park_note     children played soccer in the park on saturday

Vector-only ranking (rank, doc):
           1  probe_log     probe signal found near the nebula
           2  sky_report    astronomers spotted a glowing cloud drifting through space
           3  park_note     children played soccer in the park on saturday
           4  bakery_note   the bakery sold fresh bread every morning
           5  zorblax_log   zorblax code appeared in the signal transmission

Fused RRF ranking (fused score, doc):
    0.032787  probe_log     probe signal found near the nebula
    0.032002  sky_report    astronomers spotted a glowing cloud drifting through space
    0.031514  zorblax_log   zorblax code appeared in the signal transmission
    0.031258  park_note     children played soccer in the park on saturday
     0.03125  bakery_note   the bakery sold fresh bread every morning

sky_report keyword score: 0.0
zorblax_log vector rank: 5
```

This is the result the toy collection is built to show. `sky_report` scores exactly 0 on keyword search, tied with documents that have nothing to do with the query, and `zorblax_log` ranks dead last on vector search, below documents that have nothing to do with the query either. Run alone, each method completely misses one of the two documents that actually matter for this query. Fused with RRF, both `sky_report` and `zorblax_log` land in the top three, right behind the one document that both methods already agreed on. Neither method alone surfaces both relevant documents; only the fusion step does.

## Where it goes wrong

Treating RRF and hybrid search as the same thing is a common mix-up. RRF is one specific fusion formula among several; hybrid search is the broader idea of combining two retrieval methods, and the combination can just as well be done with weighted scores or with a reranker.

Adding BM25 scores and cosine-similarity scores together directly, without normalizing first, treats two incomparable scales as if they were the same. BM25 is unbounded and depends on the size and makeup of the whole collection; cosine similarity is bounded. Weighted score fusion only makes sense once both scores are put on a shared scale.

Treating `k = 60` in RRF as a value with some deeper mathematical justification is a misreading of where it came from. It is an empirically chosen constant, not critical across a wide range of values, carried forward by convention and reused independently by other systems, not derived from first principles.

Assuming "BM25" means one exact, universal formula is also a mistake. Published implementations differ in small details: an extra within-query term-frequency component here, a different constant offset there. Comparing BM25 scores or tuned BM25 parameters across two different systems without first checking the exact formula each one uses can be misleading.

Assuming a document that is missing from one of the two ranked lists should be penalized or thrown out is wrong under standard RRF. A document simply contributes nothing from the list it is absent from; it is not disqualified for being found by only one of the two methods.

Finally, assuming hybrid search is free or automatically better is an overreach. Running two retrieval systems costs more to build and operate than running one, and for a query population that one method already handles well, that extra cost may not be repaid.

## Check yourself

1. What does keyword search match that vector search is likely to miss, and why?
2. What does vector search catch that keyword search cannot?
3. In BM25, what are the two tunable constants, and what does each one control?
4. Write the RRF formula and state the standard value of `k`, and why it is used as the default.
5. Name one fusion approach besides RRF and explain how it differs from RRF.
6. Why can't BM25 scores and cosine-similarity scores be added together directly in a weighted-sum fusion without extra steps first?
7. If a document appears in the keyword ranked list but not in the vector ranked list, what happens to it under standard RRF?
8. Give one realistic situation where adding a second retrieval method is not worth the extra cost.
9. This lesson describes two things where different implementations disagree. What are they, and what does each side of each disagreement favor?

<details>
<summary>Answers</summary>

1. Exact, rare, or out-of-vocabulary tokens, such as product codes, specific proper nouns, or error codes. An embedding model has little reason to place these precisely in its space, so a literal match can rank below a vaguely related paraphrase.
2. Paraphrases and different wording for the same intent that share no important literal terms with the query, because keyword search has no notion of semantic closeness, only token overlap.
3. `k1` controls how quickly additional occurrences of a term saturate, meaning how fast extra repeats stop adding much more score. `b` controls how much a document's length is normalized against the collection's average document length.
4. `RRFscore(d)` equals the sum, over each ranked list that contains `d`, of `1/(k + rank_r(d))`. The standard value is `k = 60`, chosen because it works well across multiple production systems and is not sensitive to small changes (the ranking results are similar across a wide range of k values). It is an empirically effective choice rather than a theoretically required one.
5. Weighted score fusion combines the actual normalized scores with a weight instead of only rank positions; or distribution-based score fusion, which normalizes using each method's own score distribution instead of fixed bounds; or fusion by reranking, which scores every candidate with a separate model instead of applying a formula to the two lists at all.
6. They are on different, incomparable scales. BM25 is unbounded and depends on collection statistics, while cosine similarity is bounded, commonly between -1 and 1. Both need to be normalized onto a shared scale before they can be combined with a weight.
7. It still receives a fused score, just the contribution from the one list it appears in. It is not excluded or penalized for being absent from the other list, which simply contributes nothing.
8. When the query population is already homogeneous for one method, such as a catalog search where users almost always type exact product names (keyword search alone is probably enough), or a pure similarity-matching task with no literal-term signal worth indexing at all (vector search alone is probably enough). The cost of running and keeping two indexes in sync, plus a fusion step, may not be repaid.
9. The RRF formula: production systems standardize on `k = 60` with `1/(k + rank)`, while some teaching materials use `k = 1` with `1/(k + rank + 1)` as a simplified version. Both exist in published material; both work, but they are not identical. The fusion default: some systems prefer rank-based fusion (like RRF) because it makes no assumptions about raw score reliability, while others use score-based fusion (weighted or distribution-based) because they trust their scores carry meaningful magnitude information. Neither approach is universal; the choice depends on your system's architecture and whether you can evaluate it against real queries.

</details>

