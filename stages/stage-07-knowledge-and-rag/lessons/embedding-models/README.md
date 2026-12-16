# Embedding models

## The idea in a paragraph

An embedding turns a piece of text into a fixed-length list of numbers. That length, the embedding's dimensionality, stays the same no matter how long the input was: a two-word query and a ten-page report from the same model come out as the same size list. The same basic idea extends to images, audio and other content, each with its own models trained the same way, but every example, every line of code and every source in this lesson sticks to text. The individual numbers are not the point. What matters is where the whole list sits relative to other lists it could be compared with. A model is trained so that inputs with related meaning land at nearby points and inputs with unrelated meaning land far apart, which turns "a vector of numbers" into a coordinate in a space built so that distance tracks meaning. Search, deduplication, clustering and recommendation all reduce to the same underlying question: given one point, which other points are nearby?

## How it works

### Turning text into numbers

A model reads the input text and produces a vector as its output. The vector is dense if almost every position holds a nonzero number, which is what neural embedding models typically produce. A sparse representation goes the other way: it reserves one slot per vocabulary word, so nearly all slots sit at zero and only words that actually appear get a nonzero weight, the way classic keyword scoring works.

Dense vectors catch things that mean the same thing even when worded differently, because the model learned which inputs should land near each other regardless of exact wording. Sparse vectors catch exact matches: a product code, a name, an error string, anything where a literal match matters and a "close enough" neural guess would be a liability. Because the two catch different failure cases, production search systems increasingly run both and merge the two ranked lists into one, an approach usually called hybrid search. One common merging technique, reciprocal rank fusion, combines rank positions rather than raw scores; it is one specific method, not another name for hybrid search itself.

### Measuring similarity

Once two pieces of content are each a vector, comparing them means comparing two arrows from the same origin in a many-dimensional space. Cosine similarity looks only at the angle between the two, ignoring how long either one is: it is the dot product of the vectors divided by the product of their lengths, ranging from -1 (opposite directions) through 0 (at right angles) to 1 (the same direction). Dot product multiplies matching positions and adds the results, with no adjustment for length; it is cheaper to compute, and gives the same ranking as cosine similarity once every vector has been scaled to length one, a step called normalizing. Many search systems normalize vectors once, at storage time, so a plain dot product can stand in for cosine similarity at query time.

Neither measure says how far apart two vectors are in absolute terms — that is a different quantity, Euclidean distance. Two vectors can point in almost the same direction, scoring a high cosine similarity, while differing a great deal in length, if the model was not trained to make length meaningless.

### Dimensionality and its tradeoffs

A longer vector can usually capture more distinctions, but every added position costs more to store and more to compare, since comparing two vectors takes work roughly proportional to their length. At a scale of millions of stored vectors that cost adds up, so the length of an embedding is something to tune, not maximize. At that scale, production systems also stop comparing a query against every stored vector one by one: they build an approximate nearest-neighbor index, typically graph- or cluster-based, searching only a small portion of the vectors and trading a little accuracy for a large speedup.

Two techniques for controlling that cost show up across current providers. The first works at generation time: a caller can ask for a shorter vector than the model's full native size. OpenAI's embedding models take a "dimensions" setting that trims the output below their defaults of 1,536 and 3,072 numbers; Cohere and Voyage AI offer similar ranges, from 256 up to 2,048, on models with context lengths up to Voyage's 32,000 tokens. This is often trained in through a method nicknamed "matryoshka" embeddings, after nesting dolls: the model learns so that cutting the vector to its first N numbers still gives a usable, rougher embedding, since those numbers already carry a coarser version of the full vector.

The second technique works after a vector already exists: quantization stores each number in a smaller format than a standard float, as an 8-bit integer or even a single bit per position. Cohere's current model supports int8, uint8 and binary formats directly, trading some accuracy for a large cut in storage and faster comparisons. The two techniques attack the same cost from different ends: one shortens the list, the other shrinks each entry.

### What differs between embedding models

Every embedding model does the same basic job, mapping text to a fixed-length vector, but they differ along a few axes: general-purpose versus trained toward a narrower domain such as code or legal text; downloadable and self-hostable (even Voyage AI, which keeps its larger models API-only, releases its smallest one openly on Hugging Face) versus API-only; context length and batch limits; and whether queries and documents need labeling differently, since the two are often short versus long.

A smaller or faster variant in a provider's lineup usually trades benchmark accuracy for lower cost: OpenAI's smaller current model processes roughly 62,500 pages per dollar at a benchmark score of about 62.3 percent, against roughly 9,615 pages per dollar at about 64.6 percent for its larger model, a sizable drop in throughput for a few points of score. There is no single best model in the abstract, which lines up with providers shipping several rather than one.

A trained model earns that cost. A 2019 paper on sentence embeddings found that finding the closest match among 10,000 candidate sentences by running every pair through a large language model needed roughly 50 million computations, around 65 hours on hardware of its time; once the sentences are turned into fixed vectors ahead of time, finding that same pair drops to about 5 seconds.

### Benchmarks: what a score does and does not tell you

That same benchmark evaluates models across a broad suite: 8 distinct task types spanning 58 datasets across 112 languages in the original paper, grown since. A score a vendor quotes is usually an average across that suite, or a chosen subset, useful for narrowing a shortlist but not a guarantee for your use case, since an average over different task types can hide weakness on the one that matters to you. The benchmark's own authors found that no single method dominated every task type tested, which argues for checking performance on your actual task rather than trusting one headline number. These leaderboards also move over time, so an older score may no longer describe where a model stands.

### When an off-the-shelf model is not enough

A pre-trained model encodes one general notion of what counts as similar, but "similar" depends on the task. Picture two short product reviews, one praising a laptop's battery life and the other a phone's camera: a sentiment classifier wants both treated as close, since both are positive; a similarity search wants them kept apart, since they describe different products; a question-answering search cares about how well a short query matches a longer passage, not how the reviews compare to each other. One model cannot optimize for all three notions of "close" at once, which is the reason to fine-tune: keep training a general base model on examples that reflect the boundary your application needs.

Fine-tuning needs a base model, labeled examples of what should count as similar for your task, a loss function that turns those labels into a training signal, and a held-out evaluation set to confirm the result improved rather than memorized its training examples. It is worth doing when the off-the-shelf ranking is visibly wrong for your use case and there is enough representative data to train on; too little or unrepresentative data can leave a fine-tuned model worse at generalizing than the version it started from.

## A small version in code

The smallest way to feel the mechanism above is to build a toy version with nothing but the Python standard library: no API key, no machine learning package, no network call. Four short invented sentences get turned into sparse, hand-built vectors and compared with a cosine similarity function written out in full.

```python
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
```

The sentences are picked to make a specific point: two describe the same kind of event in different words, and two happen to share a literal word while describing different events.

```python
sentences = [
    "kettle boiling on stove",
    "water heating in pan",
    "car wouldn't start this morning",
    "jump-started the car afterwards",
]
```

Running the tokenizer and `bag_of_words_vector` over these four sentences builds an 18-word vocabulary and four vectors, each mostly zero, a concrete, hand-built sparse representation:

```text
vocabulary (18 words): ['afterwards', 'boiling', 'car', 'heating', 'in', 'jump', 'kettle', 'morning', 'on', 'pan', 'start', 'started', 'stove', 't', 'the', 'this', 'water', 'wouldn']

bag-of-words vectors:
  kettle boiling on stove        [0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0]
  water heating in pan           [0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0]
  car wouldn't start this morning [0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 1, 0, 1]
  jump-started the car afterwards [1, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0]
```

Comparing every pair with `cosine_similarity` shows the mechanism and its limit in one table:

```text
pairwise cosine similarity (bag-of-words):
  kettle boiling on stove        vs water heating in pan           -> 0.000
  kettle boiling on stove        vs car wouldn't start this morning -> 0.000
  kettle boiling on stove        vs jump-started the car afterwards -> 0.000
  water heating in pan           vs car wouldn't start this morning -> 0.000
  water heating in pan           vs jump-started the car afterwards -> 0.000
  car wouldn't start this morning vs jump-started the car afterwards -> 0.183
```

The first sentence and the second describe the same kind of event, heating a liquid on a kitchen appliance, but they share zero exact words, so bag-of-words scores them 0.000, the same flat score it gives two sentences about an entirely different topic. The third and fourth sentences, which just happen to repeat the literal word "car", score above zero even though nothing requires them to be about a related situation beyond that shared word. Counting shared words is not the same as understanding shared meaning — exactly the gap a trained dense embedding model closes, by placing the kettle sentence near the water sentence despite zero word overlap, because it learned meaning rather than a word count.

The same four sentences can also be packed into a fixed-size vector with a hashing trick: hash each word into one of a fixed number of slots and increment that slot, avoiding the need to build a vocabulary up front, at the cost of occasional collisions. Running `hash_vector` with 16 slots and `PYTHONHASHSEED=0` set for a reproducible run gives:

```text
hashing-trick vectors (16 slots, no vocabulary built up front):
  kettle boiling on stove        [0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 2, 0, 0, 0, 0]
  water heating in pan           [1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0]
  car wouldn't start this morning [0, 0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 1, 1, 0, 0]
  jump-started the car afterwards [1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 1, 0]

pairwise cosine similarity (hashing trick):
  kettle boiling on stove        vs water heating in pan           -> 0.000
  kettle boiling on stove        vs car wouldn't start this morning -> 0.167
  kettle boiling on stove        vs jump-started the car afterwards -> 0.183
  water heating in pan           vs car wouldn't start this morning -> 0.204
  water heating in pan           vs jump-started the car afterwards -> 0.671
  car wouldn't start this morning vs jump-started the car afterwards -> 0.365
```

The exact slot numbers depend on Python's hash seed; without fixing `PYTHONHASHSEED`, string hashing is salted differently each run, so these numbers will not reproduce unpinned. The pattern to notice instead is that collisions move scores around unpredictably: with only 16 slots for 18 distinct words, at least two words are guaranteed to share a slot, which is why these scores do not match the clean bag-of-words scores above. A real system would use far more than 16 slots to keep collisions rare.

The full code, with tests covering empty vectors, zero-length vectors and identical sentences, runs with `python3 -B toy_embeddings.py` and `python3 -B -m unittest`, with no network access and no dependency beyond the standard library. The tests also check what happens on an empty sentence, confirming both vector builders return an all-zero vector instead of raising on empty input.

## Where it goes wrong

A few failure patterns show up repeatedly once embeddings move from a toy example into a real pipeline.

Mixing embeddings from different sources is the most common one. A vector from one model, or the same model at a different output size, lives in its own geometry; comparing it against a vector from a different model or setting produces a number that looks like a similarity score but means nothing, since the two were never trained to share a coordinate system.

Feeding a whole long document into a model without regard for its context limit is another. Every model caps how many tokens it will read, and input past that cap is silently truncated, so only the part that fits actually gets embedded while the rest is dropped with no error. Production pipelines handle this by chunking a long document into smaller pieces before embedding, rather than feeding the whole thing in at once.

Trusting a single average benchmark score is another. An average rolled up over many different task types can look strong overall while the model is weak at the one task type an application actually runs, such as retrieval, because strength elsewhere in the average can mask that weakness.

Skipping normalization before using a raw dot product is a quiet bug: unnormalized vectors make a dot product reflect both direction and magnitude, which can rank results differently from true cosine similarity with no visible error, just a worse ranking.

Expecting dense search alone to cover every query is a design mistake rather than a bug. Part numbers, exact names and literal strings are often served worse by a meaning-based model than by a plain exact match, which is why hybrid search keeps showing up in production rather than staying a research curiosity.

Treating a bigger vector as automatically better ignores the cost side of the tradeoff: past a point, extra dimensions add storage and comparison cost without a matching gain in quality. And fine-tuning on too little or unrepresentative data can leave a model worse at generalizing than the general-purpose model it started from.

## Check yourself

1. Why does an embedding vector always come out the same length regardless of how long the input text was?
2. What is the practical difference between cosine similarity and dot product, and when do they give the same ranking?
3. Why might a search system run a sparse, exact-match method alongside a dense embedding model instead of relying on the embedding model alone?
4. If a system shrinks its embeddings to fewer dimensions, what is it trading away, and why does that tradeoff exist?
5. Why can an embedding produced by one model not be safely compared against an embedding produced by a different model, or the same model with different settings?
6. A model has a strong average benchmark score. What does that average not tell you about how it will perform on your own task?
7. What is the core reason to fine-tune an embedding model instead of using one off the shelf, and what does fine-tuning require to do well?
8. In the toy example, why do two sentences describing the same kind of event ("kettle boiling on stove" and "water heating in pan") score a flat 0.000 against each other under bag-of-words?

<details>
<summary>Answers</summary>

1. The model is built to pool or summarize whatever it reads into a fixed-size output, which is what lets a short query and a long document end up comparable in the same space.
2. Cosine similarity divides out vector length and measures only the angle between two vectors; dot product does not divide by length, so it reflects both angle and magnitude unless the vectors were already scaled to length one, in which case the two give the same ranking.
3. A sparse or exact-match method catches literal matches, such as codes or names, that a model tuned for meaning-level similarity can rank poorly; running both together catches more of what either one misses alone.
4. It trades some retrieval accuracy for lower storage and faster comparisons, because the cost of storing and comparing a vector scales with how many numbers it holds.
5. Each model's training defines its own geometry; distance and angle are only meaningful between vectors produced inside the same geometry, not across different models or settings.
6. It does not tell you how the model performs on your specific task type, language or data; a strong average can come from strength in other task types masking weakness in the one that matters to you.
7. Because what counts as "similar" depends on the task, and one pre-trained model cannot optimize for every notion of similarity at once; doing it well needs a base model, representative labeled examples, a loss function and a held-out evaluation set to confirm it actually helped.
8. Bag-of-words only counts exact shared words, and the two sentences share none, even though they describe the same kind of event; this is precisely the gap a trained dense embedding model is built to close.

</details>

## Sources

1. OpenAI, embeddings guide. https://platform.openai.com/docs/guides/embeddings. Used: current default dimensions (1,536 / 3,072), the "dimensions" parameter for shorter output, and the pages-per-dollar and benchmark score figures for the small and large models. Licence: OpenAI documentation, all rights reserved; figures cited with attribution, no text reproduced beyond short quoted phrases.
2. Cohere, embeddings documentation. https://docs.cohere.com/docs/embeddings. Used: the selectable output dimensions (256 up to 2,048), the int8/uint8/binary compression formats, and the "matryoshka embeddings" name for the truncation training method. Licence: Cohere documentation, all rights reserved.
3. Voyage AI, embeddings documentation. https://docs.voyageai.com/docs/embeddings. Used: the 32,000-token context length and 256 to 2,048 flexible output range on its current model family, its open-weight smallest model, and its 1,000-text batch limit. Licence: Voyage AI documentation, all rights reserved.
4. Reimers, Nils and Gurevych, Iryna, "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks" (2019). https://arxiv.org/abs/1908.10084. Used: the reported computation-time contrast between pairwise comparison with a large language model and comparison using precomputed sentence vectors. Licence: CC BY-SA 4.0; abstract-level only, no text reproduced.
5. Muennighoff, Niklas; Tazi, Nouamane; Magne, Loïc; Reimers, Nils, "MTEB: Massive Text Embedding Benchmark" (2022). https://arxiv.org/abs/2210.07316. Used: the benchmark's scale (8 task types, 58 datasets, 112 languages) and its finding that no single method dominated every task type tested. Licence: arXiv, non-exclusive licence; abstract-level only.
6. Sentence-Transformers, training overview documentation. https://www.sbert.net/docs/sentence_transformer/training_overview.html. Used: the underlying idea that classification, similarity and search tasks each imply a different notion of "similar" for the same pair of texts, reasoning behind the reason to fine-tune. The example used to illustrate this in the lesson above is newly written, not the one in this source. Licence: Apache 2.0 project documentation.
7. Pinecone, hybrid search guide. https://docs.pinecone.io/guides/search/hybrid-search. Used: the framing that reciprocal rank fusion is one specific fusion method for merging ranked lists, not another name for hybrid search generally. Licence: Pinecone documentation, all rights reserved.
