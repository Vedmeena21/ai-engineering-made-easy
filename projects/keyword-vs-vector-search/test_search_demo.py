"""Unit tests for bm25.py and vector_index.py (stdlib unittest, no network)."""

import math
import unittest

from bm25 import BM25Index, tokenize
from vector_index import VectorIndex, cosine_similarity, to_vector


class TestTokenize(unittest.TestCase):
    def test_lowercases_and_splits_on_punctuation(self):
        self.assertEqual(tokenize("SB-200 Blender!"), ["sb", "200", "blender"])

    def test_empty_string_gives_no_tokens(self):
        self.assertEqual(tokenize(""), [])

    def test_only_punctuation_gives_no_tokens(self):
        self.assertEqual(tokenize("--- ...  !!"), [])


class TestBM25HandComputed(unittest.TestCase):
    """
    A 2-document corpus small enough to check the formula by hand.

    doc A: "cat dog cat"  -> length 3, term counts {cat: 2, dog: 1}
    doc B: "dog dog bird" -> length 3, term counts {dog: 2, bird: 1}

    N = 2, avgdl = 3, k1 = 1.5, b = 0.75 (the BM25Index defaults)

    Query "cat" only appears in doc A, n(cat) = 1:
      idf(cat)   = ln((2 - 1 + 0.5) / (1 + 0.5) + 1) = ln(2) ~= 0.69314718
      denom(A)   = f + k1 * (1 - b + b * |A| / avgdl)
                 = 2 + 1.5 * (0.25 + 0.75 * 3/3) = 2 + 1.5 = 3.5
      score(A)   = idf * (f * (k1 + 1)) / denom = 0.69314718 * (2*2.5) / 3.5
                 ~= 0.99021026
      score(B)   = 0.0 (doc B has no occurrence of "cat")
    """

    def setUp(self):
        self.docs = [
            {"id": "A", "text": "cat dog cat"},
            {"id": "B", "text": "dog dog bird"},
        ]
        self.index = BM25Index(self.docs, k1=1.5, b=0.75)

    def test_hand_computed_score_for_doc_with_the_term(self):
        score_a = self.index.score_document(["cat"], 0)
        expected = math.log(2) * (2 * 2.5) / 3.5
        self.assertAlmostEqual(score_a, expected, places=9)
        self.assertAlmostEqual(score_a, 0.99021026, places=6)

    def test_hand_computed_score_for_doc_without_the_term(self):
        score_b = self.index.score_document(["cat"], 1)
        self.assertEqual(score_b, 0.0)

    def test_search_ranks_the_matching_doc_first(self):
        results = self.index.search("cat", top_k=2)
        self.assertEqual(results[0][0], "A")
        self.assertAlmostEqual(results[0][1], 0.99021026, places=6)
        self.assertEqual(results[1], ("B", 0.0))

    def test_term_absent_from_every_doc_scores_zero_everywhere(self):
        results = self.index.search("elephant", top_k=2)
        self.assertEqual([score for _, score in results], [0.0, 0.0])

    def test_empty_query_returns_no_results(self):
        self.assertEqual(self.index.search("", top_k=5), [])
        self.assertEqual(self.index.search("   ", top_k=5), [])

    def test_tuning_constants_change_the_score(self):
        loose = BM25Index(self.docs, k1=0.0, b=0.0)
        # k1 = 0 collapses the saturation term, so the formula reduces to idf
        score = loose.score_document(["cat"], 0)
        self.assertAlmostEqual(score, math.log(2), places=9)


class TestBM25TieBreaking(unittest.TestCase):
    def test_equal_scores_sort_by_doc_id_ascending(self):
        docs = [
            {"id": 30, "text": "same words here"},
            {"id": 10, "text": "same words here"},
            {"id": 20, "text": "same words here"},
        ]
        index = BM25Index(docs)
        results = index.search("same words", top_k=3)
        scores = [score for _, score in results]
        self.assertAlmostEqual(scores[0], scores[1], places=9)
        self.assertAlmostEqual(scores[1], scores[2], places=9)
        self.assertEqual([doc_id for doc_id, _ in results], [10, 20, 30])


class TestCosineSimilarity(unittest.TestCase):
    def test_identical_vectors_give_similarity_one(self):
        vec = [1.0, 2.0, 3.0]
        self.assertAlmostEqual(cosine_similarity(vec, vec), 1.0, places=9)

    def test_orthogonal_vectors_give_similarity_zero(self):
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0, places=9)

    def test_zero_vector_gives_similarity_zero_not_an_error(self):
        zero = [0.0, 0.0, 0.0]
        other = [1.0, 2.0, 3.0]
        self.assertEqual(cosine_similarity(zero, other), 0.0)
        self.assertEqual(cosine_similarity(zero, zero), 0.0)

    def test_scaled_vectors_still_give_similarity_one(self):
        vec_a = [1.0, 1.0, 0.0]
        vec_b = [5.0, 5.0, 0.0]
        self.assertAlmostEqual(cosine_similarity(vec_a, vec_b), 1.0, places=9)


class TestVectorIndex(unittest.TestCase):
    def setUp(self):
        self.docs = [
            {"id": 1, "text": "the quick brown fox"},
            {"id": 2, "text": "the quick brown fox"},
            {"id": 3, "text": "something else entirely"},
        ]
        self.index = VectorIndex(self.docs, dim=64)

    def test_identical_documents_tie_and_break_on_doc_id(self):
        results = self.index.search("quick fox", top_k=3)
        self.assertAlmostEqual(results[0][1], results[1][1], places=9)
        self.assertEqual([doc_id for doc_id, _ in results[:2]], [1, 2])

    def test_unrelated_query_scores_low_or_zero(self):
        results = self.index.search("something else entirely", top_k=3)
        self.assertEqual(results[0][0], 3)

    def test_empty_query_returns_no_results(self):
        self.assertEqual(self.index.search("", top_k=3), [])

    def test_query_with_no_overlap_with_any_doc(self):
        empty_doc_set = [{"id": 1, "text": ""}]
        index = VectorIndex(empty_doc_set, dim=32)
        results = index.search("anything", top_k=1)
        self.assertEqual(results, [(1, 0.0)])

    def test_to_vector_counts_repeated_words(self):
        vec = to_vector("dog dog dog", dim=16)
        self.assertEqual(sum(vec), 3.0)
        self.assertEqual(max(vec), 3.0)


if __name__ == "__main__":
    unittest.main()
