import unittest

from rerank import (
    DOCS,
    QUERY,
    first_stage_retrieve,
    first_stage_score,
    rerank,
    second_stage_score,
    tokenize,
)


class TestTokenize(unittest.TestCase):
    def test_lowercases_and_splits(self):
        self.assertEqual(tokenize("Reduce Database Latency!"), ["reduce", "database", "latency"])

    def test_empty_string(self):
        self.assertEqual(tokenize(""), [])


class TestFirstStageScore(unittest.TestCase):
    def test_counts_distinct_overlap_only(self):
        query_tokens = ["reduce", "database", "query", "latency"]
        doc_tokens = ["database", "database", "query"]
        self.assertEqual(first_stage_score(query_tokens, doc_tokens), 2)

    def test_no_overlap_is_zero(self):
        self.assertEqual(first_stage_score(["reduce"], ["unrelated", "words"]), 0)

    def test_ignores_order(self):
        forward = first_stage_score(["a", "b"], ["b", "a"])
        backward = first_stage_score(["a", "b"], ["a", "b"])
        self.assertEqual(forward, backward)


class TestFirstStageRetrieve(unittest.TestCase):
    def test_returns_requested_count(self):
        top = first_stage_retrieve(QUERY, DOCS, top_n=3)
        self.assertEqual(len(top), 3)

    def test_sorted_descending_by_score(self):
        top = first_stage_retrieve(QUERY, DOCS, top_n=len(DOCS))
        scores = [row[1] for row in top]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_top_n_larger_than_corpus_is_safe(self):
        top = first_stage_retrieve(QUERY, DOCS, top_n=100)
        self.assertEqual(len(top), len(DOCS))


class TestSecondStageScore(unittest.TestCase):
    def test_adjacent_query_words_score_higher_than_scattered(self):
        query_tokens = tokenize("reduce database query latency")
        contiguous = tokenize("reduce database query latency now")
        scattered = tokenize(
            "database systems and query planning while latency and reduce costs"
        )
        self.assertGreater(
            second_stage_score(query_tokens, contiguous),
            second_stage_score(query_tokens, scattered),
        )

    def test_no_query_words_present_scores_zero(self):
        query_tokens = tokenize("reduce database query latency")
        doc_tokens = tokenize("completely unrelated sentence about cooking")
        self.assertEqual(second_stage_score(query_tokens, doc_tokens), 0.0)

    def test_single_query_word_present_no_order_bonus(self):
        query_tokens = tokenize("reduce database query latency")
        doc_tokens = tokenize("only query appears here")
        self.assertEqual(second_stage_score(query_tokens, doc_tokens), 0.0)


class TestRerank(unittest.TestCase):
    def test_reranked_order_differs_from_first_stage_order(self):
        candidates = first_stage_retrieve(QUERY, DOCS, top_n=4)
        first_stage_order = [doc_id for doc_id, _score, _text in candidates]

        reranked = rerank(QUERY, candidates)
        reranked_order = [doc_id for doc_id, _score, _text in reranked]

        self.assertEqual(set(first_stage_order), set(reranked_order))
        self.assertNotEqual(first_stage_order, reranked_order)

    def test_reranker_demotes_the_scattered_tie(self):
        """Doc 1 (contiguous phrase) and doc 2 (scattered words) tie on
        stage-1 overlap count. The reranker should rank doc 1 above doc 2."""
        candidates = first_stage_retrieve(QUERY, DOCS, top_n=4)
        candidate_ids = [doc_id for doc_id, _score, _text in candidates]
        self.assertIn(1, candidate_ids)
        self.assertIn(2, candidate_ids)

        reranked = rerank(QUERY, candidates)
        reranked_order = [doc_id for doc_id, _score, _text in reranked]
        self.assertLess(reranked_order.index(1), reranked_order.index(2))

    def test_rerank_never_adds_or_drops_candidates(self):
        candidates = first_stage_retrieve(QUERY, DOCS, top_n=5)
        reranked = rerank(QUERY, candidates)
        self.assertEqual(
            {doc_id for doc_id, _s, _t in candidates},
            {doc_id for doc_id, _s, _t in reranked},
        )


if __name__ == "__main__":
    unittest.main()
