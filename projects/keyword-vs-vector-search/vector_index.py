"""
A toy vector index (stdlib only).

This is NOT a real embedding model. There is no trained network and no
semantic understanding of word meaning. Each document becomes a fixed
length vector using the hashing trick: every word is hashed into one of
a fixed number of buckets, and the vector counts how many times each
bucket's words occur in the document (plain bag-of-words, just packed
into a smaller fixed-size vector instead of one slot per unique word).
Two documents end up close together only because they repeat the same
or hash-colliding words, not because they mean the same thing. It is
used here only to show how a vector/cosine ranker behaves differently
from a keyword ranker such as BM25, not as a stand-in for a production
embedding model.
"""

import math
import zlib

from bm25 import tokenize

VECTOR_DIM = 256


def hash_bucket(word, dim=VECTOR_DIM):
    # zlib.crc32 instead of the builtin hash(): Python randomizes str
    # hashes per process by default, which would make bucket
    # assignment (and therefore every score) different on every run.
    return zlib.crc32(word.encode("utf-8")) % dim


def to_vector(text, dim=VECTOR_DIM):
    vec = [0.0] * dim
    for token in tokenize(text):
        vec[hash_bucket(token, dim)] += 1.0
    return vec


def cosine_similarity(vec_a, vec_b):
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorIndex:
    """Hashing-trick bag-of-words index with cosine similarity ranking."""

    def __init__(self, documents, dim=VECTOR_DIM):
        self.dim = dim
        self.doc_ids = [d["id"] for d in documents]
        self.doc_vectors = [to_vector(d["text"], dim) for d in documents]

    def search(self, query, top_k=5):
        """Return [(doc_id, score), ...] sorted by score desc, doc_id asc on ties."""
        if not tokenize(query):
            return []
        query_vec = to_vector(query, self.dim)
        scored = [
            (self.doc_ids[i], cosine_similarity(query_vec, self.doc_vectors[i]))
            for i in range(len(self.doc_ids))
        ]
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return scored[:top_k]
