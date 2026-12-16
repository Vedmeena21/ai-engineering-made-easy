import unittest

from rag_basics import (
    DOCUMENTS,
    BROKEN_DOC,
    CODE_DOC,
    TinyStore,
    chunk_document,
    cosine_similarity,
    answer_question,
    scripted_generate,
)


class TestChunking(unittest.TestCase):
    def test_splits_on_sentence_boundaries(self):
        chunks = chunk_document("One sentence. Another sentence.")
        self.assertEqual(chunks, ["One sentence.", "Another sentence."])

    def test_drops_empty_pieces(self):
        chunks = chunk_document("Only one sentence here.")
        self.assertEqual(len(chunks), 1)


class TestCosineSimilarity(unittest.TestCase):
    def test_identical_vectors_score_one(self):
        self.assertAlmostEqual(cosine_similarity([1, 2, 3], [1, 2, 3]), 1.0)

    def test_orthogonal_vectors_score_zero(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0.0)

    def test_zero_vector_is_safe(self):
        self.assertEqual(cosine_similarity([0, 0], [1, 2]), 0.0)


class TestTinyStoreRetrieval(unittest.TestCase):
    def setUp(self):
        self.store = TinyStore(DOCUMENTS)

    def test_vector_search_finds_watering_days_chunk(self):
        hits = self.store.vector_search("What day can I do my watering?")
        self.assertTrue(hits)
        found = [self.store.chunks[i] for i in hits]
        self.assertTrue(any("Tuesday" in c for c in found))

    def test_keyword_search_finds_exact_term(self):
        hits = self.store.keyword_search("shed code")
        found = [self.store.chunks[i] for i in hits]
        self.assertTrue(any("tool shed code" in c for c in found))

    def test_retrieve_combines_vector_and_keyword_hits(self):
        hits = self.store.retrieve("compost bin rules")
        self.assertTrue(hits)
        found = [self.store.chunks[i] for i in hits]
        self.assertTrue(any("compost" in c for c in found))


class TestScriptedAnswering(unittest.TestCase):
    def setUp(self):
        self.store = TinyStore(DOCUMENTS)

    def test_watering_question_names_days(self):
        _, _, answer = answer_question(self.store, "What day can I do my watering?")
        self.assertIn("Tuesday", answer)

    def test_shed_question_mentions_coordinator(self):
        _, _, answer = answer_question(self.store, "What is the tool shed code?")
        self.assertIn("coordinator", answer)

    def test_unrelated_question_returns_fallback_answer(self):
        _, _, answer = answer_question(self.store, "zzz nonsense query zzz")
        self.assertEqual(answer, "No answer: nothing relevant was retrieved.")


class TestExactTermDivergence(unittest.TestCase):
    """Demonstrates the opposite failure on purpose: a chunk that names
    the actual shed code ("zephyr") shares enough words with other chunks
    that its cosine score is diluted below a shorter, more generic chunk
    that never states the code. Vector search alone picks the wrong
    chunk; the keyword index still finds "zephyr" by exact match."""

    def setUp(self):
        self.store = TinyStore(DOCUMENTS + [CODE_DOC])
        self.query = "What is shed code zephyr?"

    def test_vector_search_alone_misses_the_code_chunk(self):
        hits = self.store.vector_search(self.query, top_k=1)
        found = [self.store.chunks[i] for i in hits]
        self.assertTrue(all("zephyr" not in c for c in found))

    def test_keyword_search_finds_the_code_chunk(self):
        hits = self.store.keyword_search(self.query)
        found = [self.store.chunks[i] for i in hits]
        self.assertTrue(any("zephyr" in c for c in found))

    def test_retrieve_recovers_the_code_chunk_vector_search_missed(self):
        hits = self.store.retrieve(self.query, top_k=1)
        found = [self.store.chunks[i] for i in hits]
        self.assertTrue(any("zephyr" in c for c in found))


class TestBrokenChunkBoundary(unittest.TestCase):
    """Demonstrates the chunk-loses-context failure on purpose: the fact
    ("the fee is $15") and the thing it refers to ("a missed watering
    shift") were split onto two sides of a sentence boundary. The query
    only shares words with the chunk that names the cause, so retrieval
    never even reaches the chunk with the dollar amount."""

    def test_retrieval_only_finds_the_cause_chunk_not_the_amount_chunk(self):
        broken_store = TinyStore([BROKEN_DOC])
        retrieved, _, answer = answer_question(
            broken_store, "What is the fine for a missed watering shift?", top_k=2
        )
        self.assertEqual(len(retrieved), 1)
        self.assertIn("watering shift", retrieved[0])
        self.assertNotIn("$15", retrieved[0])
        self.assertEqual(answer, "The retrieved text does not state a dollar amount.")

    def test_generation_can_answer_once_both_chunks_are_given_directly(self):
        # Bypassing retrieval and handing the generator both chunks shows
        # the information was always there; retrieval just never joined
        # the two halves back together on its own.
        broken_store = TinyStore([BROKEN_DOC])
        answer = scripted_generate(
            "What is the fine for a missed watering shift?", broken_store.chunks
        )
        self.assertIn("$15", answer)


if __name__ == "__main__":
    unittest.main()
