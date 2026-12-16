# Document loaders: a small worked example

Standard library only. No PDF library, no OCR, no API key. The three
invented "documents" below are hand-written strings, not real files,
and each one stands in for one specific way a real document loader
has to clean up messy input before anything downstream can use it.

## What is in here

- `load_docs.py` — four small functions:
  - `clean_whitespace(text)` strips stray blank lines and trailing
    spaces, separate from any structure decision.
  - `detect_headings(lines)` classifies each line as a heading or body
    line using a simple heuristic (a `#`-style marker, or a short
    all-caps line), standing in for the fact that different formats
    flag "this is a heading" in different ways with no single tag to
    read.
  - `fix_fake_columns(line, split_at)` splits one line that is really
    two unrelated column fragments glued together at a known offset,
    showing what fixing reading order buys once the split point is
    known (finding that point automatically is out of scope here).
  - `load(doc_id, raw_text)` ties the first two together: it cleans the
    text, detects headings, and groups body lines under the heading
    that precedes them, returning a list of `{"text": ..., "metadata":
    {"source", "section", "kind"}}` chunks — the same (text, metadata)
    shape every real loader converges on.
- `test_load_docs.py` — unittest coverage, including an empty document,
  a document with no headings at all, and a malformed heading marker
  (a bare `#` with nothing after it).

## Running it

```
python3 -B -m unittest
python3 -B load_docs.py
```

The second command prints a before/after for three invented documents:
one with heading markers and noisy whitespace, one with a single line
that fakes a two-column artifact, and one with a heading signalled only
by capital letters.

## What this leaves out on purpose

Finding where a real multi-column page should split, telling a scanned
image apart from text that is already there, and recovering a heading
level from font size are all real problems that need more than string
methods and a regular expression. This example only shows the shape of
the fix (messy text and markers in, typed chunks with metadata out)
once the hard detection problem is assumed solved or given up front.
