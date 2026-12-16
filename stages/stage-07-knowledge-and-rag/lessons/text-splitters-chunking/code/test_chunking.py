import unittest

from chunking import (
    split_fixed_size,
    split_sentences,
    split_by_heading,
    normalize_words,
    best_chunk,
    build_chunks,
    DOCUMENTS,
)


class TestFixedSizeSplitter(unittest.TestCase):
    def test_empty_doc(self):
        self.assertEqual(split_fixed_size(""), [])
        self.assertEqual(split_fixed_size("   "), [])

    def test_cuts_every_n_chars(self):
        text = "a" * 25
        chunks = split_fixed_size(text, size=10)
        self.assertEqual(chunks, ["a" * 10, "a" * 10, "a" * 5])

    def test_can_cut_mid_sentence(self):
        text = "The cat sat on the mat."
        chunks = split_fixed_size(text, size=5)
        # no chunk is required to end on a word boundary
        self.assertTrue(any(not c.endswith(" ") and len(c) == 5 for c in chunks))
        self.assertEqual("".join(chunks), text)


class TestSentenceSplitter(unittest.TestCase):
    def test_empty_doc(self):
        self.assertEqual(split_sentences(""), [])

    def test_heading_only_doc_is_empty(self):
        self.assertEqual(split_sentences("## Just a heading"), [])

    def test_doc_with_no_headings(self):
        text = "First sentence here. Second sentence here. Third one too."
        chunks = split_sentences(text, max_chars=1000)
        # with a huge max_chars, all sentences fit in one chunk
        self.assertEqual(len(chunks), 1)
        self.assertIn("First sentence here.", chunks[0])
        self.assertIn("Third one too.", chunks[0])

    def test_never_splits_a_sentence_in_half(self):
        text = "Short one. This is a somewhat longer sentence that keeps going on."
        chunks = split_sentences(text, max_chars=20)
        for chunk in chunks:
            # every chunk should end with sentence-ending punctuation
            self.assertTrue(chunk.endswith(".") or chunk.endswith("!") or chunk.endswith("?"))

    def test_groups_sentences_up_to_limit(self):
        text = "One. Two. Three. Four."
        chunks = split_sentences(text, max_chars=9)
        # "One." (4) + " Two." (5) = 9 chars, fits exactly; "Three." starts new chunk
        self.assertEqual(chunks[0], "One. Two.")


class TestHeadingSplitter(unittest.TestCase):
    def test_empty_doc(self):
        self.assertEqual(split_by_heading(""), [])

    def test_doc_with_no_headings(self):
        text = "Just a plain paragraph with no heading markers at all."
        chunks = split_by_heading(text)
        self.assertEqual(chunks, [text])

    def test_splits_on_each_heading(self):
        text = "## First\nSome text.\n## Second\nMore text."
        chunks = split_by_heading(text)
        self.assertEqual(len(chunks), 2)
        self.assertTrue(chunks[0].startswith("## First"))
        self.assertTrue(chunks[1].startswith("## Second"))

    def test_text_before_first_heading_is_dropped_as_own_chunk(self):
        text = "stray intro text\n## First\nSome text."
        chunks = split_by_heading(text)
        # the stray text before any heading becomes its own chunk
        self.assertEqual(chunks[0], "stray intro text")
        self.assertTrue(chunks[1].startswith("## First"))


class TestKeywordOverlap(unittest.TestCase):
    def test_normalize_words_strips_punctuation_and_case(self):
        words = normalize_words("What's the Cafe's price, today?")
        self.assertIn("whats", words)
        self.assertIn("cafes", words)
        self.assertIn("price", words)
        self.assertIn("today", words)
        self.assertNotIn("?", words)

    def test_best_chunk_picks_highest_overlap(self):
        chunks = [
            "the library is open on weekdays",
            "the cafe sells coffee and pastries",
            "the bus runs every thirty minutes",
        ]
        idx, text, score = best_chunk("when is the library open", chunks)
        self.assertEqual(idx, 0)
        self.assertGreater(score, 0)

    def test_best_chunk_on_empty_chunk_list(self):
        idx, text, score = best_chunk("anything", [])
        self.assertEqual(idx, -1)
        self.assertIsNone(text)

    def test_best_chunk_tie_breaks_to_first(self):
        chunks = ["apple banana", "apple banana"]
        idx, text, score = best_chunk("apple banana", chunks)
        self.assertEqual(idx, 0)

    def test_best_chunk_no_overlap_still_returns_a_chunk(self):
        chunks = ["completely unrelated text here"]
        idx, text, score = best_chunk("xyzzy plugh", chunks)
        self.assertEqual(idx, 0)
        self.assertEqual(score, 0)


class TestBuildChunksOnRealDocuments(unittest.TestCase):
    def test_build_chunks_fixed_size(self):
        chunks = build_chunks(DOCUMENTS, split_fixed_size, size=120)
        self.assertGreater(len(chunks), len(DOCUMENTS))

    def test_build_chunks_sentence(self):
        chunks = build_chunks(DOCUMENTS, split_sentences, max_chars=200)
        self.assertGreaterEqual(len(chunks), len(DOCUMENTS))

    def test_build_chunks_heading(self):
        chunks = build_chunks(DOCUMENTS, split_by_heading)
        # DOC_MIXED has no heading, so it stays one chunk; the rest have one each
        self.assertEqual(len(chunks), len(DOCUMENTS))


if __name__ == "__main__":
    unittest.main()
