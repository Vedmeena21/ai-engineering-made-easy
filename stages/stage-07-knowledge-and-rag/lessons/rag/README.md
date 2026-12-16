# RAG basics

This is the first lesson in the knowledge and RAG stage. The earlier stages covered an agent's own loop and its memory inside one run. This stage looks at a different problem: facts the model was never trained on, and facts that change after training stops. Retrieval-augmented generation, usually shortened to RAG, is the main technique for handing a model those facts at the moment it needs them. It builds on the agent loop described in [What are AI agents?](../../stage-02-basics-of-ai-agents/lessons/what-are-ai-agents/README.md), since a retrieval step can sit inside that loop as one more tool call, but nothing here assumes you have read a RAG lesson before this one, because none exists yet in this stage.

## The idea in a paragraph

A language model's knowledge stops at the point it was trained, and that training data cannot cover anything specific to one business, one person, or anything that happened after the cutoff date. RAG is a way to hand the model the missing facts at the moment a question comes in, rather than trying to retrain those facts into it. A separate store holds documents outside the model. When a question arrives, a search step pulls out the handful of passages most likely to matter, and those passages get inserted into the prompt next to the question before the model writes anything. The model still does the writing. The search step only decides what it gets to read first.

## How it works

### Why not fine-tune, or just use a longer context window

Three ways exist to get a model working with information it was not trained on, and none of them fully replaces the other two.

Fine-tuning adjusts the model's own weights on new examples. It is slow and costly to redo every time the underlying facts change, so it fits teaching a style or a skill much better than it fits keeping a fact store current. A ticket status or a daily price is a bad fit for fine-tuning, because every update would need a new training run.

Putting the whole knowledge base in the context window removes the need for a separate search step. Anthropic has argued this is a reasonable choice once a knowledge base is small enough, giving a rough threshold of around 200,000 tokens, roughly 500 pages, with prompt caching keeping the repeated cost down. Pinecone, writing about chunking strategy, points the other way, citing outside research on an effect sometimes called "lost in the middle": a model built for long input can still read the middle portion of that input worse than the start or the end, so a focused, correctly chosen chunk can still beat handing over the whole corpus even when the corpus technically fits. These two claims are not strictly opposed. One is about a cost and size threshold, the other about retrieval accuracy even when size is not the limiting factor. Still, they point to different defaults, and nothing read for this lesson settles which one should win in a given case. Treat "it all fits in the context window" and "retrieval is still worth it" as two live positions, not a solved question.

RAG itself leaves the model's weights untouched and instead searches an external, updatable store at the moment of the question, then feeds only the relevant slice into the prompt. It is cheaper to keep current than fine-tuning, because the store gets edited rather than the model retrained, and it scales further than the whole-context approach once the knowledge base stops comfortably fitting in one prompt. It also lets an answer be traced back to a specific passage, which plain generation cannot offer.

### The parts

- A document store. The raw material, kept outside the model in whatever form it already has. It has to stay editable without retraining anything.
- A chunker. Splits long documents into smaller pieces before anything else happens, since search works far better over a handful of right-sized pieces than over one long document.
- An embedding model. Turns a chunk of text into a vector meant to capture its meaning, so two pieces of text that mean similar things end up as nearby vectors even when they share few or no words.
- A keyword or lexical index, often run alongside embeddings. A simpler method that finds exact or near-exact word matches, which catches precise identifiers, such as an error code, that embeddings can miss.
- A vector store, or search index. Where chunk embeddings, and usually the chunk text and some metadata, get kept so they can be searched quickly later instead of being re-embedded on every query.
- A retriever. Given a new query, turns it into a comparable representation and finds the closest-matching chunks in the store, narrowing an entire knowledge base down to the few pieces worth putting in front of the model.
- A reranker, optional and usually a later addition. Takes a larger first batch of candidates and re-scores them with a more careful, more expensive model, keeping only the strongest few.
- A prompt template, or augmentation step. The structured way retrieved text and the original question get combined into one prompt, so the model can tell what is background and what is the actual question.
- The generative model. Produces the final answer using both what it already knows and what it was just handed, turning retrieved fragments into a coherent answer.

### The mechanism, step by step

A RAG system has two phases, and mixing them up is a common source of confusion. One phase happens ahead of time. The other happens for every single question.

Ahead of time, once per document, or whenever documents change:

1. Ingest the raw document and get it into plain text or another workable form.
2. Chunk that text into smaller, roughly self-contained pieces, usually with a little overlap between neighbouring pieces so a sentence that straddles a boundary is not lost entirely from one side.
3. Embed each chunk with an embedding model to get its vector.
4. Store the chunk text, its vector, and useful metadata such as source and date in the vector store or index.

Per question, at answer time:

5. Retrieve by embedding the incoming query the same way, comparing it against the stored vectors, and often running a keyword search in parallel, then pulling back the top handful of matching chunks. A reranking pass, when used, happens here, after the first retrieval and before the final selection.
6. Augment the prompt by inserting the retrieved chunk text into a template together with the original question, so the model sees both at once.
7. Generate an answer conditioned on that combined prompt.

Some setups add a periodic refresh outside this loop, re-ingesting and re-embedding updated or new documents so the store does not go stale. This is really steps one through four repeated, not a new mechanism.

## A small version in code

The file below is stdlib Python only. No API key, no network call, no library beyond `math` and `re`. The documents are six invented sentences about a fictional community garden: plot assignments, watering days, tool shed access, composting, guests, and the committee. Chunking just splits on sentence punctuation. Embedding is faked but genuinely a vector: a bag-of-words count over the words that appear in the chunks, so cosine similarity between a query and a chunk is a real number, not a scripted one. A plain keyword index runs alongside it, mapping each word to the chunks it appears in.

```python
def chunk_document(text):
    """Split on sentence-end punctuation; the simplest possible chunker."""
    pieces = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in pieces if p.strip()]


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
```

`TinyStore` chunks every document once, builds the shared vocabulary and a vector per chunk, and builds the keyword index. Retrieval runs the vector search first, then appends any chunk the keyword search found that the vector search missed:

```python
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
```

Generation is scripted, not a real model. It looks for key terms in whatever text was retrieved and fills a template:

```python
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
```

Running `python3 rag_basics.py` prints the chunks it built, then three cases. First, a question where vector search alone already finds the right chunk:

```text
--- Good case: retrieval finds the chunk that answers the question ---
Retrieved: ['The tap on the north fence is for hand watering only.', 'Watering is allowed on Tuesday, Thursday, and Saturday mornings before 9am.']
Answer: Based on the retrieved text, watering is allowed on: Tuesday, Thursday, Saturday.
```

Second, a question about a specific identifier, where vector search alone genuinely fails and the keyword index is what saves the answer. A seventh document is added for this case, naming the actual code: "The shed code for this month is zephyr, and members who forget it should check the board near the gate, ask the coordinator, wait until the committee meeting, or try the spare key hidden by the compost bins near the north fence during the busy spring season." That one sentence shares words with several other chunks (coordinator, committee, shed access), which inflates its vector length under bag-of-words counting and lowers its cosine score below a shorter, more generic chunk that only talks about shed codes in the abstract and never says what the code is. With `top_k=1`, vector search alone never returns the chunk containing "zephyr". The keyword index has no notion of vector magnitude, so it still matches "zephyr" by exact word and brings the right chunk back:

```text
--- Exact-term case: keyword matching catches what the toy vector search dilutes away ---
Vector search alone (top_k=1): ['The tool shed code changes every season.']
Vector + keyword (retrieve):   ['The tool shed code changes every season.', 'Ask the garden coordinator for the current code before borrowing a tool.', 'The committee meets on the first Monday of each month to review new membership requests and shed access.', 'The shed code for this month is zephyr, and members who forget it should check the board near the gate, ask the coordinator, wait until the committee meeting, or try the spare key hidden by the compost bins near the north fence during the busy spring season.']
```

Vector search alone, restricted to its single top match, picks "The tool shed code changes every season." — a real chunk about shed codes, but not the one that names the code. The combined `retrieve()` call appends the keyword-only hits after the vector hits, and the chunk containing "zephyr" is among them, pulled in purely because the word "zephyr" is an exact match in the keyword index, regardless of how long or diluted that chunk's vector is.

Third, a case built on purpose to fail. One invented document reads: "Members who sign up for a watering shift and miss it without finding a replacement owe a fee to the garden fund. The fee is $15 and is collected at the next committee meeting." Sentence chunking splits this into two chunks: one names the missed shift, the other names the dollar amount. A question about the fee shares words only with the first chunk:

```text
--- Broken case: the fact is split across a chunk boundary ---
Retrieved (top_k=1): ['Members who sign up for a watering shift and miss it without finding a replacement owe a fee to the garden fund.']
Answer: The retrieved text does not state a dollar amount.
Note: the question shares words with the chunk that names the cause (a missed watering shift), but the chunk that names the dollar amount is a separate sentence with no shared words, so retrieval never reaches it. Sentence chunking cut the amount away from the thing it refers to, and the answer comes back incomplete even though both facts exist in the source document.
```

Both facts exist in the original document. Chunking placed them in two different pieces, and retrieval with `top_k=1` only pulls back one of them, so the answer comes back incomplete even though nothing about the retrieval or generation code is actually broken. Raising `top_k` or widening the chunk would fix this one case, but neither is a general fix, since a larger chunk can dilute a different query, and a higher `top_k` can bury a different answer among distractions.

## Where it goes wrong

Ingest and chunk: a chunk boundary can cut a fact away from the context that makes it meaningful, exactly as the broken case above shows. A number like "the fee is $15" chunked away from the sentence that says what it is a fee for becomes unanswerable on its own, even when retrieval does its job correctly, because the chunk itself lost the information. Chunks that are too small lose context this way. Chunks that are too large dilute the specific match a query is looking for, and cost more to embed and to pass to the model. There is no single correct chunk size. It depends on the content, the embedding model, and how the result gets used.

Embed: embeddings capture meaning but can miss exact matches a user actually needs. A specific code, ID, or technical term can sit semantically close to many other things and fail to stand out in vector space the way it would in a plain text search. This is why keyword matching usually stays paired with embeddings rather than getting replaced by them.

Store and retrieve: retrieval can return chunks that are topically related but not actually useful for the question asked. A chunk can be about the right subject and still not answer the question, so relevance and usefulness are not the same measurement. Retrieving too few chunks starves the model of needed context. Retrieving too many can bury the right chunk among distractions, raise cost and latency, and more context passed in does not reliably mean a better answer: a model given everything can still fail to use the part that matters.

Augment: if retrieved text is not clearly separated from the question, or from any instructions, the model can get confused about what is a fact to use and what is an instruction to follow. Content pulled from an outside document set can itself contain text that reads like an instruction. LangChain's own guide on building RAG warns explicitly that retrieved material "may contain text that resembles" an instruction, and that the usual defenses against this are not reliable on their own against a deliberate attempt to exploit it. Treat anything retrieved from outside the system as data to read, never as something the model should obey.

Generate: the model can still produce an answer that is not actually grounded in what got retrieved, either ignoring the retrieved text or blending it with its own un-sourced assumptions. This is why retrieval quality and generation quality get evaluated separately. A correct retrieval followed by a poorly grounded answer is a different failure from a bad retrieval in the first place.

Staleness: without a refresh step, the external store falls behind the real world the same way a frozen model would, just at the level of documents instead of weights. RAG lowers the cost of staying current. It does not remove the need to actually re-ingest and re-embed when the underlying facts change.

A further note on improving retrieval itself: Anthropic has reported that prepending short, chunk-specific context before embedding and indexing, a technique it calls Contextual Retrieval, measurably cut how often the right chunk was missing from its own top 20 retrieved results, by 35 percent in one set of tests. Combining that with a keyword-matching pass on top cut the same miss rate further, by 49 percent, and adding a reranking step on top of both cut it by 67 percent. These are Anthropic's own reported numbers on its own benchmark, not a general guarantee that would hold for a different knowledge base or a different embedding model, and nothing here claims otherwise.

## Check yourself

1. What problem does RAG solve that fine-tuning does not solve well?
2. Name the two phases of a RAG system and say when each one runs.
3. Why do RAG pipelines often run both an embedding-based search and a plain keyword search, instead of relying on just one?
4. A chunk is retrieved correctly, meaning it genuinely is the relevant passage, but the final answer is still wrong. Is that a retrieval failure or a generation failure?
5. In the broken case above, both facts exist in the source document, yet the answer comes back incomplete. What specifically caused that, and at which step?
6. Is passing more retrieved chunks to the model always better? Why or why not?
7. What does a reranking step add that the first retrieval pass does not already provide?
8. A knowledge base technically fits inside a long context window. Give one reason retrieval might still be worth using anyway, and one reason a different source might disagree.

<details>
<summary>Answers</summary>

1. Keeping answers current with facts that change often, without retraining the model every time something changes.
2. Ingestion, or indexing: chunk, embed, store, done ahead of time and repeated when documents change. Serving: retrieve, augment, generate, done for every question.
3. Embeddings catch meaning-based matches but can miss exact identifiers or technical terms. Keyword search catches those exact matches but misses paraphrases. Each covers the other's blind spot.
4. A generation failure. The right material was found, but the model did not use it correctly to form the answer. This is why retrieval quality and generation quality get evaluated separately.
5. Sentence chunking split the fact across two chunks: one naming the missed watering shift, the other naming the dollar amount. The question shared words only with the first chunk, so retrieval with a small top_k never reached the second one. The failure sits at the chunking step, not at retrieval or generation.
6. No. Beyond some point it adds cost and latency and can bury the useful chunk among distractions, so the right number has to be tested for the specific use case rather than assumed.
7. It re-scores a larger shortlist of candidates with a more careful, costlier model to keep only the strongest few, trading extra compute on a small set for better precision than the fast first pass alone gives.
8. A long-context model can still read material sitting in the middle of a long input worse than material near the start or end, so a focused, relevant chunk can still outperform handing over the whole text even when size is not the limiting factor. A different source treats a long enough context window, under a stated size and cost threshold, as a reasonable substitute for retrieval instead. Neither source resolves this directly against the other.

</details>

## Sources

1. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks" (2020, NeurIPS). https://arxiv.org/abs/2005.11401. Taken: the term "RAG" and its original definition, combining a pre-trained seq2seq model with a dense retrieval index. Licence: arXiv non-exclusive distribution licence; abstract only was read.
2. Anthropic, "Introducing Contextual Retrieval" (2024-09-19). https://www.anthropic.com/news/contextual-retrieval. Taken: the 200,000 token, roughly 500 page, threshold for when a knowledge base might fit directly in a prompt instead of using retrieval, and the reported 35 percent, 49 percent and 67 percent retrieval failure rate reductions from contextual embeddings, contextual embeddings plus keyword matching, and adding reranking. Cited as Anthropic's own reported figures on its own benchmark, not a general result. Licence: no licence stated on the page; treated as all rights reserved.
3. Pinecone, "Chunking Strategies for LLM Applications" (2026-10-22). https://www.pinecone.io/learn/chunking-strategies/. Taken: the "lost in the middle" claim that long-context models can still lose track of information placed mid-context, which Pinecone attributes to a separate paper (arXiv:2307.03172) rather than its own testing. Licence: no licence stated on the page; treated as all rights reserved.
4. LangChain, Inc., "Retrieval Augmented Generation (RAG) with Deep Agents." https://docs.langchain.com/oss/python/deepagents/rag. Taken: the short quoted warning that retrieved material "may contain text that resembles" an instruction, and that the usual defenses are not reliable protection on their own. Licence: no licence stated on the page; quote is under 15 words and attributed.
