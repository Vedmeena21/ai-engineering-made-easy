"""
A real BM25 ranking implementation (stdlib only).

BM25 is the standard keyword-ranking formula used by search engines such
as Elasticsearch and Lucene before anyone brings embeddings into it. It
scores a document for a query by summing, over each query word, an
inverse-document-frequency weight times a saturated term-frequency term
that is adjusted for document length.

score(D, Q) = sum over each query term t of:
    idf(t) * ( f(t, D) * (k1 + 1) ) / ( f(t, D) + k1 * (1 - b + b * |D| / avgdl) )

idf(t) = ln( (N - n(t) + 0.5) / (n(t) + 0.5) + 1 )

N        = number of documents in the collection
n(t)     = number of documents containing term t
f(t, D)  = how many times term t appears in document D
|D|      = number of tokens in document D
avgdl    = average document length across the collection
k1, b    = tuning constants (k1 controls term-frequency saturation,
           b controls how much document length is penalized)
"""

import math
from collections import Counter


def tokenize(text):
    """Lowercase and split on anything that is not a letter or digit."""
    word = []
    tokens = []
    for ch in text.lower():
        if ch.isalnum():
            word.append(ch)
        elif word:
            tokens.append("".join(word))
            word = []
    if word:
        tokens.append("".join(word))
    return tokens


class BM25Index:
    """BM25 index over a fixed list of documents."""

    def __init__(self, documents, k1=1.5, b=0.75):
        """documents: list of {"id": ..., "text": ...}."""
        self.k1 = k1
        self.b = b
        self.doc_ids = [d["id"] for d in documents]
        self.doc_term_counts = [Counter(tokenize(d["text"])) for d in documents]
        self.doc_lengths = [sum(c.values()) for c in self.doc_term_counts]
        self.n_docs = len(documents)
        self.avg_doc_len = (
            sum(self.doc_lengths) / self.n_docs if self.n_docs else 0.0
        )
        self.doc_freq = Counter()
        for counts in self.doc_term_counts:
            for term in counts:
                self.doc_freq[term] += 1

    def _idf(self, term):
        n_t = self.doc_freq.get(term, 0)
        return math.log((self.n_docs - n_t + 0.5) / (n_t + 0.5) + 1)

    def score_document(self, query_terms, doc_index):
        counts = self.doc_term_counts[doc_index]
        doc_len = self.doc_lengths[doc_index]
        total = 0.0
        for term in query_terms:
            f = counts.get(term, 0)
            if f == 0:
                continue
            idf = self._idf(term)
            denom = f + self.k1 * (1 - self.b + self.b * doc_len / self.avg_doc_len)
            total += idf * (f * (self.k1 + 1)) / denom
        return total

    def search(self, query, top_k=5):
        """Return [(doc_id, score), ...] sorted by score desc, doc_id asc on ties."""
        query_terms = tokenize(query)
        if not query_terms:
            return []
        scored = [
            (self.doc_ids[i], self.score_document(query_terms, i))
            for i in range(self.n_docs)
        ]
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return scored[:top_k]
