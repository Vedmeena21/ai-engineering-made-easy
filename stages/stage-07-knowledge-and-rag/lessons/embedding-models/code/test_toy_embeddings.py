"""Tests for toy_embeddings.py. Run with: python3 -m unittest"""

import unittest

from toy_embeddings import (
    bag_of_words_vector,
    build_vocabulary,
    cosine_similarity,
    hash_vector,
    tokenize,
)


class TokenizeTests(unittest.TestCase):
    def test_lowercases_and_splits(self):
        self.assertEqual(tokenize("The Kettle IS Boiling"), ["the", "kettle", "is", "boiling"])

    def test_strips_punctuation(self):
        self.assertEqual(tokenize("he jump-started the car!"), ["he", "jump", "started", "the", "car"])


class VocabularyAndBagOfWordsTests(unittest.TestCase):
    def test_vocabulary_is_sorted_and_deduplicated(self):
        vocab = build_vocabulary(["the cat sat", "the dog sat"])
        self.assertEqual(vocab, sorted(set(vocab)))
        self.assertEqual(vocab, ["cat", "dog", "sat", "the"])

    def test_bag_of_words_counts_match_vocabulary_length(self):
        vocab = build_vocabulary(["the cat sat on the mat"])
        vector = bag_of_words_vector("the cat sat on the mat", vocab)
        self.assertEqual(len(vector), len(vocab))
        # "the" appears twice
        self.assertEqual(vector[vocab.index("the")], 2)

    def test_bag_of_words_zero_for_absent_words(self):
        vocab = build_vocabulary(["the kettle is boiling", "the car wouldn't start"])
        vector = bag_of_words_vector("the kettle is boiling", vocab)
        self.assertEqual(vector[vocab.index("car")], 0)


class HashVectorTests(unittest.TestCase):
    def test_hash_vector_has_requested_size(self):
        vector = hash_vector("the kettle is boiling", size=16)
        self.assertEqual(len(vector), 16)

    def test_hash_vector_total_count_matches_word_count(self):
        sentence = "the kettle is boiling"
        vector = hash_vector(sentence, size=16)
        self.assertEqual(sum(vector), len(tokenize(sentence)))


class CosineSimilarityTests(unittest.TestCase):
    def test_empty_vector_raises(self):
        with self.assertRaises(ValueError):
            cosine_similarity([], [1, 2, 3])
        with self.assertRaises(ValueError):
            cosine_similarity([1, 2, 3], [])

    def test_mismatched_length_raises(self):
        with self.assertRaises(ValueError):
            cosine_similarity([1, 2, 3], [1, 2])

    def test_zero_vector_returns_zero_not_crash(self):
        # one vector is all zeros -> magnitude 0 -> would divide by zero
        # without the guard; must return 0.0 instead of raising.
        self.assertEqual(cosine_similarity([0, 0, 0], [1, 2, 3]), 0.0)
        self.assertEqual(cosine_similarity([0, 0, 0], [0, 0, 0]), 0.0)

    def test_identical_vectors_give_similarity_one(self):
        vector = [1, 2, 0, 3]
        self.assertAlmostEqual(cosine_similarity(vector, vector), 1.0)

    def test_identical_sentences_give_similarity_one(self):
        vocab = build_vocabulary(["the kettle is boiling"])
        vector = bag_of_words_vector("the kettle is boiling", vocab)
        self.assertAlmostEqual(cosine_similarity(vector, vector), 1.0)

    def test_orthogonal_vectors_give_similarity_zero(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0.0)

    def test_bag_of_words_failure_mode_shares_no_words(self):
        # both sentences describe heating a liquid on a kitchen appliance
        # (a related real-world event) but share zero exact words, so
        # bag-of-words must score them 0.0 -- this is the deliberate
        # failure mode the toy example demonstrates.
        sentences = ["kettle boiling on stove", "water heating in pan"]
        vocab = build_vocabulary(sentences)
        vec_a = bag_of_words_vector(sentences[0], vocab)
        vec_b = bag_of_words_vector(sentences[1], vocab)
        self.assertEqual(cosine_similarity(vec_a, vec_b), 0.0)

    def test_tokenize_empty_string_returns_empty_list(self):
        self.assertEqual(tokenize(""), [])

    def test_hash_vector_empty_string_is_all_zero(self):
        self.assertEqual(hash_vector("", size=16), [0] * 16)

    def test_bag_of_words_vector_empty_string_is_all_zero(self):
        vocab = build_vocabulary(["kettle boiling on stove"])
        self.assertEqual(bag_of_words_vector("", vocab), [0] * len(vocab))


if __name__ == "__main__":
    unittest.main()
