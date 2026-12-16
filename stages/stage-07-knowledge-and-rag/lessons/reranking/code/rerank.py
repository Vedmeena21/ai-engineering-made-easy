"""
Toy two-stage retrieval: a bag-of-words "bi-encoder" first stage, then a
phrase-proximity "cross-encoder" reranker. A fresh, invented illustration
of the SHAPE of the idea, not a real bi-encoder/cross-encoder and not a
reproduction of any library. Stdlib only, no API key, no ML library.

Stage 1 scores each document on its own, by how many query words it
contains, never looking at word positions together with the query.
Stage 2 only runs on the short list stage 1 produced, and scores each
(query, document) pair jointly, by how close together and in what order
the query words sit inside that one document - detail stage 1 cannot see.
"""

import random
import re
import time


def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def first_stage_score(query_tokens, doc_tokens):
    """Independent overlap count: how many distinct query words appear in
    the document, ignoring order and distance."""
    doc_set = set(doc_tokens)
    return sum(1 for t in set(query_tokens) if t in doc_set)


def first_stage_retrieve(query, documents, top_n):
    """Fast, coarse pass over every document. Returns the top_n candidates
    as (doc_id, score, text), highest score first."""
    query_tokens = tokenize(query)
    scored = [
        (doc_id, first_stage_score(query_tokens, tokenize(text)), text)
        for doc_id, text in documents
    ]
    scored.sort(key=lambda row: row[1], reverse=True)
    return scored[:top_n]


def second_stage_score(query_tokens, doc_tokens):
    """Joint, pair-aware score: only possible with the query and this one
    document held together at the same time. Rewards query words that sit
    close together in the document, and adds a bonus if the query words
    that are present keep the query's own relative order."""
    query_set = set(query_tokens)
    positions = {}
    for idx, tok in enumerate(doc_tokens):
        if tok in query_set and tok not in positions:
            positions[tok] = idx

    score = 0.0
    hit_idx = sorted(positions.values())
    for i in range(len(hit_idx) - 1):
        gap = hit_idx[i + 1] - hit_idx[i]
        if gap <= 3:
            score += 1.0 / gap

    present_in_query_order = [t for t in query_tokens if t in positions]
    present_sorted_by_doc_position = sorted(
        present_in_query_order, key=lambda t: positions[t]
    )
    if len(present_in_query_order) >= 2 and present_in_query_order == present_sorted_by_doc_position:
        score += 0.5

    return score


def rerank(query, candidates):
    """Re-scores and re-sorts a short candidate list from stage 1. Never
    sees the rest of the corpus - it can only reorder what it is handed."""
    query_tokens = tokenize(query)
    rescored = [
        (doc_id, second_stage_score(query_tokens, tokenize(text)), text)
        for doc_id, _old_score, text in candidates
    ]
    rescored.sort(key=lambda row: row[1], reverse=True)
    return rescored


DOCS = [
    (1, "to reduce database query latency add a composite index on the filtered columns"),
    (2, "database systems are complex and query planning can be tricky while network latency and reduce costs matter elsewhere"),
    (3, "caching frequently read rows in memory can reduce database load during peak traffic"),
    (4, "query latency on old spinning disks is usually caused by seek time not query logic"),
    (5, "switch to a connection pool to cut down repeated setup cost for every query"),
    (6, "monitor dashboards show cpu and memory usage trends over the last week"),
    (7, "database replicas spread read query load across multiple servers to reduce latency"),
]

QUERY = "reduce database query latency"


def _print_order(label, rows):
    print(label)
    for doc_id, score, text in rows:
        print(f"  doc {doc_id}  score={score:<5.2f} {text[:60]}")


def _make_big_corpus(n):
    """Builds n invented documents by shuffling words from DOCS, just to
    give the timing demo something larger to chew on. Seeded for repeatable
    output."""
    rng = random.Random(42)
    words = sorted({w for _doc_id, text in DOCS for w in tokenize(text)})
    corpus = []
    for i in range(n):
        length = rng.randint(8, 16)
        text = " ".join(rng.choice(words) for _ in range(length))
        corpus.append((1000 + i, text))
    return corpus


def main():
    candidates = first_stage_retrieve(QUERY, DOCS, top_n=4)
    _print_order("Stage 1 (bag-of-words) order:", candidates)

    reranked = rerank(QUERY, candidates)
    _print_order("\nStage 2 (phrase-proximity) order, same 4 candidates:", reranked)

    print(
        "\nNote: doc 2 ties doc 1 and doc 7 on stage-1 overlap count, but its "
        "query words are scattered through unrelated text. Stage 2 sees that "
        "and drops it, which is the improvement the second pass buys."
    )

    print(
        "\nTiming (illustrative only, NOT a real benchmark - trivial toy "
        "work on invented text, not a real bi-encoder or cross-encoder):"
    )
    big_corpus = _make_big_corpus(2000)

    t0 = time.perf_counter()
    big_candidates = first_stage_retrieve(QUERY, big_corpus, top_n=20)
    t1 = time.perf_counter()
    print(f"  stage 1 over {len(big_corpus)} docs:        {t1 - t0:.5f}s")

    t2 = time.perf_counter()
    rerank(QUERY, big_candidates)
    t3 = time.perf_counter()
    print(f"  stage 2 over the {len(big_candidates)} candidates: {t3 - t2:.5f}s")

    t4 = time.perf_counter()
    query_tokens = tokenize(QUERY)
    for _doc_id, text in big_corpus:
        second_stage_score(query_tokens, tokenize(text))
    t5 = time.perf_counter()
    print(f"  stage 2 over all {len(big_corpus)} docs (hypothetical): {t5 - t4:.5f}s")
    print(
        "  the pair-aware pass costs roughly the same per document whether "
        "it is run on 20 or 2000 of them, so its total time grows with how "
        "many documents it sees - which is why it only ever runs on the "
        "short candidate list, never the whole corpus."
    )


if __name__ == "__main__":
    main()
