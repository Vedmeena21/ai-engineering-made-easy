"""
A tiny RAG (retrieval-augmented generation) demo, stdlib only, no API key,
no network call. Documents are invented community garden rules. Retrieval
uses a hand-built bag-of-words vector with cosine similarity, run alongside
a plain keyword index. Generation is a scripted, rule-based sentence filler,
not a real model. A deliberately broken chunk-boundary case is included to
show that failure mode on purpose.
"""

import math
import re

DOCUMENTS = [
    "Plot 3B is reserved for new members. Each new member gets one raised "
    "bed for their first season.",
    "Watering is allowed on Tuesday, Thursday, and Saturday mornings before "
    "9am. The tap on the north fence is for hand watering only.",
    "The tool shed code changes every season. Ask the garden coordinator "
    "for the current code before borrowing a tool.",
    "Finished compost may be taken from bin 2 on weekends. Bin 1 is for "
    "fresh scraps only and is not ready to use.",
    "Guests may visit any plot holder at any time. A guest may not dig or "
    "plant without the plot holder present.",
    "The committee meets on the first Monday of each month to review new "
    "membership requests and shed access.",
]

# The chunk that names the actual shed code ("zephyr") also mentions the
# board, the coordinator, the committee meeting, the spare key, and the
# north fence, all in the same sentence. Those extra shared words inflate
# this chunk's vector magnitude, so cosine similarity ranks it below a
# shorter, more generic chunk that only talks about shed codes in the
# abstract and never says what the code is. The keyword index has no
# notion of magnitude, so it still finds "zephyr" by exact match.
CODE_DOC = (
    "The shed code for this month is zephyr, and members who forget it "
    "should check the board near the gate, ask the coordinator, wait "
    "until the committee meeting, or try the spare key hidden by the "
    "compost bins near the north fence during the busy spring season."
)

# The fact ("the fee is $15") is split from the thing it refers to ("a
# missed watering shift") by chunking on sentence boundaries. Neither
# resulting chunk answers the question alone, on purpose.
BROKEN_DOC = (
    "Members who sign up for a watering shift and miss it without finding "
    "a replacement owe a fee to the garden fund. The fee is $15 and is "
    "collected at the next committee meeting."
)

STOPWORDS = {
    "a", "an", "the", "is", "are", "for", "to", "of", "on", "and", "may",
    "any", "at", "before", "their", "each", "new", "not", "or", "be",
}


def chunk_document(text):
    """Split on sentence-end punctuation; the simplest possible chunker."""
    pieces = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in pieces if p.strip()]


def tokenize(text):
    words = re.findall(r"[a-z]+", text.lower())
    return [w for w in words if w not in STOPWORDS]


def build_vector(text, vocabulary):
    """A bag-of-words vector: a real vector from real counts, not a real
    embedding model, so cosine similarity below is a real number."""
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


class TinyStore:
    """In-memory store: chunk text, hand-built vectors, and a keyword index."""

    def __init__(self, documents):
        self.chunks = []
        for doc in documents:
            self.chunks.extend(chunk_document(doc))

        all_words = set()
        for chunk in self.chunks:
            all_words.update(tokenize(chunk))
        self.vocabulary = sorted(all_words)
        self.vectors = [build_vector(c, self.vocabulary) for c in self.chunks]

        self.keyword_index = {}
        for i, chunk in enumerate(self.chunks):
            for word in tokenize(chunk):
                self.keyword_index.setdefault(word, set()).add(i)

    def vector_search(self, query, top_k=2):
        query_vec = build_vector(query, self.vocabulary)
        scored = [(cosine_similarity(query_vec, v), i) for i, v in enumerate(self.vectors)]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [i for score, i in scored[:top_k] if score > 0]

    def keyword_search(self, query):
        hits = set()
        for word in tokenize(query):
            hits.update(self.keyword_index.get(word, set()))
        return sorted(hits)

    def retrieve(self, query, top_k=2):
        """Vector hits first, then any keyword-only hits appended after."""
        combined = list(self.vector_search(query, top_k=top_k))
        for i in self.keyword_search(query):
            if i not in combined:
                combined.append(i)
        return combined


def build_prompt(question, retrieved_chunks):
    context = "\n".join(f"- {c}" for c in retrieved_chunks)
    return f"Context:\n{context}\n\nQuestion: {question}"


def scripted_generate(question, retrieved_chunks):
    """Fill a template from key terms in the retrieved text. Deliberately
    not clever: generation here only works with what retrieval handed it."""
    if not retrieved_chunks:
        return "No answer: nothing relevant was retrieved."

    text = " ".join(retrieved_chunks)
    q = question.lower()
    dollar_match = re.search(r"\$\d+", text)

    if "fine" in q or "fee" in q:
        if dollar_match:
            return f"Based on the retrieved text, the amount is {dollar_match.group()}."
        return "The retrieved text does not state a dollar amount."
    if "shed" in q or "tool" in q:
        if "code" in text.lower():
            return "Based on the retrieved text: ask the garden coordinator for the current shed code."
        return "No shed code information was found in the retrieved text."
    if "water" in q:
        days = re.findall(r"(Tuesday|Thursday|Saturday|Monday)", text)
        if days:
            return f"Based on the retrieved text, watering is allowed on: {', '.join(days)}."
        return "No watering schedule was found in the retrieved text."
    if "compost" in q:
        bin_match = re.search(r"bin \d", text.lower())
        if bin_match:
            return f"Based on the retrieved text: use {bin_match.group()} as described."
        return "No compost bin information was found in the retrieved text."
    return f"Based on the retrieved text: {retrieved_chunks[0]}"


def answer_question(store, question, top_k=2):
    indices = store.retrieve(question, top_k=top_k)
    retrieved_chunks = [store.chunks[i] for i in indices]
    prompt = build_prompt(question, retrieved_chunks)
    return retrieved_chunks, prompt, scripted_generate(question, retrieved_chunks)


def run_demo():
    store = TinyStore(DOCUMENTS)
    print("Chunks in store:")
    for i, chunk in enumerate(store.chunks):
        print(f"  [{i}] {chunk}")

    print("\n--- Good case: retrieval finds the chunk that answers the question ---")
    retrieved, _, answer = answer_question(store, "What day can I do my watering?")
    print(f"Retrieved: {retrieved}")
    print(f"Answer: {answer}")

    print(
        "\n--- Exact-term case: keyword matching catches what the toy "
        "vector search dilutes away ---"
    )
    code_store = TinyStore(DOCUMENTS + [CODE_DOC])
    exact_query = "What is shed code zephyr?"
    vector_only = code_store.vector_search(exact_query, top_k=1)
    combined = code_store.retrieve(exact_query, top_k=1)
    print(f"Vector search alone (top_k=1): {[code_store.chunks[i] for i in vector_only]}")
    print(f"Vector + keyword (retrieve):   {[code_store.chunks[i] for i in combined]}")
    print(
        "Note: the chunk that actually names the code (\"zephyr\") shares "
        "words with several other chunks (coordinator, committee, shed "
        "access), which inflates its vector length and lowers its cosine "
        "score below a shorter, more generic chunk that never says what "
        "the code is. Vector search alone picks the wrong chunk. The "
        "keyword index matches \"zephyr\" exactly regardless of chunk "
        "length and brings the right chunk back in."
    )

    print("\n--- Broken case: the fact is split across a chunk boundary ---")
    broken_store = TinyStore([BROKEN_DOC])
    retrieved, _, answer = answer_question(
        broken_store, "What is the fine for a missed watering shift?", top_k=1
    )
    print(f"Retrieved (top_k=1): {retrieved}")
    print(f"Answer: {answer}")
    print(
        "Note: the question shares words with the chunk that names the "
        "cause (a missed watering shift), but the chunk that names the "
        "dollar amount is a separate sentence with no shared words, so "
        "retrieval never reaches it. Sentence chunking cut the amount "
        "away from the thing it refers to, and the answer comes back "
        "incomplete even though both facts exist in the source document."
    )


if __name__ == "__main__":
    run_demo()
