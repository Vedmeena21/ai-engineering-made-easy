# Reranking

## The idea in a paragraph

A search step almost never finds the single best answer in one pass. The first pass, usually a vector search or a keyword method, sweeps a large collection quickly, so it scores every document on its own, ahead of time, and only checks a rough summary of it against the query when the query arrives. That speed costs accuracy: the summary throws away detail that only matters once you know what the query asked. Reranking is a second pass over a short list the first pass already produced. It looks at the query and each candidate together, scores that pair directly, and reorders the list so the few items that reach a person or a model's context window actually answer the query, not just the ones that were fast to find. Reranking cannot invent a good document the first pass never retrieved; it can only reorder the candidates it is handed.

## How it works

### Two passes with two different jobs

A retrieval pipeline that uses reranking has a funnel shape: wide and fast first, then narrow and careful second.

The first stage, sometimes called the retriever, has one job: cut a large collection to a manageable shortlist quickly enough for every query, usually with an embedding search or a keyword method such as BM25. Its output, a candidate list typically tens to a few hundred items long, is only as good as the judgment the first stage made before it ever saw the full query.

The second stage, the reranker, takes that candidate list and nothing else; it never sees the rest of the collection. For each candidate it produces a relevance score by looking at the query and that one document together, and sorts the candidates by that score. The score is not an embedding, cannot be stored for reuse, and cannot be compared across a different candidate set or query; it is only meaningful for the specific pair it scored.

### Bi-encoders and cross-encoders

A bi-encoder, the kind behind most first-stage embedding search, passes the query and a document through the model separately, and each comes out as its own fixed-size vector, compared afterward with a cheap operation such as cosine similarity. A document's vector does not depend on the query, so it can be computed once and stored, and at query time the system only has to embed the query and compare it against vectors it already has. That is what makes first-stage search fast enough for millions of documents.

A cross-encoder, the kind a reranker is built on, passes the query and a single document through the model together, as one combined input, and produces one relevance score for that pair directly, with no reusable vector for either side. The model sees both sides in the same pass, so a word in the query can interact with one in the document before any score is produced, something a bi-encoder has already lost, since its vector had to summarize a whole document before it knew what question would be asked. The joint pass sees more detail and scores more accurately per comparison; the separate pass is what makes the fast, large-scale part of the pipeline possible.

That accuracy costs something: a cross-encoder's score cannot be precomputed, so every new query runs through the model again, once per candidate, while a bi-encoder's vectors get reused for every later query. This is why reranking only ever runs over a short candidate list; running a cross-encoder over a whole collection throws away the reason a fast first stage exists. The sentence-transformers project illustrates the gap: clustering 10,000 sentences with a cross-encoder needs roughly 50 million pairwise comparisons, put at around 65 hours in its own documentation, against about 5 seconds for a bi-encoder to embed the same sentences. That figure is one source's own illustration, not an independent benchmark, but the gap, orders of magnitude rather than a small percentage, shows up wherever the two are compared.

A third idea sits between the two. Khattab and Zaharia's 2020 paper on ColBERT describes late interaction: it still encodes the query and document separately, so documents stay precomputable like a bi-encoder's, but delays the comparison to a lightweight step at query time instead of one cosine similarity up front, reported in its abstract as roughly two orders of magnitude faster and four orders of magnitude fewer floating-point operations per query than full cross-encoder encoding, while staying competitive on effectiveness. That is the abstract's own claim, not checked here against the full method.

### Why add a second pass at all

Two problems motivate adding a reranker. One is the information loss already described: a bi-encoder has to compress a document into one vector before it knows what will be asked of it, so detail that matters for a specific query cannot survive.

The other is a tension between recall and what a downstream consumer can use. Retrieving more documents raises the odds the right one is in there, but handed straight to a language model, a longer context does not automatically produce a better answer and can make it worse. Pinecone's learning material names this as a reason to rerank even when the first stage already found the right document in a longer list: retrieve generously for recall, then rerank down to the handful that go into the model's context. Reranking also lets candidates pulled from more than one first-stage method, for example a vector search and a keyword search run side by side, be scored on one shared scale before deciding what survives, a use case named in NVIDIA's developer write-up on retrieval pipelines.

None of this makes more reranked candidates free: cost grows with how many are scored, and reranking fifty to keep three spends the resource the first stage was built to save. No source settles on one correct list size; treat it as a budget to set for a given system.

A cheaper alternative exists for that merging job: rank fusion, combining ranked lists by each item's position rather than running any model over the pairs, far cheaper at some loss of accuracy. The hybrid search lesson (../hybrid-search/README.md) covers rank fusion in depth; reranking and rank fusion sit at different points on the same cost-versus-accuracy line, and a system can pick either, or combine a cheap fusion step with a reranker on top.

### An older, well-known result

Before cross-encoder rerankers were common in RAG pipelines, Nogueira and Cho's 2019 paper "Passage Re-ranking with BERT" showed what a reranking pass built on a large pretrained language model could do for passage retrieval: their method topped the MS MARCO passage retrieval leaderboard at the time, a 27 percent relative improvement in MRR@10 over the prior state of the art. That figure is the paper's abstract-only headline claim, not checked here against the full experimental setup.

### A third family: prompting an LLM to rerank

Bi-encoders, cross-encoders and late interaction all rely on a model trained specifically for this scoring job. A newer, now common approach skips that trained reranker and instead hands a general-purpose language model the query and a sliding window of roughly 10 to 20 candidates at once, asking it to return them in relevance order directly (listwise) or to judge candidates against each other in pairs until an order emerges (pairwise). This trades a small, purpose-built model for a full model call over a whole window of candidates, typically costing more and running slower per window than a dedicated cross-encoder, in exchange for training or hosting no separate reranker. The sources gathered for this lesson do not cover this approach in technical depth, so it is named here only as a third, distinct family with its own cost shape.

## A small version in code

The code in the `code/` folder needs only Python 3, with no API key and no machine learning package. Stage one stands in for a bi-encoder: it scores a document by counting how many distinct query words it contains, never looking at where those words sit.

```python
def first_stage_score(query_tokens, doc_tokens):
    """Independent overlap count: how many distinct query words appear in
    the document, ignoring order and distance."""
    doc_set = set(doc_tokens)
    return sum(1 for t in set(query_tokens) if t in doc_set)
```

Stage two stands in for a cross-encoder: it only runs on the candidates stage one already picked, and it needs the query and one specific document in hand at the same time to compute anything, because it rewards query words that sit close together and keep the query's own order inside that document.

```python
def second_stage_score(query_tokens, doc_tokens):
    """Joint, pair-aware score: only possible with the query and this one
    document held together at the same time. Rewards query words that sit
    close together in the document, and adds a bonus if the query words
    that are present keep the query's own relative order."""
    query_set = set(query_tokens)
    positions = {}
    for idx, tok in enumerate(doc_tokens):
        if tok in query_set and tok not in positions:
            positions[tok] = idx

    score = 0.0
    hit_idx = sorted(positions.values())
    for i in range(len(hit_idx) - 1):
        gap = hit_idx[i + 1] - hit_idx[i]
        if gap <= 3:
            score += 1.0 / gap

    present_in_query_order = [t for t in query_tokens if t in positions]
    present_sorted_by_doc_position = sorted(
        present_in_query_order, key=lambda t: positions[t]
    )
    if len(present_in_query_order) >= 2 and present_in_query_order == present_sorted_by_doc_position:
        score += 0.5

    return score
```

The toy collection holds seven short invented documents about database query latency. Running the demo against the query "reduce database query latency" prints this (a real run of the code, not a constructed example):

```text
Stage 1 (bag-of-words) order:
  doc 1  score=4.00  to reduce database query latency add a composite index on th
  doc 2  score=4.00  database systems are complex and query planning can be trick
  doc 7  score=4.00  database replicas spread read query load across multiple ser
  doc 3  score=2.00  caching frequently read rows in memory can reduce database l

Stage 2 (phrase-proximity) order, same 4 candidates:
  doc 1  score=3.50  to reduce database query latency add a composite index on th
  doc 3  score=1.50  caching frequently read rows in memory can reduce database l
  doc 7  score=1.00  database replicas spread read query load across multiple ser
  doc 2  score=0.50  database systems are complex and query planning can be trick
```

Stage one ties doc 1, doc 2 and doc 7 at a score of 4, since each contains all four query words, and it cannot see past that count. Stage two looks at where the words sit: in doc 1 they sit next to each other in the query's own order, so it scores highest; in doc 2 the same four words are scattered through an unrelated sentence, so stage two drops it from a three-way tie for first down to last. That flip is the point of a second pass: stage one cannot tell a document that contains the right words from one that is actually about the right thing, and stage two can, but only by looking at far fewer documents.

The demo then times both stages, labelled clearly as illustrative only, not a real benchmark, since this is trivial toy work on invented text rather than a trained model:

```text
Timing (illustrative only, NOT a real benchmark - trivial toy
work on invented text, not a real bi-encoder or cross-encoder):
  stage 1 over 2000 docs:        0.00397s
  stage 2 over the 20 candidates: 0.00006s
  stage 2 over all 2000 docs (hypothetical): 0.00421s
```

Stage one runs over all 2,000 invented documents in about 4 milliseconds; stage two, on just the 20 candidates stage one picked, takes a fraction of that. The last line times the same stage-two function over the full 2,000-document collection, landing close to what stage one took, even though stage two does more work per document. The pair-aware pass costs about the same per document whether it sees 20 of them or 2,000, so its total time scales with how many documents it runs over, which is why it only ever runs on the short candidate list, never the whole collection.

## Where it goes wrong

- Expecting a reranker to recover a document the first stage never retrieved. It cannot; it only reorders the candidates it is handed, and a document missing from that list stays missing.
- Treating a cross-encoder's score as if it were an embedding. It cannot be indexed, cached across documents, or compared against a score from a different candidate set or query; it is only meaningful for the one pair it scored.
- Running the reranker over an entire collection instead of a short candidate list, which erases the reason the first stage exists and turns a fast system into a slow one.
- Assuming a bigger candidate list is always safer. It raises the odds the right document is included, but cost grows with list size, and reranking fifty candidates to keep three wastes the resource the first stage was meant to save. Treat list size as a budget to tune, not a fixed constant any source settles on.
- Judging whether a reranker helped by eyeballing a few examples instead of a ranking-quality metric such as MRR or NDCG at a cutoff, measured over many queries with a known correct answer.

## Check yourself

1. What does a first-stage retriever optimize for, and what does a reranker optimize for?
2. What is the key structural difference between a bi-encoder and a cross-encoder?
3. Why can a bi-encoder's document vectors be reused across queries, while a cross-encoder's score cannot?
4. If a cross-encoder is more accurate, why not skip the first stage and use it alone?
5. Could the toy reranker in the code above recover a document the toy first-stage retriever never shortlisted? Why or why not?
6. In the sample run, why does doc 2 drop from a tie for first down to last once stage two runs?
7. Name one reason, beyond raw accuracy, to add a reranker even when the first stage already retrieves the right document somewhere in a longer list.
8. What does ColBERT's late-interaction idea keep from a bi-encoder, and what does it add that a plain bi-encoder lacks?
9. Why is eyeballing a reordered list not enough to tell whether a reranker helped?

<details>
<summary>Answers</summary>

1. Speed over a large collection, scoring candidates independently ahead of time, versus accuracy over a short list, scoring the query and each candidate jointly.
2. A bi-encoder encodes the query and a document separately into two vectors compared afterward. A cross-encoder encodes both together in one pass and outputs a single score, with no reusable vector for either side.
3. A bi-encoder's document vector does not depend on any query, so it can be stored and reused. A cross-encoder's score depends on the specific pair, so it has to be recomputed for every new query.
4. It is orders of magnitude slower per comparison and cannot narrow a large collection down cheaply; it only works once a fast first stage has already cut the field to a short list.
5. No. Stage two only runs on the candidates stage one already selected, so it cannot bring back a document stage one left out.
6. Doc 2 ties for the top stage-one score because it contains all four query words, but those words are scattered through an unrelated sentence. Stage two sees they are far apart and out of order, where stage one could only count that they were present.
7. Answer quality can get worse as more documents fill a model's context window, so retrieving generously for recall and reranking down to a short set protects recall without overloading the context.
8. It keeps documents encoded separately and in advance, so they stay precomputable, and adds a lightweight comparison step at query time instead of one cosine similarity, aiming for cross-encoder-like accuracy at lower cost.
9. A few examples can look better or worse by chance. A metric such as MRR or NDCG at a cutoff, averaged over many queries with a known right answer, is what actually shows whether the reordering helped.

</details>

## Sources

1. sentence-transformers (sbert.net), "Cross-Encoders in Sentence Transformers." https://www.sbert.net/examples/cross_encoder/applications/README.html. Taken: the clustering latency illustration (roughly 50 million pairwise comparisons, about 65 hours for a cross-encoder versus about 5 seconds for a bi-encoder, over 10,000 sentences). Licence: documentation of an Apache-2.0 project; licence of the documentation text itself is unknown, figure restated in new wording.
2. Pinecone Learn series, "Rerankers and Two-Stage Retrieval." https://www.pinecone.io/learn/series/rag/rerankers/. Taken: the recall-versus-context-window tension as a stated reason to rerank even when the first stage already found the right document. Licence: unknown, standard site terms; Pinecone sells a reranking product, so this is a vendor's own framing of the tradeoff, not a neutral benchmark.
3. Nogueira and Cho, "Passage Re-ranking with BERT" (2019, revised 2020). https://arxiv.org/abs/1901.04085. Taken: the named method and its headline result, a 27 percent relative improvement in MRR@10 over the prior state of the art on MS MARCO passage retrieval. Licence: arXiv preprint, standard arXiv non-exclusive licence. Abstract only was read; no mechanism detail beyond the headline claim is attributed to this source.
4. Khattab and Zaharia, "ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT" (SIGIR 2020). https://arxiv.org/abs/2004.12832. Taken: the named late-interaction idea and its headline efficiency claim, roughly two orders of magnitude faster and four orders of magnitude fewer floating-point operations per query than full cross-encoder-style joint encoding. Licence: arXiv preprint, standard arXiv non-exclusive licence. Abstract only was read; no architecture or training detail beyond the headline claim is attributed to this source.
5. NVIDIA Developer Blog, "Enhancing RAG Pipelines with Re-Ranking." https://developer.nvidia.com/blog/enhancing-rag-pipelines-with-re-ranking. Taken: combining candidates from more than one first-stage retrieval method (for example a vector search and a keyword search) into one reranking pass as a named use case. Licence: unknown, standard site terms.
