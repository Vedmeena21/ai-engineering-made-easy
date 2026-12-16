"""
Toy embeddings built with nothing but the Python standard library.

This is not a real embedding model, needs no API key and no machine
learning library. It builds bag-of-words vectors by counting which words
appear in a sentence, then compares them with a cosine similarity
function written from scratch. The point is to make the sparse-vector-
plus-cosine-similarity mechanism concrete, and to show where plain word
counting breaks: two sentences about the same kind of event can score a
flat zero if they happen to share no exact words.
"""

import math


def tokenize(sentence):
    """Lowercase a sentence and split it into words, stripping punctuation."""
    cleaned = []
    for ch in sentence.lower():
        if ch.isalnum() or ch.isspace():
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    return "".join(cleaned).split()


def build_vocabulary(sentences):
    """Collect every distinct word across all sentences, sorted."""
    words = set()
    for sentence in sentences:
        words.update(tokenize(sentence))
    return sorted(words)


def bag_of_words_vector(sentence, vocabulary):
    """Count how many times each vocabulary word appears in the sentence."""
    tokens = tokenize(sentence)
    return [tokens.count(word) for word in vocabulary]


def hash_vector(sentence, size=16):
    """Hash each word into one of `size` slots and increment that slot.

    This avoids needing to know the full vocabulary ahead of time, at the
    cost of occasional collisions when two different words land in the
    same slot.
    """
    vector = [0] * size
    for word in tokenize(sentence):
        slot = hash(word) % size
        vector[slot] += 1
    return vector


def cosine_similarity(vec_a, vec_b):
    """Cosine of the angle between two equal-length vectors.

    Raises ValueError for empty vectors or vectors of different lengths.
    Returns 0.0 if either vector has zero magnitude (all zeros), since the
    angle to a zero-length vector is undefined; 0.0 is a documented,
    safe convention here rather than a division-by-zero crash.
    """
    if not vec_a or not vec_b:
        raise ValueError("cosine_similarity needs two non-empty vectors")
    if len(vec_a) != len(vec_b):
        raise ValueError("vectors must be the same length")

    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    mag_a = math.sqrt(sum(a * a for a in vec_a))
    mag_b = math.sqrt(sum(b * b for b in vec_b))

    if mag_a == 0 or mag_b == 0:
        return 0.0

    return dot / (mag_a * mag_b)


def demo():
    sentences = [
        "kettle boiling on stove",
        "water heating in pan",
        "car wouldn't start this morning",
        "jump-started the car afterwards",
    ]

    vocabulary = build_vocabulary(sentences)
    print("vocabulary (%d words): %s" % (len(vocabulary), vocabulary))
    print()

    bow_vectors = [bag_of_words_vector(s, vocabulary) for s in sentences]
    print("bag-of-words vectors:")
    for sentence, vector in zip(sentences, bow_vectors):
        print("  %-30s %s" % (sentence, vector))
    print()

    print("pairwise cosine similarity (bag-of-words):")
    for i in range(len(sentences)):
        for j in range(i + 1, len(sentences)):
            sim = cosine_similarity(bow_vectors[i], bow_vectors[j])
            print("  %-30s vs %-30s -> %.3f" % (sentences[i], sentences[j], sim))
    print()

    print("the failure mode: sentence 1 and sentence 2 both describe heating")
    print("a liquid on a kitchen appliance, but they share zero exact words,")
    print("so bag-of-words scores them 0.000 -- the same score as two")
    print("sentences about a completely different topic. meanwhile sentence 3")
    print("and sentence 4, which just happen to repeat the word 'car', come")
    print("out above zero. counting shared words is not the same as")
    print("understanding shared meaning.")
    print()

    hash_vectors = [hash_vector(s, size=16) for s in sentences]
    print("hashing-trick vectors (16 slots, no vocabulary built up front):")
    for sentence, vector in zip(sentences, hash_vectors):
        print("  %-30s %s" % (sentence, vector))
    print()

    print("pairwise cosine similarity (hashing trick):")
    for i in range(len(sentences)):
        for j in range(i + 1, len(sentences)):
            sim = cosine_similarity(hash_vectors[i], hash_vectors[j])
            print("  %-30s vs %-30s -> %.3f" % (sentences[i], sentences[j], sim))


if __name__ == "__main__":
    demo()
