"""
Answer with receipts: a small retrieval-augmented answering system, stdlib
only, no API key, no network call, no third-party packages.

The source documents (in policy_documents.py) are invented policies for a
fictional company called Harlow Freight. Every answer this system gives
must quote the exact sentence it came from, name the document and section
number it came from, and refuse to answer when nothing retrieved clears a
similarity threshold.

Retrieval is a bag-of-words vector with cosine similarity, a stand-in for a
real embedding model: the vectors are raw word counts, not learned
embeddings, so the similarity scores below are rough and literal rather
than semantic. Generation is scripted: it never writes a word that was not
already in a retrieved sentence; it only selects and assembles.
"""

import math
import re

from policy_documents import DOCUMENTS

STOPWORDS = {
    "a", "an", "the", "is", "are", "for", "to", "of", "on", "and", "or",
    "in", "at", "with", "by", "as", "be", "been", "may", "must", "any",
    "its", "their", "this", "that", "than", "it", "within", "per",
}


# ---------------------------------------------------------------------------
# Chunking and tokenizing
# ---------------------------------------------------------------------------

def split_sentences(text):
    """Split a section's text into its sentences, the smallest unit a quote
    can be pulled from."""
    pieces = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in pieces if p.strip()]


def tokenize(text):
    words = re.findall(r"[a-z]+", text.lower())
    return [w for w in words if w not in STOPWORDS]


class Chunk:
    """One retrieval unit: a single policy section, kept whole for scoring,
    with its sentences kept separately so a quote can point at just one."""

    def __init__(self, doc_id, title, section_num, text):
        self.doc_id = doc_id
        self.title = title
        self.section_num = section_num
        self.text = text
        self.sentences = split_sentences(text)

    def citation(self):
        return f"{self.title}, section {self.section_num}"


def load_chunks(documents):
    """Turn the raw DOCUMENTS structure into a flat list of Chunk objects.
    Raises ValueError on a malformed document so a bad entry fails loudly
    instead of silently vanishing from the index."""
    chunks = []
    for doc in documents:
        if "doc_id" not in doc or "title" not in doc or "sections" not in doc:
            raise ValueError(f"document missing a required field: {doc!r}")
        if not doc["sections"]:
            raise ValueError(f"document {doc['doc_id']!r} has no sections")
        for section_num, text in doc["sections"].items():
            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"document {doc['doc_id']!r} section {section_num!r} "
                    "has empty or non-text content"
                )
            chunks.append(Chunk(doc["doc_id"], doc["title"], section_num, text))
    return chunks


# ---------------------------------------------------------------------------
# Toy vector index
# ---------------------------------------------------------------------------

def build_vector(text, vocabulary):
    """A bag-of-words count vector over a fixed vocabulary. This is a stand-in
    for a real embedding: it only knows which words appear and how often,
    nothing about meaning, order, or synonyms."""
    counts = {word: 0 for word in vocabulary}
    for word in tokenize(text):
        if word in counts:
            counts[word] += 1
    return [counts[word] for word in vocabulary]


def cosine_similarity(vec_a, vec_b):
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    mag_a = math.sqrt(sum(a * a for a in vec_a))
    mag_b = math.sqrt(sum(b * b for b in vec_b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


class ReceiptIndex:
    """Holds every section chunk and a hand-built vector for each one."""

    def __init__(self, documents):
        self.chunks = load_chunks(documents)
        vocab = set()
        for chunk in self.chunks:
            vocab.update(tokenize(chunk.text))
        self.vocabulary = sorted(vocab)
        self.vectors = [build_vector(c.text, self.vocabulary) for c in self.chunks]

    def ranked_chunks(self, query):
        """Every chunk with its similarity score, best first."""
        if not query or not query.strip():
            return []
        query_vec = build_vector(query, self.vocabulary)
        scored = [
            (cosine_similarity(query_vec, vec), chunk)
            for vec, chunk in zip(self.vectors, self.chunks)
        ]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return scored


# ---------------------------------------------------------------------------
# Scripted generation: quote, cite, or refuse
# ---------------------------------------------------------------------------

SIMILARITY_THRESHOLD = 0.30


def best_sentence(chunk, query):
    """Pick the single sentence inside a chunk with the most query words in
    common, so the quote is as narrow as the chunk allows. Ties keep the
    first sentence."""
    query_words = set(tokenize(query))
    best, best_score = chunk.sentences[0], -1
    for sentence in chunk.sentences:
        overlap = len(query_words & set(tokenize(sentence)))
        if overlap > best_score:
            best, best_score = sentence, overlap
    return best


class Answer:
    """What answer_question returns: enough to render a result and to let a
    test check the gate, the quote, and the citation independently."""

    def __init__(self, question, confident, score, quote=None, citation=None):
        self.question = question
        self.confident = confident
        self.score = score
        self.quote = quote
        self.citation = citation

    def render(self):
        if not self.confident:
            return "I don't have a confident answer for that."
        return f'"{self.quote}" -- {self.citation}'


def answer_question(index, question, threshold=SIMILARITY_THRESHOLD):
    """The whole pipeline: rank chunks, check the gate, quote the winner."""
    ranked = index.ranked_chunks(question)
    if not ranked or ranked[0][0] < threshold:
        top_score = ranked[0][0] if ranked else 0.0
        return Answer(question, confident=False, score=top_score)

    top_score, top_chunk = ranked[0]
    quote = best_sentence(top_chunk, question)
    return Answer(
        question,
        confident=True,
        score=top_score,
        quote=quote,
        citation=top_chunk.citation(),
    )


# ---------------------------------------------------------------------------
# Built-in demo questions
# ---------------------------------------------------------------------------

EXAMPLE_QUESTIONS = [
    ("confident",
     "How many vacation days do full-time employees accrue per year?"),
    ("confident",
     "How long is paid parental leave after a birth or adoption?"),
    ("confident",
     "How long are shipment records kept before deletion?"),
    ("confident",
     "What is the mileage reimbursement rate for a personal car?"),
    ("refusal (out of scope)",
     "What is the company's policy on pet insurance for employees?"),
    ("refusal (out of scope)",
     "Can an employee bring their dog to the warehouse?"),
    ("refusal (same topic, different words)",
     "What's my annual PTO accrual?"),
    ("borderline just above threshold",
     "device hire"),
    ("borderline just below threshold",
     "device"),
]


def run_demo():
    index = ReceiptIndex(DOCUMENTS)
    print(f"Indexed {len(index.chunks)} section chunks from "
          f"{len(DOCUMENTS)} documents. Vocabulary size: "
          f"{len(index.vocabulary)} words.")
    print(f"Similarity threshold: {SIMILARITY_THRESHOLD}\n")

    for label, question in EXAMPLE_QUESTIONS:
        result = answer_question(index, question)
        print(f"[{label}]")
        print(f"Q: {question}")
        print(f"top similarity score: {result.score:.3f}")
        print(f"A: {result.render()}")
        print()


if __name__ == "__main__":
    run_demo()
