"""
Toy chunking demo: three splitter methods + a keyword-overlap "retrieval"
step, with no tokenizer, no embeddings, and no API key. Stdlib only.

Invented knowledge base: a made-up small town's public notices.
"""

import re
import string

# ---------------------------------------------------------------------------
# 1. The invented knowledge base (fresh, made-up content)
# ---------------------------------------------------------------------------

DOC_LIBRARY = """## Maple Hollow library hours
The Maple Hollow public library opens at nine in the morning on weekdays. It closes at six on Monday through Thursday, and at four on Friday. The library is closed on Sundays all year round. Visitors can renew a borrowed book online if nobody else has reserved it."""

DOC_CAFE = """## Hollow Bean cafe menu
The Hollow Bean serves a short menu of coffee, tea, and three kinds of pastry. A regular coffee costs two dollars and fifty cents. The almond croissant sells out most mornings by ten. The cafe does not take reservations for its four outdoor tables."""

DOC_BUS = """## Maple Hollow bus schedule
Bus route seven runs between the library and the town square every thirty minutes on weekdays. On weekends the same route runs every hour instead. The last bus of the day leaves the square at eleven at night. Fares are paid in cash or by a tap card."""

DOC_PARK = """## Willow Park rules
Willow Park is open from dawn until dusk every day of the week. Dogs must stay on a leash inside the park gates. A small pond near the east entrance is stocked with fish for children to watch, not to catch. Grilling is only allowed at the three marked picnic tables."""

DOC_MARKET = """## Saturday market
The Saturday market sets up in the town square from eight in the morning until one in the afternoon. Around a dozen local farms sell vegetables, eggs, and honey there each week. The market pauses for the coldest two months of winter and returns in early spring."""

DOC_MIXED = """Maple Hollow also keeps a lost and found box at the town hall front desk. Items left on a bus or at the market usually end up there within a day or two. The town hall itself is open the same hours as the library, except it also opens for two hours on Saturday mornings."""

DOCUMENTS = [DOC_LIBRARY, DOC_CAFE, DOC_BUS, DOC_PARK, DOC_MARKET, DOC_MIXED]


# ---------------------------------------------------------------------------
# 2. Three splitter functions (re / str only)
# ---------------------------------------------------------------------------

def split_fixed_size(text, size=120):
    """Cut every `size` characters, with no regard for words or sentences."""
    text = text.strip()
    if not text:
        return []
    return [text[i:i + size] for i in range(0, len(text), size)]


def split_sentences(text, max_chars=200):
    """Split into sentences on . ! ? followed by a space, then group whole
    sentences together up to max_chars. Never cuts a sentence in half."""
    text = text.strip()
    if not text:
        return []
    # Drop a leading markdown heading line so it does not count as a sentence.
    text = re.sub(r"^##[^\n]*\n?", "", text).strip()
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?])\s+", text)
    sentences = [s for s in sentences if s]

    chunks = []
    current = ""
    for sentence in sentences:
        if current and len(current) + 1 + len(sentence) > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = (current + " " + sentence).strip()
    if current:
        chunks.append(current)
    return chunks


def split_by_heading(text):
    """Cut wherever a line starts with '##'. Each chunk keeps its heading."""
    text = text.strip()
    if not text:
        return []
    if "##" not in text:
        # No heading at all: the whole document is one chunk.
        return [text]
    # Split right before every '##' line, keeping the marker with its chunk.
    pieces = re.split(r"(?=^##)", text, flags=re.MULTILINE)
    return [p.strip() for p in pieces if p.strip()]


# ---------------------------------------------------------------------------
# 3. Toy keyword-overlap "retrieval" (no embeddings)
# ---------------------------------------------------------------------------

def normalize_words(text):
    """Lowercase, strip punctuation, split on whitespace."""
    text = text.lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return [w for w in text.split() if w]


def best_chunk(question, chunks):
    """Score each chunk by how many of the question's words it contains,
    and return the (index, chunk, score) with the highest overlap count."""
    question_words = set(normalize_words(question))
    best_index, best_text, best_score = -1, None, -1
    for i, chunk in enumerate(chunks):
        chunk_words = set(normalize_words(chunk))
        score = len(question_words & chunk_words)
        if score > best_score:
            best_index, best_text, best_score = i, chunk, score
    return best_index, best_text, best_score


# ---------------------------------------------------------------------------
# 4. Build chunks for the whole knowledge base, per method
# ---------------------------------------------------------------------------

def build_chunks(documents, splitter, **kwargs):
    """Run one splitter over every document and flatten into one chunk list."""
    chunks = []
    for doc in documents:
        chunks.extend(splitter(doc, **kwargs))
    return chunks


# ---------------------------------------------------------------------------
# 5. Demo: run a few questions against all three methods, side by side
# ---------------------------------------------------------------------------

QUESTIONS = [
    "when does the library close on friday",
    "how much does a coffee cost at the cafe",
    "what time does the last bus leave the square",
]


def run_demo():
    fixed_chunks = build_chunks(DOCUMENTS, split_fixed_size, size=120)
    sentence_chunks = build_chunks(DOCUMENTS, split_sentences, max_chars=200)
    heading_chunks = build_chunks(DOCUMENTS, split_by_heading)

    print(f"fixed-size chunks:  {len(fixed_chunks)}")
    print(f"sentence chunks:    {len(sentence_chunks)}")
    print(f"heading chunks:     {len(heading_chunks)}")
    print()

    methods = [
        ("fixed-size", fixed_chunks),
        ("sentence", sentence_chunks),
        ("heading", heading_chunks),
    ]

    for question in QUESTIONS:
        print(f"Q: {question}")
        for name, chunks in methods:
            idx, text, score = best_chunk(question, chunks)
            preview = " ".join(text.split())
            if len(preview) > 90:
                preview = preview[:90] + "..."
            print(f"  [{name:10s}] score={score}  chunk#{idx}: {preview}")
        print()


if __name__ == "__main__":
    run_demo()
