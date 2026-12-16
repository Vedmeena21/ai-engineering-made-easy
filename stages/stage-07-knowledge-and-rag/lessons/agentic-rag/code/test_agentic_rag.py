import unittest

from agentic_rag import run_query, should_retrieve, tokenize, content_words


class TestAgenticRag(unittest.TestCase):

    def test_high_confidence_first_try(self):
        result = run_query("How much light do ferns need for healthy growth?")
        self.assertEqual(result["confidence"], "high")
        self.assertFalse(result["retried"])
        self.assertIn("Ferns", result["answer"])
        self.assertNotIn("Low confidence", result["answer"])

    def test_low_confidence_then_retry_succeeds(self):
        result = run_query("What hydration routine helps ferns stay healthy?")
        self.assertTrue(result["retried"])
        self.assertEqual(result["confidence"], "high")
        self.assertNotIn("Low confidence", result["answer"])

    def test_low_confidence_even_after_retry_falls_back(self):
        result = run_query(
            "What hydration routine and feeding schedule helps ferns?"
        )
        self.assertTrue(result["retried"])
        self.assertEqual(result["confidence"], "low")
        self.assertTrue(result["answer"].startswith("Low confidence:"))

    def test_skips_retrieval_for_unrelated_query(self):
        result = run_query("What time does the train leave?")
        self.assertEqual(result["confidence"], "skipped")
        self.assertFalse(result["retried"])
        self.assertEqual(result["docs"], [])

    def test_should_retrieve_detects_plant_words(self):
        self.assertTrue(should_retrieve("How do I care for my succulent?"))
        self.assertFalse(should_retrieve("What time is the next bus?"))

    def test_tokenize_strips_punctuation(self):
        self.assertEqual(tokenize("Ferns, light!"), ["ferns", "light"])

    def test_content_words_drops_stopwords_and_dupes(self):
        self.assertEqual(
            content_words("What is the light the ferns need?"),
            ["light", "ferns", "need"],
        )


if __name__ == "__main__":
    unittest.main()
