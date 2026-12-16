"""
Small demo of multi-query refinement with reciprocal-rank fusion.

Domain: a plant-care knowledge base. No API key, no network call, no real
embedding model. A keyword-overlap counter stands in for a retriever, and a
plain scripted function stands in for an LLM query-rewriter.

Run as a script to see the demo output:
    python3 query_refine.py
"""

from collections import defaultdict

# A tiny invented keyword index: five short entries plus one distractor.
# Each value is a set of lowercase words that make up that entry's content.
PLANT_INDEX = {
    "overwatering": {
        "overwatering", "chlorosis", "root", "rot", "waterlogged", "soil",
        "drainage",
    },
    "nitrogen_deficiency": {
        "nitrogen", "nutrient", "deficiency", "pale", "fertilizer",
        "growth", "slow",
    },
    "low_light": {
        "insufficient", "light", "leggy", "stems", "pale",
        "stretching", "window", "shade",
    },
    "pest_damage": {
        "spider", "mites", "aphids", "pest", "damage", "speckled",
        "webbing", "insect",
    },
    "cactus_watering_schedule": {
        # Distractor: real plant-care content, but off-topic for a
        # yellowing-leaves question. Deliberately does not share any of
        # the diagnosis vocabulary the other four entries use.
        "cactus", "watering", "schedule", "succulent", "drought", "soil",
        "weeks",
    },
}

# Note: everyday words like "plant", "leaves" and "yellow" are deliberately
# kept out of the index vocabulary above. A real keyword index would hold
# whatever words its documents happen to use, and plain diagnosis text
# tends to use technical terms ("chlorosis", "waterlogged") rather than the
# everyday words a person types into a search box. That gap is exactly
# what query refinement works around.


def tokenize(text):
    """Lowercase and split on whitespace. No punctuation handling needed
    for this tiny demo's inputs."""
    if not text:
        return set()
    return set(text.lower().split())


def score_query(query, index):
    """Score every doc in index by keyword overlap with query.

    Returns a dict of doc_id -> overlap count, including zero scores, so
    callers can see exactly how many words matched. Malformed entries
    (value is not a set/list of strings) are skipped rather than crashing.
    """
    query_words = tokenize(query)
    scores = {}
    for doc_id, content in index.items():
        if not isinstance(content, (set, list, tuple)):
            continue
        try:
            doc_words = set(content)
        except TypeError:
            continue
        scores[doc_id] = len(query_words & doc_words)
    return scores


def ranked_list(scores):
    """Turn a doc_id -> score dict into a list of doc_ids ordered by score
    descending, highest overlap first. Ties keep dict insertion order."""
    return [doc_id for doc_id, _ in sorted(
        scores.items(), key=lambda pair: pair[1], reverse=True
    )]


def fake_rewrite_model(query):
    """Stands in for an LLM query-rewriter. Not a real model: a small
    lookup table of hand-written rewrites keyed by a few trigger words
    found in the input query. Returns 2-3 rewritten queries that reuse
    the index's own vocabulary.

    This is the one scripted piece of the whole demo: in a real system an
    LLM call would read the vague query and propose reformulations. Here
    that call is replaced with fixed output so the rest of the pipeline
    (retrieve each, fuse) can be shown without any API dependency.
    """
    words = tokenize(query)
    if not words:
        return []

    if {"yellow", "yellow,", "yellowing"} & words and "leaves" in words:
        return [
            "overwatering root rot waterlogged soil drainage",
            "nitrogen nutrient deficiency pale fertilizer growth",
            "insufficient light leggy pale stems stretching",
        ]

    if {"spots", "speckled", "webbing"} & words:
        return [
            "spider mites aphids pest damage leaves",
            "insect webbing speckled leaves damage",
        ]

    # No matching trigger: nothing to rewrite into, so return no variants.
    return []


def reciprocal_rank_fusion(ranked_lists, k=1):
    """Merge several ranked lists of doc_ids into one fused ranking.

    Each doc's fused score is the sum of 1/(rank + k) across every list it
    appears in, rank counted from 0. A doc missing from a list simply does
    not get a term added for that list. Returns doc_ids sorted by fused
    score descending.
    """
    fused = defaultdict(float)
    for one_list in ranked_lists:
        for rank, doc_id in enumerate(one_list):
            fused[doc_id] += 1.0 / (rank + k)
    return [doc_id for doc_id, _ in sorted(
        fused.items(), key=lambda pair: pair[1], reverse=True
    )]


def multi_query_search(query, index, rewrite_model=fake_rewrite_model):
    """Full pipeline: rewrite the query into variants, score each variant
    against the index, fuse the rankings. Returns the fused ranking (a
    list of doc_ids). If the rewrite model returns no variants, falls
    back to the original query alone."""
    variants = rewrite_model(query)
    if not variants:
        variants = [query]
    ranked_lists = [ranked_list(score_query(v, index)) for v in variants]
    return reciprocal_rank_fusion(ranked_lists)


def demo():
    query = "my plant's leaves are turning yellow, what's wrong"

    print("Query:", query)
    print()

    single_scores = score_query(query, PLANT_INDEX)
    print("Single-query keyword-overlap scores:")
    for doc_id, score in sorted(single_scores.items(), key=lambda p: -p[1]):
        print(f"  {doc_id}: {score}")
    single_hits = [d for d, s in single_scores.items() if s > 0]
    print(f"Single-query relevant hits (score > 0): {single_hits}")
    print()

    variants = fake_rewrite_model(query)
    print("Rewritten queries from the scripted fake model:")
    for v in variants:
        print(" -", v)
    print()

    fused = multi_query_search(query, PLANT_INDEX)
    print("Fused multi-query ranking (best first):")
    for doc_id in fused:
        print(" -", doc_id)
    print()

    relevant = {"overwatering", "nitrogen_deficiency", "low_light"}
    top_hits = [d for d in fused if d in relevant]
    print(f"Relevant docs surfaced by fusion: {top_hits}")
    print(f"Distractor rank (1 = top): {fused.index('cactus_watering_schedule') + 1} of {len(fused)}")


if __name__ == "__main__":
    demo()
