# Text splitters (chunking)

## The idea in a paragraph

A retrieval system cannot hand a whole knowledge base to a model on every question. Embedding models and generators work on a bounded span of text, and even within that limit, stuffing a whole document in dilutes whatever single topic a question is asking about. Chunking cuts a long document into smaller pieces before they get embedded and stored, so a later search can return just the pieces that matter for a question. Where the cut lands has an outsized effect on what comes back: cut badly, and a sentence that answers the question ends up split across a boundary, or stranded next to unrelated text. Cut well, and each piece stands on its own as something a search can find and a model can use. One common fix for the stranded-next-to-unrelated-text problem is contextual chunking: attaching a short piece of document-level context, a title or a brief summary, back onto each chunk before it is embedded, so the chunk still makes sense pulled away from its neighbors. There is no single correct way to cut; methods trade off simplicity, structure, and computation, and the right size shifts with the documents and questions involved.

## How it works

### The pieces of the pipeline

A chunking setup has a few moving parts, in order:

- **Splitting rule.** Where a cut goes: after N characters or tokens, at a sentence boundary, at a heading, or where the topic changes.
- **Chunk size.** Too small loses context; too large blends several ideas, weakening the one-topic signal an embedding is meant to capture.
- **Overlap.** A deliberate repeat of text, often ten to twenty percent of chunk size, at the start of the next chunk, so a cut-point idea still appears whole somewhere.
- **Embedding.** Each chunk becomes a vector after chunking, so a bad cut is baked in permanently.
- **Retrieval.** A question is embedded the same way and compared against every stored vector; nothing can be returned that was not captured whole in some chunk.
- **Generation.** Retrieved chunks get pasted into the prompt. Oversized or noisy chunks can bury the one useful sentence, hurting the answer even after retrieval found the right one.

A decision at the first step constrains everything after it: a bad cut means re-chunking, not tweaking a prompt.

### Ways to cut

**Fixed-size splitting** cuts every N characters or tokens, with no regard for word or sentence boundaries. Simple and predictable, at the cost of sometimes slicing through a sentence.

**Recursive splitting** tries a big structural separator first, commonly a paragraph break, falling back to a smaller one (line break, then space, then characters) only on a piece still too large. It keeps paragraphs whole when they fit, making it a common default.

**Sentence-based splitting** splits on sentence punctuation first, then groups whole sentences up to a size limit, never cutting one in half, though a chunk can still mix two unrelated sentences that sit next to each other in the source.

**Heading-based splitting** scans text for a markup token, a Markdown line starting with `#`, an HTML tag, a PDF header, and cuts there instead of at an arbitrary length. It lines up with how the author organized the document, but only if the document actually carries that markup, and sizes can end up wildly uneven: a one-line heading next to ten paragraphs.

**Code-aware splitting** cuts at function or class boundaries found by parsing the code's own syntax, not by scanning for a text pattern. It needs a parser for the language, a different mechanism from heading splitting even though both cut where the source's own structure marks a sensible break.

**Semantic splitting** embeds individual sentences, measures how similar each is to its neighbor, and cuts where that similarity drops sharply, or clusters similar sentences regardless of position. It groups sentences on the same topic even where a fixed-size cut would separate them, at the cost of an embedding call per sentence before a chunk exists, a cost the first study below weighs against the benefit.

Overlap is not a sixth method but a parameter on the first three: the splitter backs up before starting the next chunk so a few words repeat across the boundary.

### What the evidence actually shows

It is tempting to assume a fancier method always wins, and that some chunk size is simply correct. Two single-study results push back on both ideas, each with limits worth keeping attached to the finding rather than repeated as a general law.

Qu, Bao and Tu asked whether semantic chunking is worth its extra computational cost, testing fixed-size chunking against two kinds of semantic chunking (one cutting at sentence-similarity breakpoints, one clustering similar sentences) across retrieval and answer-generation tasks on ten datasets. On realistic datasets, fixed-size chunking matched or beat both semantic methods in most cases; semantic chunking only pulled ahead on datasets built by artificially stitching unrelated documents together to simulate high topic diversity, and the gap elsewhere was small and inconsistent. Their conclusion: embedding every sentence before chunking starts is often not repaid by a reliable gain, and embedding-model quality mattered more than chunking method. Their flagged limitation: no ground-truth chunk-level label existed for a "correct" boundary, so they measured indirectly through whether the right document or evidence got retrieved. That is one evaluation framework on ten datasets, not a settled fact about every system.

Bhat, Rudat, Spiekermann and Flores-Herr asked a narrower question: given fixed-size chunking, is there one size that works best everywhere? They tested 64 to 1024-token chunks with two embedding models (one decoder-based with a long context window, one encoder-based with a shorter one) across six question-answering datasets. On SQuAD, recall at the top result is 64.1 percent at 64-token chunks either way, but the paper disagrees with itself on the direction from there: one part of its results section says recall falls 10 to 15 percent by 512 tokens, another part of the same section says recall at 64 tokens "remains high... increasing marginally with larger chunks." That is an inconsistency in the source itself, left here as exactly that rather than picked one way. On NarrativeQA, where an answer can be scattered, recall rose consistently from 4.2 percent at 64 tokens to 10.7 percent at 1024 tokens; TechQA rose even more sharply, from roughly 16.5 percent at 128 tokens to about 61.3 percent at 512 tokens. The two models disagreed too: the decoder-based one kept improving as chunks grew, the encoder-based one did better with small chunks on some datasets. Their conclusion: there is no single optimal chunk size, it depends on how local or dispersed a dataset's answers are and on model architecture, and some documents in the study were synthetic rather than naturally long, a limitation they flag themselves.

These results are not in conflict. One says a more expensive, embedding-heavy splitter often is not worth it on realistic documents. The other says that even with the simple splitter, chunk size still has to move with the dataset and model, given the swings in TechQA and NarrativeQA above. Read together: start from a cheap baseline, then tune its size against actual data and a retrieval metric, rather than copying a number from somewhere else.

## A small version in code

The code needs only the standard library (`re`, `string`), no tokenizer, no embedding model, no API key.

The invented set is six short documents about a made-up town: a library's hours, a cafe's menu, a bus schedule, a park's rules, a market, and one mixed notice with no heading. Most open with a `## Heading` line.

Three functions cut the same documents three ways. The fixed-size splitter ignores punctuation completely:

```python
def split_fixed_size(text, size=120):
    """Cut every `size` characters, with no regard for words or sentences."""
    text = text.strip()
    if not text:
        return []
    return [text[i:i + size] for i in range(0, len(text), size)]
```

The sentence splitter finds sentence boundaries first, strips a leading heading so it is not counted as a sentence, then packs sentences into a chunk until the next one would push it over the limit:

```python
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
```

The heading splitter cuts wherever a line starts with `##`, keeping the heading attached to the section that follows it:

```python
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
```

There is no embedding model anywhere. A toy stand-in for retrieval scores each chunk by how many of a question's words, lowercased and stripped of punctuation, also appear in it, and returns the chunk with the highest overlap:

```python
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
```

Running `python3 chunking.py` chunks all six documents under each method, then asks three invented questions against all three chunk sets. A real run produces this:

```text
fixed-size chunks:  18
sentence chunks:    12
heading chunks:     6

Q: when does the library close on friday
  [fixed-size] score=4  chunk#1: on Monday through Thursday, and at four on Friday. The library is closed on Sundays all ye...
  [sentence  ] score=4  chunk#0: The Maple Hollow public library opens at nine in the morning on weekdays. It closes at six...
  [heading   ] score=4  chunk#0: ## Maple Hollow library hours The Maple Hollow public library opens at nine in the morning...

Q: how much does a coffee cost at the cafe
  [fixed-size] score=4  chunk#3: ## Hollow Bean cafe menu The Hollow Bean serves a short menu of coffee, tea, and three kin...
  [sentence  ] score=3  chunk#2: The Hollow Bean serves a short menu of coffee, tea, and three kinds of pastry. A regular c...
  [heading   ] score=5  chunk#1: ## Hollow Bean cafe menu The Hollow Bean serves a short menu of coffee, tea, and three kin...

Q: what time does the last bus leave the square
  [fixed-size] score=4  chunk#7: ys. On weekends the same route runs every hour instead. The last bus of the day leaves the...
  [sentence  ] score=4  chunk#5: The last bus of the day leaves the square at eleven at night. Fares are paid in cash or by...
  [heading   ] score=4  chunk#2: ## Maple Hollow bus schedule Bus route seven runs between the library and the town square ...
```

Two things stand out. First, chunk 1 under fixed-size for the first question starts mid-sentence, "on Monday through Thursday", because the 120-character cut landed inside the sentence with no regard for where it began. Chunk 7 for the third question opens on the leftover fragment "ys." from "weekdays" sliced in half. Both still scored well here since the overlapping words survived the cut, but a cut landing one character earlier could have split the useful word away from its sentence.

Second, on the coffee question, the heading method wins outright: 5 against 4 for fixed-size and 3 for sentence splitting. It keeps the entire cafe section, heading and all four sentences, as one chunk, so every relevant word can match somewhere in that piece. The sentence splitter only keeps three of those four sentences, since its 200-character limit cut the document into two pieces and the fourth ended up in the other. That same splitter would be a poor choice on a document with a fifty-paragraph section under one heading, since it would return that whole block as a single chunk.

Running `python3 -m unittest -v` runs 20 tests covering empty documents, a document with no heading, never cutting a sentence in half, and keyword-overlap edge cases such as a tie and an empty chunk list; all 20 pass.

## Where it goes wrong

- Assuming a more sophisticated method always wins. Semantic chunking's advantage showed up mostly on artificially stitched documents, not realistic ones, and the fancier methods cost more in embedding calls before a chunk exists.
- Picking one chunk size once and never revisiting it. A size tuned for one dataset and model can be a poor fit for another.
- Treating overlap as a fix for bad cuts. It repeats a fixed amount of text across a boundary; it does not know where a sentence starts or ends, it only makes survival somewhat more likely.
- Chunking text that did not need it. A short, already self-contained piece, an FAQ answer or a short ticket, gains nothing from being split further, and splitting it can cut a thought in half.
- Blaming the retriever for a problem upstream. It compares vectors correctly even when the chunks being compared are badly formed; the failure is in how the text was cut.
- Assuming heading, code-aware, or semantic splitting needs no size cap. All three are usually combined with a fallback limit, since an oversized section or function can otherwise produce one chunk far bigger than any other.

## Check yourself

1. Why can a RAG system not just embed and search whole documents instead of chunking them?
2. What is the practical difference between fixed-size splitting and recursive splitting?
3. What problem does chunk overlap address, and what does it not fix?
4. According to Qu, Bao and Tu, when did semantic chunking actually outperform fixed-size chunking in their study, and when did it not?
5. According to Bhat et al., is there one chunk size that works best across every dataset they tested? What does the paper itself say about SQuAD's recall as chunk size grows?
6. Why might two embedding models prefer different chunk sizes on the same dataset?
7. What is the difference between heading-based splitting and code-aware splitting, even though both cut at a document's own structure?
8. In the demo's output, why did the heading method score highest on the coffee question, and what would make that same method return an unusually large chunk on a different document?

<details>
<summary>Answers</summary>

1. A whole document's embedding blends every topic it covers, weakening the signal for the one topic a question asks about, even within a bounded context.
2. Fixed-size cuts at a flat count with no regard for structure. Recursive tries a paragraph break first, falling back to smaller separators only on pieces still too large, keeping sentences whole more often.
3. It repeats text across a boundary so an idea on a cut is not entirely lost to one side. It does not guarantee any sentence stays whole, since overlap is a fixed length, not sentence awareness.
4. Mainly on datasets built by stitching unrelated documents together at high topic diversity. On realistic datasets, fixed-size chunking matched or beat it, with small, inconsistent gains elsewhere.
5. No. For SQuAD, the paper disagrees with itself: one part says recall at 64 tokens falls by 10 to 15 percent by 512 tokens, another says it stays high and rises only marginally. NarrativeQA has no such problem; its recall rose consistently, 4.2 percent at 64 tokens to 10.7 percent at 1024 tokens.
6. Models differ in training and context window. One built for long context keeps extracting signal from a bigger chunk; one tuned for exact, local matching loses precision as a chunk grows.
7. Heading-based splitting scans for a markup token, such as a `#` or an HTML tag. Code-aware splitting parses the code's syntax to find a function or class boundary; a text scan cannot find that boundary reliably.
8. It kept the cafe heading and all four sentences together, so every relevant word could match somewhere in that piece, while the sentence splitter had already moved the fourth sentence into a separate chunk. A much longer section under one heading would return that whole block as a single chunk.

</details>

## Sources

1. Qu, Bao and Tu, "Is Semantic Chunking Worth the Computational Cost?" (submitted Oct 2024, accepted NAACL 2025 Findings). https://arxiv.org/abs/2410.13070. Taken: the finding that fixed-size chunking matched or beat semantic chunking on realistic datasets, with semantic chunking's edge confined to artificially stitched documents. Licence: arXiv preprint, author copyright, arXiv non-exclusive licence; study only, not reproduced.
2. Bhat, Rudat, Spiekermann and Flores-Herr, "Rethinking Chunk Size for Long-Document Retrieval: A Multi-Dataset Analysis" (2025). https://arxiv.org/abs/2505.21700. Taken: the recall figures for SQuAD, NarrativeQA, and TechQA across chunk sizes, the finding that optimal chunk size depends on dataset answer locality and embedding model architecture, and the internal inconsistency in the paper's own SQuAD discussion noted above. Licence: arXiv preprint, author copyright, arXiv non-exclusive licence; study only, not reproduced.
