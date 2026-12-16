import math
import unittest

import hybrid_search as hs


class TestTokenizeAndKeywordScore(unittest.TestCase):
    def test_tokenize_lowercases_and_splits(self):
        self.assertEqual(hs.tokenize("Nebula Signal Probe"), ["nebula", "signal", "probe"])

    def test_keyword_score_counts_overlap_over_doc_length(self):
        score = hs.keyword_score(["signal"], "a b signal c")
        self.assertAlmostEqual(score, 1 / 4)

    def test_keyword_score_zero_when_no_overlap(self):
        score = hs.keyword_score(["nebula", "signal", "probe"], "the bakery sold fresh bread")
        self.assertEqual(score, 0.0)

    def test_keyword_score_empty_doc_is_zero(self):
        self.assertEqual(hs.keyword_score(["nebula"], ""), 0.0)


class TestCosineSimilarity(unittest.TestCase):
    def test_identical_vectors_give_one(self):
        self.assertAlmostEqual(hs.cosine_similarity((1, 2, 3), (1, 2, 3)), 1.0)

    def test_orthogonal_vectors_give_zero(self):
        self.assertAlmostEqual(hs.cosine_similarity((1, 0, 0), (0, 1, 0)), 0.0)

    def test_matches_hand_computed_value(self):
        # dot = 1*4 + 0*5 + 0*6 = 4; |a| = 1; |b| = sqrt(16+25+36) = sqrt(77)
        expected = 4 / math.sqrt(77)
        self.assertAlmostEqual(hs.cosine_similarity((1, 0, 0), (4, 5, 6)), expected)

    def test_zero_vector_gives_zero_not_division_error(self):
        self.assertEqual(hs.cosine_similarity((0, 0, 0), (1, 2, 3)), 0.0)


class TestRankDocuments(unittest.TestCase):
    def test_ranks_highest_score_first(self):
        ranked = hs.rank_documents({"a": 0.1, "b": 0.9, "c": 0.5})
        self.assertEqual(ranked, [("b", 1), ("c", 2), ("a", 3)])

    def test_ties_keep_insertion_order(self):
        ranked = hs.rank_documents({"a": 0.0, "b": 0.0, "c": 1.0})
        self.assertEqual(ranked, [("c", 1), ("a", 2), ("b", 3)])


class TestReciprocalRankFusion(unittest.TestCase):
    def test_matches_canonical_formula_for_two_lists(self):
        # doc "x" at rank 1 in both lists: 1/(60+1) + 1/(60+1)
        list_a = [("x", 1), ("y", 2)]
        list_b = [("x", 1), ("y", 2)]
        fused = dict(hs.reciprocal_rank_fusion(list_a, list_b, k=60))
        self.assertAlmostEqual(fused["x"], 1 / 61 + 1 / 61)
        self.assertAlmostEqual(fused["y"], 1 / 62 + 1 / 62)

    def test_doc_missing_from_one_list_still_gets_a_score(self):
        list_a = [("x", 1)]
        list_b = [("y", 1)]
        fused = dict(hs.reciprocal_rank_fusion(list_a, list_b, k=60))
        self.assertAlmostEqual(fused["x"], 1 / 61)
        self.assertAlmostEqual(fused["y"], 1 / 61)

    def test_default_k_is_sixty(self):
        fused = dict(hs.reciprocal_rank_fusion([("x", 1)]))
        self.assertAlmostEqual(fused["x"], 1 / 61)


class TestHybridSearchDemo(unittest.TestCase):
    """These confirm the toy collection does what the lesson claims:
    keyword-only and vector-only each miss one relevant toy doc, and only
    the fused RRF ranking surfaces both.
    """

    def setUp(self):
        self.result = hs.search(hs.QUERY_TEXT, hs.QUERY_EMBEDDING)

    def test_sky_report_is_vector_only_findable(self):
        # no literal query words in sky_report -> keyword score is exactly 0
        self.assertEqual(self.result["keyword_scores"]["sky_report"], 0.0)
        # but its toy embedding is close to the query embedding -> high vector rank
        vector_ranks = dict(self.result["vector_ranked"])
        self.assertLessEqual(vector_ranks["sky_report"], 2)

    def test_zorblax_log_is_keyword_only_findable(self):
        # shares the rare word "signal" -> second-best keyword score
        keyword_ranks = dict(self.result["keyword_ranked"])
        self.assertEqual(keyword_ranks["zorblax_log"], 2)
        # but its toy embedding is far from the query -> worst (last) vector rank
        vector_ranks = dict(self.result["vector_ranked"])
        self.assertEqual(vector_ranks["zorblax_log"], len(hs.DOCUMENTS))

    def test_keyword_only_ranking_buries_sky_report(self):
        # with a score of 0, sky_report ties the irrelevant docs in the
        # keyword-only ranking - it is not distinguished from noise
        keyword_ranks = dict(self.result["keyword_ranked"])
        self.assertGreaterEqual(keyword_ranks["sky_report"], 3)

    def test_vector_only_ranking_buries_zorblax_log(self):
        vector_ranks = dict(self.result["vector_ranked"])
        self.assertEqual(vector_ranks["zorblax_log"], len(hs.DOCUMENTS))

    def test_fused_ranking_surfaces_both_toy_docs_above_irrelevant_ones(self):
        fused_order = [doc_id for doc_id, _score in self.result["fused_ranked"]]
        top_three = fused_order[:3]
        self.assertIn("sky_report", top_three)
        self.assertIn("zorblax_log", top_three)
        # both fully irrelevant docs fall outside the top three
        self.assertNotIn("bakery_note", top_three)
        self.assertNotIn("park_note", top_three)

    def test_fused_top_result_is_the_doc_strong_in_both_methods(self):
        fused_order = [doc_id for doc_id, _score in self.result["fused_ranked"]]
        self.assertEqual(fused_order[0], "probe_log")


if __name__ == "__main__":
    unittest.main()
