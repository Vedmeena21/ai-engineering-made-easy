"""
Keyword search vs vector search, side by side.

Runs the same query against two small search indexes built over the same
18 fictional documents (manual, FAQ and policy snippets for an invented
company):

  - BM25Index   (bm25.py)         a real keyword/BM25 ranker
  - VectorIndex (vector_index.py) a toy hashing-trick bag-of-words
                                   vector ranker with cosine similarity,
                                   used here as a stand-in for a real
                                   embedding model, not as one

Stdlib only. No API key, no network call, no third-party package.

Usage:
    python3 search_demo.py                 run the 8 built-in example
                                             queries and print the analysis
    python3 search_demo.py --query "..."    run one query of your own
    python3 search_demo.py --k1 1.2 --b 0.5 --query "..."
                                             try different BM25 tuning
"""

import argparse

from bm25 import BM25Index, tokenize
from documents import DOCUMENTS
from vector_index import VectorIndex

TITLES = {d["id"]: d["title"] for d in DOCUMENTS}

# Each built-in example carries the document id a human would consider
# the right answer, plus a short note on why one method did better. Both
# numbers in the note come from an actual run of this code, not a guess.
EXAMPLE_QUERIES = [
    (
        "SB-200 jam",
        3,
        "Both rankers find the right document, but keyword wins on "
        "confidence. 'SB-200' and 'jam' are both uncommon across this "
        "collection (3 documents for 'SB-200', only 1 for 'jam'), so BM25's idf weight on "
        "both terms makes the right document score almost twice the "
        "runner up. The vector index has no idf, so it weighs every "
        "shared word the same regardless of how rare it is, and its "
        "lead over the runner up is much thinner.",
    ),
    (
        "descale",
        5,
        "Keyword wins outright. 'descale' is a single rare word that "
        "appears in exactly one document, which is exactly what BM25's "
        "idf term is built to reward. The hashing-trick vector packs "
        "every word into one of 256 buckets, so two unrelated words can "
        "land in the same bucket and get counted as if they were the "
        "same word; here 'descale' happens to share a bucket with the "
        "common word 'for', which is enough to tip the vector index "
        "toward an unrelated vacuum manual on this one-word query.",
    ),
    (
        "late payment fee",
        17,
        "Both rankers find the right document, but keyword wins by a "
        "wide margin on confidence. All three query words are uncommon "
        "across the collection, so BM25 stacks their idf weights onto "
        "one document. The vector index also lands on the right "
        "document, but its lead over the next closest result is much "
        "smaller, since it is not giving those words any extra credit "
        "for being rare.",
    ),
    (
        "runs for forty minutes on a full charge",
        6,
        "Keyword wins. This phrase is close to a direct quote from the "
        "cordless vacuum manual, and 'charge' and 'runs' are both "
        "uncommon across the collection, so BM25's idf weight makes "
        "that match decisive. BM25 is still a bag-of-words scorer and "
        "gets no credit for word order; the win here comes from rare "
        "words, not from recognizing a phrase. The vector index instead "
        "ranks the battery FAQ first, by a thin margin driven mostly by "
        "a couple of shared hash buckets, some of them real word "
        "matches and some of them collisions between unrelated words; "
        "the vector has no way to tell the two apart, or to tell a "
        "near-quote from a loosely related document.",
    ),
    (
        "fill the tank before you brew a pot",
        4,
        "Vector wins, narrowly. The right document and the descaling "
        "document for the same coffee maker share almost every word in "
        "this query, so it is a genuinely close call. BM25's additive "
        "score happens to tip very slightly toward the descaling "
        "document, while the vector index's length-normalized cosine "
        "score favors the user manual instead, which is the better "
        "answer here.",
    ),
    (
        "every three months",
        7,
        "Effectively a tie. Two unrelated documents, a filter "
        "replacement note and a descaling note, use this exact phrase, "
        "and nothing else in the query tells them apart. Both rankers "
        "land on the same document, but by a razor-thin margin over "
        "the other one. A query this generic cannot be answered with "
        "confidence by either method.",
    ),
    (
        "drops with age after a couple of years",
        8,
        "Keyword wins. This is a paraphrase of a sentence about "
        "battery life, and BM25 still finds it because 'drops' and "
        "'age' are uncommon enough to carry weight. The vector index, "
        "with no idf to lean on, gets outvoted by an unrelated "
        "employee discount policy that happens to share several "
        "ordinary words with the query.",
    ),
    (
        "can I cancel my order after it ships",
        14,
        "Both rankers find the right document, but keyword wins on "
        "confidence. The question reuses the document's own wording "
        "closely enough that BM25's score for it is more than double "
        "the runner up. The vector index gets the same top answer, but "
        "its lead is much smaller, so a small change in wording could "
        "easily flip it.",
    ),
]


def build_indexes(k1=1.5, b=0.75):
    bm25 = BM25Index(DOCUMENTS, k1=k1, b=b)
    vector = VectorIndex(DOCUMENTS)
    return bm25, vector


def print_side_by_side(query, bm25, vector, top_k=4):
    bm25_results = bm25.search(query, top_k)
    vector_results = vector.search(query, top_k)

    print(f"query: {query!r}")
    if not tokenize(query):
        print("  (empty query: no words to score, both lists are empty)")
        return bm25_results, vector_results

    print(f"  {'keyword / BM25':<42} {'vector (toy)':<42}")
    for row in range(max(len(bm25_results), len(vector_results))):
        left = ""
        right = ""
        if row < len(bm25_results):
            doc_id, score = bm25_results[row]
            left = f"{row + 1}. [{doc_id}] {TITLES[doc_id][:32]:<32} {score:5.2f}"
        if row < len(vector_results):
            doc_id, score = vector_results[row]
            right = f"{row + 1}. [{doc_id}] {TITLES[doc_id][:32]:<32} {score:5.2f}"
        print(f"  {left:<42} {right:<42}")
    return bm25_results, vector_results


def describe_outcome(bm25_results, vector_results, expected_id=None):
    """A short, generic note about what happened, with no built-in answer key."""
    if not bm25_results and not vector_results:
        return "No result from either ranker."
    bm25_top = bm25_results[0][0] if bm25_results else None
    vector_top = vector_results[0][0] if vector_results else None
    if bm25_top == vector_top:
        return f"Both rankers agree: document {bm25_top} ({TITLES[bm25_top]})."
    note = (
        f"They disagree: keyword picked document {bm25_top} "
        f"({TITLES[bm25_top]}), vector picked document {vector_top} "
        f"({TITLES[vector_top]})."
    )
    if expected_id is not None:
        if bm25_top == expected_id and vector_top != expected_id:
            note += " Keyword matches the expected answer."
        elif vector_top == expected_id and bm25_top != expected_id:
            note += " Vector matches the expected answer."
    return note


def run_demo(bm25, vector, top_k=4):
    print("=" * 78)
    print("Keyword search (BM25) vs vector search (toy bag-of-words), side by side")
    print("=" * 78)
    for query, expected_id, analysis in EXAMPLE_QUERIES:
        print()
        bm25_results, vector_results = print_side_by_side(query, bm25, vector, top_k)
        print(f"  -> {describe_outcome(bm25_results, vector_results, expected_id)}")
        print(f"  why: {analysis}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", help="run one query instead of the demo set")
    parser.add_argument("--k", type=int, default=4, help="results per ranker (default 4)")
    parser.add_argument("--k1", type=float, default=1.5, help="BM25 k1 (default 1.5)")
    parser.add_argument("--b", type=float, default=0.75, help="BM25 b (default 0.75)")
    args = parser.parse_args()

    bm25, vector = build_indexes(k1=args.k1, b=args.b)

    if args.query is not None:
        bm25_results, vector_results = print_side_by_side(args.query, bm25, vector, args.k)
        print(f"-> {describe_outcome(bm25_results, vector_results)}")
    else:
        run_demo(bm25, vector, args.k)


if __name__ == "__main__":
    main()
