import unittest

from load_docs import clean_whitespace, detect_headings, fix_fake_columns, load


class TestCleanWhitespace(unittest.TestCase):
    def test_collapses_multiple_blank_lines(self):
        raw = "a\n\n\n\nb"
        self.assertEqual(clean_whitespace(raw), "a\n\nb")

    def test_strips_trailing_spaces(self):
        raw = "a   \nb\t\n"
        self.assertEqual(clean_whitespace(raw), "a\nb")

    def test_drops_leading_and_trailing_blank_lines(self):
        raw = "\n\na\nb\n\n\n"
        self.assertEqual(clean_whitespace(raw), "a\nb")

    def test_empty_input_stays_empty(self):
        self.assertEqual(clean_whitespace(""), "")

    def test_blank_only_input_becomes_empty(self):
        self.assertEqual(clean_whitespace("\n\n\n"), "")


class TestDetectHeadings(unittest.TestCase):
    def test_markdown_heading_is_detected(self):
        result = detect_headings(["# Title", "body line"])
        self.assertEqual(result, [("heading", "Title"), ("body", "body line")])

    def test_all_caps_short_line_is_heading(self):
        result = detect_headings(["QUARTERLY REPORT", "Regular sentence here."])
        self.assertEqual(result[0], ("heading", "QUARTERLY REPORT"))
        self.assertEqual(result[1], ("body", "Regular sentence here."))

    def test_long_all_caps_line_is_not_heading(self):
        long_caps = "THIS LINE HAS MORE THAN TEN WORDS IN IT AND SO IS NOT A HEADING"
        result = detect_headings([long_caps])
        self.assertEqual(result, [("body", long_caps)])

    def test_bare_hash_marker_is_malformed_and_kept_as_body(self):
        result = detect_headings(["#", "## ", "text"])
        self.assertEqual(result, [("body", "#"), ("body", "##"), ("body", "text")])

    def test_blank_lines_are_skipped(self):
        result = detect_headings(["", "  ", "# Title"])
        self.assertEqual(result, [("heading", "Title")])

    def test_mixed_case_line_is_not_a_heading(self):
        result = detect_headings(["Mixed Case Line"])
        self.assertEqual(result, [("body", "Mixed Case Line")])


class TestFixFakeColumns(unittest.TestCase):
    def test_splits_at_given_offset(self):
        line = "Left side text    Right side text"
        left, right = fix_fake_columns(line, 18)
        self.assertEqual(left, "Left side text")
        self.assertEqual(right, "Right side text")

    def test_split_at_zero_puts_everything_on_the_right(self):
        left, right = fix_fake_columns("abc", 0)
        self.assertEqual(left, "")
        self.assertEqual(right, "abc")

    def test_split_at_end_puts_everything_on_the_left(self):
        left, right = fix_fake_columns("abc", 3)
        self.assertEqual(left, "abc")
        self.assertEqual(right, "")

    def test_negative_offset_raises(self):
        with self.assertRaises(ValueError):
            fix_fake_columns("abc", -1)

    def test_offset_past_end_raises(self):
        with self.assertRaises(ValueError):
            fix_fake_columns("abc", 10)


class TestLoad(unittest.TestCase):
    def test_empty_document_returns_no_chunks(self):
        self.assertEqual(load("empty_doc", ""), [])

    def test_blank_only_document_returns_no_chunks(self):
        self.assertEqual(load("blank_doc", "\n\n\n"), [])

    def test_document_with_no_headings_is_one_body_chunk_with_no_section(self):
        raw = "Just a plain paragraph.\nWith a second line.\n"
        chunks = load("no_heading_doc", raw)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["metadata"]["kind"], "body")
        self.assertIsNone(chunks[0]["metadata"]["section"])
        self.assertIn("plain paragraph", chunks[0]["text"])

    def test_heading_then_body_produces_two_chunks_sharing_section(self):
        raw = "# Returns\nItems can be sent back within 30 days.\n"
        chunks = load("doc_a", raw)
        self.assertEqual(len(chunks), 2)
        heading_chunk, body_chunk = chunks
        self.assertEqual(heading_chunk["metadata"], {
            "source": "doc_a", "section": "Returns", "kind": "heading",
        })
        self.assertEqual(body_chunk["metadata"], {
            "source": "doc_a", "section": "Returns", "kind": "body",
        })
        self.assertIn("sent back", body_chunk["text"])

    def test_malformed_heading_marker_does_not_create_a_heading_chunk(self):
        raw = "#\nActual content line.\n"
        chunks = load("malformed_doc", raw)
        kinds = [chunk["metadata"]["kind"] for chunk in chunks]
        self.assertNotIn("heading", kinds)
        self.assertEqual(len(chunks), 1)
        self.assertIn("#", chunks[0]["text"])
        self.assertIn("Actual content line.", chunks[0]["text"])

    def test_overflow_hash_marker_is_kept_as_body_text(self):
        raw = "####### Seven hashes title\nActual content line.\n"
        chunks = load("overflow_doc", raw)
        kinds = [chunk["metadata"]["kind"] for chunk in chunks]
        self.assertNotIn("heading", kinds)
        self.assertEqual(len(chunks), 1)
        self.assertIn("####### Seven hashes title", chunks[0]["text"])

    def test_multiple_sections_group_their_own_body_separately(self):
        raw = (
            "# Shipping notes\n"
            "## Returns\n"
            "Return window is 30 days.\n"
            "## Damaged goods\n"
            "Photograph the box first.\n"
        )
        chunks = load("doc_a", raw)
        sections = [chunk["metadata"]["section"] for chunk in chunks]
        self.assertEqual(
            sections,
            ["Shipping notes", "Returns", "Returns", "Damaged goods", "Damaged goods"],
        )
        self.assertEqual(chunks[2]["text"], "Return window is 30 days.")
        self.assertEqual(chunks[4]["text"], "Photograph the box first.")


if __name__ == "__main__":
    unittest.main()
