import unittest

import query_refine as qr


class TestTokenize(unittest.TestCase):
    def test_empty_string(self):
        self.assertEqual(qr.tokenize(""), set())

    def test_none(self):
        self.assertEqual(qr.tokenize(None), set())

    def test_basic_split(self):
        self.assertEqual(qr.tokenize("Yellow Leaves"), {"yellow", "leaves"})


class TestScoreQuery(unittest.TestCase):
    def test_empty_query_scores_zero_everywhere(self):
        scores = qr.score_query("", qr.PLANT_INDEX)
        self.assertEqual(len(scores), len(qr.PLANT_INDEX))
        self.assertTrue(all(s == 0 for s in scores.values()))

    def test_no_matches_returns_zero_scores_not_missing(self):
        scores = qr.score_query("spaceship warp drive", qr.PLANT_INDEX)
        self.assertEqual(len(scores), len(qr.PLANT_INDEX))
        self.assertTrue(all(s == 0 for s in scores.values()))

    def test_malformed_index_entry_is_skipped(self):
        bad_index = dict(qr.PLANT_INDEX)
        bad_index["broken_entry"] = "not a set, just a string"
        bad_index["none_entry"] = None
        scores = qr.score_query("yellow leaves", bad_index)
        self.assertNotIn("broken_entry", scores)
        self.assertNotIn("none_entry", scores)
        # the well-formed entries still score normally
        self.assertIn("overwatering", scores)

    def test_known_overlap_counts(self):
        scores = qr.score_query(
            "overwatering root rot waterlogged soil", qr.PLANT_INDEX
        )
        self.assertEqual(scores["overwatering"], 5)
        self.assertEqual(scores["cactus_watering_schedule"], 1)

    def test_raw_vague_query_scores_zero_everywhere(self):
        # The index deliberately avoids everyday words like "plant",
        # "leaves" and "yellow" so the raw vague query has nothing to
        # match against, motivating query refinement in the first place.
        query = "my plant's leaves are turning yellow, what's wrong"
        scores = qr.score_query(query, qr.PLANT_INDEX)
        self.assertTrue(all(s == 0 for s in scores.values()))


class TestRankedList(unittest.TestCase):
    def test_empty_scores(self):
        self.assertEqual(qr.ranked_list({}), [])

    def test_descending_order(self):
        scores = {"a": 1, "b": 3, "c": 2}
        self.assertEqual(qr.ranked_list(scores), ["b", "c", "a"])

    def test_all_zero_scores_keeps_all_docs(self):
        scores = {"a": 0, "b": 0}
        self.assertEqual(set(qr.ranked_list(scores)), {"a", "b"})


class TestFakeRewriteModel(unittest.TestCase):
    def test_empty_query_returns_no_variants(self):
        self.assertEqual(qr.fake_rewrite_model(""), [])

    def test_unrelated_query_returns_no_variants(self):
        self.assertEqual(qr.fake_rewrite_model("what time is it"), [])

    def test_yellow_leaves_trigger_returns_variants(self):
        variants = qr.fake_rewrite_model("leaves turning yellow")
        self.assertGreaterEqual(len(variants), 2)
        self.assertLessEqual(len(variants), 3)


class TestReciprocalRankFusion(unittest.TestCase):
    def test_empty_lists(self):
        self.assertEqual(qr.reciprocal_rank_fusion([]), [])

    def test_single_list_preserves_order(self):
        self.assertEqual(
            qr.reciprocal_rank_fusion([["a", "b", "c"]]), ["a", "b", "c"]
        )

    def test_doc_appearing_in_multiple_lists_ranks_higher(self):
        lists = [["a", "b"], ["b", "a"], ["b", "c"]]
        fused = qr.reciprocal_rank_fusion(lists)
        # b appears at good rank in all three lists, should come out on top
        self.assertEqual(fused[0], "b")

    def test_lists_with_disjoint_docs(self):
        fused = qr.reciprocal_rank_fusion([["a"], ["z"]])
        self.assertEqual(set(fused), {"a", "z"})


class TestMultiQuerySearch(unittest.TestCase):
    def test_empty_query_falls_back_and_returns_all_docs(self):
        fused = qr.multi_query_search("", qr.PLANT_INDEX)
        self.assertEqual(set(fused), set(qr.PLANT_INDEX.keys()))

    def test_no_match_query_falls_back_to_single_query(self):
        fused = qr.multi_query_search("spaceship warp drive", qr.PLANT_INDEX)
        self.assertEqual(set(fused), set(qr.PLANT_INDEX.keys()))

    def test_vague_query_multi_query_beats_single_query(self):
        query = "my plant's leaves are turning yellow, what's wrong"

        single_scores = qr.score_query(query, qr.PLANT_INDEX)
        single_hits = {d for d, s in single_scores.items() if s > 0}

        fused = qr.multi_query_search(query, qr.PLANT_INDEX)
        relevant = {"overwatering", "nitrogen_deficiency", "low_light"}
        fused_hits = {d for d in fused if d in relevant}

        self.assertGreater(len(fused_hits), len(single_hits & relevant))
        # distractor should not be ranked first in the fused result
        self.assertNotEqual(fused[0], "cactus_watering_schedule")


if __name__ == "__main__":
    unittest.main()
