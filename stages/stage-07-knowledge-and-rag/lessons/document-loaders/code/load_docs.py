"""
Toy document loader.

Takes hand-written, deliberately messy plain-text "documents" and turns
them into clean (text, metadata) chunks. Standard library only: no PDF
library, no OCR, no API key. Each invented document stands in for one
real loading problem: stray whitespace noise, a heading with no single
universal tag, and a two-column page whose glyphs get interleaved into
one scrambled line.
"""

import re

_MD_HEADING = re.compile(r"^(#{1,6})(?!#)\s*(.*)$")


def clean_whitespace(text):
    """Collapse runs of blank lines down to one, and strip trailing
    spaces from every line. This removes noise only; it does not touch
    anything that carries meaning."""
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned = []
    blank_run = 0
    for line in lines:
        if line == "":
            blank_run += 1
            if blank_run > 1:
                continue
        else:
            blank_run = 0
        cleaned.append(line)
    while cleaned and cleaned[0] == "":
        cleaned.pop(0)
    while cleaned and cleaned[-1] == "":
        cleaned.pop()
    return "\n".join(cleaned)


def detect_headings(lines):
    """Classify each non-blank line as a heading or body line.

    A line counts as a heading if it starts with one to six '#'
    characters followed by real text, or if it is ten words or fewer
    and every letter in it is upper case. A bare '#' with nothing after
    it is a malformed marker, not a heading, and is kept as body text
    so it is not silently dropped. This stands in for the real problem:
    different formats signal "this is a heading" in different ways (a
    markup tag, a style, a font size), with no single flag to read.
    """
    typed = []
    for line in lines:
        stripped = line.strip()
        if stripped == "":
            continue
        match = _MD_HEADING.match(stripped)
        if match:
            title = match.group(2).strip()
            if title:
                typed.append(("heading", title))
            else:
                typed.append(("body", stripped))
            continue
        letters = [c for c in stripped if c.isalpha()]
        looks_like_caps_heading = (
            bool(letters)
            and all(c.isupper() for c in letters)
            and len(stripped.split()) <= 10
        )
        if looks_like_caps_heading:
            typed.append(("heading", stripped))
        else:
            typed.append(("body", stripped))
    return typed


def fix_fake_columns(line, split_at):
    """Split one line that actually holds two unrelated column
    fragments glued together at a known character offset, returning
    them as two separate logical lines instead of one braided line.

    Finding split_at on a real page needs layout analysis; it is given
    here on purpose, to isolate what fixing reading order buys (two
    coherent lines) from how a real loader would detect the split.
    """
    if split_at < 0 or split_at > len(line):
        raise ValueError("split_at is outside the line")
    left = line[:split_at].rstrip()
    right = line[split_at:].strip()
    return left, right


def load(doc_id, raw_text):
    """Turn one raw, messy document into a list of chunks shaped like
    {"text": ..., "metadata": {...}}, grouped by heading. This is the
    shape a loader's output always has: extracted text paired with
    metadata describing where it came from."""
    cleaned = clean_whitespace(raw_text)
    if cleaned == "":
        return []

    typed_lines = detect_headings(cleaned.split("\n"))
    chunks = []
    current_section = None
    current_body = []

    def flush_body():
        if current_body:
            chunks.append({
                "text": " ".join(current_body),
                "metadata": {
                    "source": doc_id,
                    "section": current_section,
                    "kind": "body",
                },
            })

    for kind, text in typed_lines:
        if kind == "heading":
            flush_body()
            current_body = []
            current_section = text
            chunks.append({
                "text": text,
                "metadata": {
                    "source": doc_id,
                    "section": text,
                    "kind": "heading",
                },
            })
        else:
            current_body.append(text)
    flush_body()
    return chunks


if __name__ == "__main__":
    doc_a = (
        "# Shipping notes\n\n\n\n"
        "## Returns   \n"
        "Items can be sent back within 30 days.   \n"
        "\n\n"
        "## Damaged goods\n"
        "Photograph the box before opening it.\n"
        "#\n"
    )

    doc_b_raw_line = "Battery life is long     Install the bracket first"
    doc_b_split_at = 25

    doc_c = (
        "QUARTERLY SAFETY BRIEFING\n"
        "All staff must attend the session.\n"
        "Sign-in sheets are kept for two years.\n"
    )

    print("--- doc_a: before (raw, noisy) ---")
    print(repr(doc_a))
    print("--- doc_a: after (loaded chunks) ---")
    for chunk in load("doc_a", doc_a):
        print(chunk)

    print("\n--- doc_b: before (one braided line) ---")
    print(repr(doc_b_raw_line))
    print("--- doc_b: after (reading order fixed) ---")
    left, right = fix_fake_columns(doc_b_raw_line, doc_b_split_at)
    print("left column: ", repr(left))
    print("right column:", repr(right))

    print("\n--- doc_c: before (raw, caps heading) ---")
    print(repr(doc_c))
    print("--- doc_c: after (loaded chunks) ---")
    for chunk in load("doc_c", doc_c):
        print(chunk)
