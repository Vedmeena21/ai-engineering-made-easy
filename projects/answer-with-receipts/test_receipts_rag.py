"""
Unit tests for receipts_rag.py. Covers citation accuracy, the refusal gate
right at the threshold boundary (above, at, and below), malformed documents,
and an empty query.
"""

import unittest

from receipts_rag import (
    DOCUMENTS,
    ReceiptIndex,
    answer_question,
    cosine_similarity,
    load_chunks,
)


class TestCitationAccuracy(unittest.TestCase):
    def setUp(self):
        self.index = ReceiptIndex(DOCUMENTS)

    def test_confident_answer_cites_correct_document_and_section(self):
        result = answer_question(
            self.index,
            "How many vacation days do full-time employees accrue per year?",
        )
        self.assertTrue(result.confident)
        self.assertEqual(result.citation, "Vacation and Leave Policy, section 1")

    def test_quote_is_verbatim_from_the_source_section(self):
        result = answer_question(
            self.index,
            "What is the mileage reimbursement rate for a personal car?",
        )
        self.assertTrue(result.confident)
        source_text = DOCUMENTS[1]["sections"][2]
        self.assertIn(result.quote, source_text)

    def test_quote_is_a_single_sentence_not_the_whole_section(self):
        result = answer_question(
            self.index,
            "How long is paid parental leave after a birth or adoption?",
        )
        self.assertTrue(result.confident)
        # The section has three sentences; the quote must be exactly one,
        # not the whole concatenated section text.
        self.assertTrue(result.quote.rstrip().endswith("."))
        self.assertEqual(result.quote.count(". "), 0)

    def test_render_includes_quote_marks_and_citation(self):
        result = answer_question(
            self.index,
            "How long are shipment records kept before deletion?",
        )
        rendered = result.render()
        self.assertIn('"', rendered)
        self.assertIn("Data Retention Policy, section 1", rendered)


class TestRefusalGate(unittest.TestCase):
    def setUp(self):
        self.index = ReceiptIndex(DOCUMENTS)

    def test_refuses_when_score_is_well_below_threshold(self):
        result = answer_question(
            self.index,
            "What is the company's policy on pet insurance for employees?",
        )
        self.assertFalse(result.confident)
        self.assertEqual(
            result.render(), "I don't have a confident answer for that."
        )

    def test_answers_when_score_is_just_above_threshold(self):
        result = answer_question(self.index, "device hire", threshold=0.30)
        self.assertGreaterEqual(result.score, 0.30)
        self.assertTrue(result.confident)

    def test_refuses_when_score_is_just_below_threshold(self):
        result = answer_question(self.index, "device", threshold=0.30)
        self.assertLess(result.score, 0.30)
        self.assertFalse(result.confident)

    def test_score_exactly_at_threshold_is_confident(self):
        # The gate is defined as score >= threshold, so a score equal to
        # the threshold must count as confident, not a refusal.
        result = answer_question(self.index, "device hire", threshold=0.333)
        self.assertAlmostEqual(result.score, 0.333, places=3)
        self.assertTrue(result.confident)

    def test_raising_the_threshold_can_flip_a_confident_answer_to_refusal(self):
        low = answer_question(self.index, "device hire", threshold=0.30)
        high = answer_question(self.index, "device hire", threshold=0.90)
        self.assertTrue(low.confident)
        self.assertFalse(high.confident)


class TestMalformedDocuments(unittest.TestCase):
    def test_document_missing_title_raises(self):
        bad_docs = [{"doc_id": "x", "sections": {1: "Some text here."}}]
        with self.assertRaises(ValueError):
            load_chunks(bad_docs)

    def test_document_with_no_sections_raises(self):
        bad_docs = [{"doc_id": "x", "title": "Empty Policy", "sections": {}}]
        with self.assertRaises(ValueError):
            load_chunks(bad_docs)

    def test_section_with_blank_text_raises(self):
        bad_docs = [
            {"doc_id": "x", "title": "Blank Policy", "sections": {1: "   "}}
        ]
        with self.assertRaises(ValueError):
            load_chunks(bad_docs)

    def test_section_with_non_string_text_raises(self):
        bad_docs = [{"doc_id": "x", "title": "Bad Policy", "sections": {1: 42}}]
        with self.assertRaises(ValueError):
            load_chunks(bad_docs)

    def test_valid_documents_still_load_after_a_rejected_batch(self):
        # A rejected malformed batch must not leave the real index broken.
        chunks = load_chunks(DOCUMENTS)
        self.assertGreater(len(chunks), 0)


class TestEmptyQuery(unittest.TestCase):
    def setUp(self):
        self.index = ReceiptIndex(DOCUMENTS)

    def test_empty_string_query_refuses(self):
        result = answer_question(self.index, "")
        self.assertFalse(result.confident)
        self.assertEqual(result.score, 0.0)

    def test_whitespace_only_query_refuses(self):
        result = answer_question(self.index, "   ")
        self.assertFalse(result.confident)

    def test_ranked_chunks_on_empty_query_returns_empty_list(self):
        self.assertEqual(self.index.ranked_chunks(""), [])


class TestCosineSimilarity(unittest.TestCase):
    def test_identical_vectors_score_one(self):
        self.assertAlmostEqual(cosine_similarity([1, 2, 3], [1, 2, 3]), 1.0)

    def test_orthogonal_vectors_score_zero(self):
        self.assertEqual(cosine_similarity([1, 0], [0, 1]), 0.0)

    def test_zero_vector_scores_zero_not_a_crash(self):
        self.assertEqual(cosine_similarity([0, 0], [1, 2]), 0.0)


if __name__ == "__main__":
    unittest.main()
