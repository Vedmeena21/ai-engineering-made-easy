"""
Agentic RAG, smallest working version.

No network, no API key, no real model. A scripted "model" and a scripted
"judge" stand in for what an LLM would do, so every decision in the loop is
a plain line of Python that can be traced by hand. This says nothing about
how a real model judges relevance; it only shows the retrieve, evaluate,
retry-or-fall-back shape.
"""

import re

# Tiny invented knowledge base: five plant-care facts and one distractor
# about something unrelated, so a bad retrieval has somewhere to go wrong.
DOCUMENTS = [
    "Ferns thrive in indirect light and need consistently damp soil to stay healthy.",
    "Succulents store water in their leaves and need very little watering.",
    "Orchids prefer bright indirect light and should dry out slightly between waterings.",
    "Pothos vines tolerate low light and grow well in both soil and water.",
    "Cactus plants need full sun and sandy, well draining soil to avoid root rot.",
    "The 8:15 train to the city centre now departs from platform two on weekdays.",
]

PLANT_TRIGGERS = {
    "plant", "plants", "fern", "ferns", "succulent", "succulents",
    "orchid", "orchids", "pothos", "cactus", "cacti",
}

STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "how", "what", "why",
    "to", "for", "and", "in", "of", "on", "with", "i", "my", "me",
    "you", "your", "it", "this", "that", "or", "about", "can", "will",
}

CONFIDENCE_THRESHOLD = 0.5
RETRIEVE_COUNT = 2


def tokenize(text):
    """Lowercase words with punctuation stripped, as a list."""
    return re.findall(r"[a-z0-9]+", text.lower())


def content_words(text):
    """Tokens with stopwords removed, order preserved, no duplicates."""
    seen = []
    for word in tokenize(text):
        if word not in STOPWORDS and word not in seen:
            seen.append(word)
    return seen


def should_retrieve(query):
    """Scripted model: retrieve only if the query names a plant topic."""
    return bool(set(tokenize(query)) & PLANT_TRIGGERS)


def retrieve(query_words, k=RETRIEVE_COUNT):
    """Toy retriever: keyword overlap with each document, top k returned."""
    scored = []
    for doc in DOCUMENTS:
        doc_words = set(tokenize(doc))
        overlap = len(set(query_words) & doc_words)
        scored.append((overlap, doc))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [doc for _, doc in scored[:k]]


def judge(query_words, docs):
    """Scripted judge: fraction of query words found in the retrieved text."""
    if not query_words:
        return 0.0
    combined = set()
    for doc in docs:
        combined |= set(tokenize(doc))
    matched = sum(1 for word in query_words if word in combined)
    return matched / len(query_words)


def rewrite_query(query_words):
    """Drop the first query word that matches no document anywhere.

    A crude stand-in for query reformulation: the word most likely dragging
    the match ratio down is the one nothing in the store recognises at all.
    """
    all_doc_words = set()
    for doc in DOCUMENTS:
        all_doc_words |= set(tokenize(doc))
    for i, word in enumerate(query_words):
        if word not in all_doc_words:
            return query_words[:i] + query_words[i + 1:]
    return query_words[:-1]  # fallback: drop the last word if all matched


def generate_answer(query_words, docs, low_confidence=False):
    """Stitch together sentences from docs that contain a matched keyword."""
    sentences = []
    for doc in docs:
        for sentence in doc.split(". "):
            if set(tokenize(sentence)) & set(query_words):
                sentence = sentence.strip().rstrip(".")
                if sentence not in sentences:
                    sentences.append(sentence)
    answer = ". ".join(sentences) + "." if sentences else "I found nothing specific."
    if low_confidence:
        answer = "Low confidence: " + answer
    return answer


def run_query(query):
    """The full loop: retrieve, judge, one rewrite-and-retry, then answer."""
    if not should_retrieve(query):
        return {
            "answer": "I don't have information on that.",
            "confidence": "skipped",
            "retried": False,
            "docs": [],
        }

    words = content_words(query)
    docs = retrieve(words)
    score = judge(words, docs)
    retried = False

    if score <= CONFIDENCE_THRESHOLD:
        retried = True
        words = rewrite_query(words)
        docs = retrieve(words)
        score = judge(words, docs)

    confident = score > CONFIDENCE_THRESHOLD
    return {
        "answer": generate_answer(words, docs, low_confidence=not confident),
        "confidence": "high" if confident else "low",
        "retried": retried,
        "docs": docs,
    }


if __name__ == "__main__":
    demo_queries = [
        "How much light do ferns need for healthy growth?",
        "What hydration routine helps ferns stay healthy?",
        "What hydration routine and feeding schedule helps ferns?",
        "What time does the train leave?",
    ]
    for q in demo_queries:
        result = run_query(q)
        print("Query:", q)
        print("  confidence:", result["confidence"], "| retried:", result["retried"])
        print("  answer:", result["answer"])
        print()
