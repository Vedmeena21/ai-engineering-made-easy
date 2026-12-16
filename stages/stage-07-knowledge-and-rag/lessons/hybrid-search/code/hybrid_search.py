"""Toy hybrid search: keyword overlap + toy-embedding cosine, fused with RRF.

Stdlib only. No API key, no real BM25, no real embedding model.
keyword_score() is a plain term-overlap ratio, NOT real BM25 - no term
frequency saturation, no inverse document frequency, no length
normalization. Each document also carries a hand-assigned 3-number toy
"embedding" (space-topic, signal/tech-topic, mundane-topic weights picked by
hand, standing in for what a real model would learn from data). The two toy
result lists are merged with the real canonical reciprocal rank fusion (RRF)
formula: score(d) = sum over lists of 1 / (k + rank), k = 60, ranks from 1.
"""

import math

# A tiny, invented document collection. One doc (zorblax_log) shares an
# exact rare word with the query but its toy embedding is far away, so only
# keyword search finds it easily. One doc (sky_report) shares no words with
# the query but its toy embedding is close, so only vector search finds it.
DOCUMENTS = {
    "probe_log": "probe signal found near the nebula",
    "sky_report": "astronomers spotted a glowing cloud drifting through space",
    "zorblax_log": "zorblax code appeared in the signal transmission",
    "bakery_note": "the bakery sold fresh bread every morning",
    "park_note": "children played soccer in the park on saturday",
}

# Hand-assigned toy embeddings: (space_topic, signal_tech_topic, mundane_topic).
# These numbers are made up for this lesson, not learned by any model.
TOY_EMBEDDINGS = {
    "probe_log": (0.85, 0.75, 0.10),
    "sky_report": (0.80, 0.60, 0.15),
    "zorblax_log": (0.01, 0.08, 0.995),
    "bakery_note": (0.05, 0.05, 0.95),
    "park_note": (0.10, 0.05, 0.90),
}

QUERY_TEXT = "nebula signal probe"
QUERY_EMBEDDING = (0.9, 0.8, 0.1)

RRF_K = 60


def tokenize(text):
    """Lowercase, whitespace-split tokens. No stemming, no stopword removal."""
    return text.lower().split()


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


def cosine_similarity(vec_a, vec_b):
    """Plain cosine similarity using only stdlib math, no NumPy."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def rank_documents(scores):
    """Sort a {doc_id: score} dict highest score first.

    Ties keep the order the doc_ids were given in, by using Python's sort
    stability and enumerating doc_ids before sorting. Returns a list of
    (doc_id, rank) with rank starting at 1.
    """
    ordered_ids = list(scores.keys())
    sorted_ids = sorted(ordered_ids, key=lambda doc_id: -scores[doc_id])
    return [(doc_id, rank) for rank, doc_id in enumerate(sorted_ids, start=1)]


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


def search(query_text, query_embedding):
    """Run the keyword scorer and the toy vector scorer, then fuse with RRF."""
    query_terms = tokenize(query_text)

    keyword_scores = {
        doc_id: keyword_score(query_terms, text)
        for doc_id, text in DOCUMENTS.items()
    }
    vector_scores = {
        doc_id: cosine_similarity(query_embedding, TOY_EMBEDDINGS[doc_id])
        for doc_id in DOCUMENTS
    }

    keyword_ranked = rank_documents(keyword_scores)
    vector_ranked = rank_documents(vector_scores)
    fused_ranked = reciprocal_rank_fusion(keyword_ranked, vector_ranked)

    return {
        "keyword_scores": keyword_scores,
        "vector_scores": vector_scores,
        "keyword_ranked": keyword_ranked,
        "vector_ranked": vector_ranked,
        "fused_ranked": fused_ranked,
    }


def _print_ranked(title, ranked_pairs, score_lookup):
    print(title)
    for doc_id, rank_or_score in ranked_pairs:
        print(f"  {rank_or_score!r:>10}  {doc_id:<12}  {DOCUMENTS[doc_id]}")
    print()


if __name__ == "__main__":
    result = search(QUERY_TEXT, QUERY_EMBEDDING)

    print(f"Query: {QUERY_TEXT!r}\n")
    _print_ranked("Keyword-only ranking (rank, doc):", result["keyword_ranked"], None)
    _print_ranked("Vector-only ranking (rank, doc):", result["vector_ranked"], None)
    _print_ranked(
        "Fused RRF ranking (fused score, doc):",
        [(doc_id, round(score, 6)) for doc_id, score in result["fused_ranked"]],
        None,
    )

    print("sky_report keyword score:", result["keyword_scores"]["sky_report"])
    print("zorblax_log vector rank:", dict(result["vector_ranked"])["zorblax_log"])
