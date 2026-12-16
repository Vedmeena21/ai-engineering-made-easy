# Query refinement

## The idea in a paragraph

A retrieval step only ever finds what the index can match against the words of a query. Most misses are not a missing document, they are a mismatch: the person asking and the document holding the answer describe the same thing in different words, at a different level of detail, or as several facts scattered across several places. Query refinement is a family of techniques that change the query itself before it is ever sent to the index, so it lands closer to where the right documents actually sit in the index's matching space. It runs before retrieval starts, which separates it from reranking or filtering, both of which act on results that already came back. None of these techniques touch the documents or the index; they only touch what gets searched for.

## How it works

Five techniques recur across teaching material, vendor documentation and method papers, and they split into two groups by the failure each one targets.

The first group fixes a vocabulary or specificity mismatch: the question is real and answerable, but phrased in a way the index does not recognise.

- Query rewriting asks a model to restate the query in a form more likely to match the index: resolving a vague pronoun or missing context ("what about pricing" becomes a question about the specific plan under discussion), expanding an abbreviation, or swapping casual phrasing for the vocabulary the documents actually use. In a chat setting this is usually called history-aware or conversational rewriting: folding an earlier turn's context into a short follow-up ("and the enterprise plan?") so it stands alone as a search query. This lesson does not build that case; it only covers rewriting a single, already-complete question.
- HyDE (Hypothetical Document Embeddings) goes further: a model writes a fake answer to the question, and it is that made-up answer, not the question, that gets turned into an embedding and searched. A question is worded differently from its answer, but a made-up answer tends to share wording with a genuine answer-bearing document, even when the made-up answer gets facts wrong.
- Multi-query retrieval, sometimes called RAG-Fusion, generates several alternative phrasings of the same question, searches each one separately, and merges the separate result lists, typically with reciprocal rank fusion: a document's fused score is the sum of 1/(rank + a constant) across every list it appears in. Asking the same question several different ways compensates for any single phrasing missing the mark.
- Step-back prompting asks a model to state a broader, more general version of the question, stepping up one level of abstraction, and uses that broader question (often alongside the original) to pull in surrounding context a narrow query would miss. This one needs a caveat of its own, covered below.

The second group fixes a different failure: one question that actually needs several separate facts, each sitting in a different document.

- Query decomposition splits a compound question into independent sub-questions, retrieves each on its own, and merges (and typically reranks) the results before anything is generated. A single embedding of one compound query cannot sit close to several unrelated documents that each hold one needed fact at the same time. No amount of rewording fixes that. The question has to be split.

All five share one mechanism with a different substitution at the middle step: take the raw query, run it through a model call with a task-specific instruction (rewrite, invent an answer, generate several variants, abstract upward, or split into sub-questions), and search with the model's output instead of the raw query. When that step produces more than one query, as happens with multi-query retrieval, decomposition, and step-back when it runs alongside the original, each query is retrieved separately and the result lists are merged into one ranked set before anything reaches the generation step.

Step-back prompting deserves the separate caveat because its origin is easy to misread. The technique comes from a paper testing whether stepping up to a general principle before answering helps a model reason more accurately, with results reported on STEM questions, general knowledge questions, and tasks needing several reasoning hops, across several large models. That paper does not test retrieval at all. Describing the broader question as an extra retrieval query, searching the index with it alongside or instead of the original, is a later adaptation that shows up across vendor documentation and teaching material, not a result the original paper measured. It is fair to credit the idea to that paper. It is not fair to attribute a retrieval-quality number to it, because the paper never ran that experiment.

A second caveat sits on the gains side. More generated variants are not automatically better: the author of the multi-query method itself reports a case where a generated variant drifted enough from the original question that its results ended up off topic, so an unfiltered merge can trade away some precision for the recall it buys. A reported gain for query decomposition on a multi-hop benchmark (a large relative jump in both a ranking metric and an answer-matching metric, from a pipeline needing no extra training or special indexing) comes from one recent paper and has not been independently repeated in a second benchmark gathered for this lesson, so it is worth treating as a promising single data point rather than a settled number. And a claimed per-technique latency cost of a few hundred milliseconds that turns up in one piece of teaching material is one person's own guess, not a figure measured in any paper gathered for this lesson, which matters because every one of these five techniques spends at least one extra model call before retrieval even starts. That call adds latency and token cost on every single query, and the gain has to be weighed against that cost rather than assumed.

One more framing is worth keeping straight: these five techniques all change the query side of a retrieval pipeline. A separate family of methods improves retrieval from the document side instead, by changing how documents get indexed rather than how the query gets searched. The two halves solve different problems and can be combined; this lesson covers only the query side.

## A small version in code

The code in the `code/` folder needs only what ships with Python, with no API key and no network call. A keyword-overlap counter stands in for a real retriever, and a small scripted function stands in for a model call.

The index is five short entries about plant trouble: four genuine causes and one distractor about a cactus watering schedule that shares no diagnosis vocabulary with the other four.

```python
PLANT_INDEX = {
    "overwatering": {
        "overwatering", "chlorosis", "root", "rot", "waterlogged", "soil",
        "drainage",
    },
    "nitrogen_deficiency": {
        "nitrogen", "nutrient", "deficiency", "pale", "fertilizer",
        "growth", "slow",
    },
    "low_light": {
        "insufficient", "light", "leggy", "stems", "pale",
        "stretching", "window", "shade",
    },
    "pest_damage": {
        "spider", "mites", "aphids", "pest", "damage", "speckled",
        "webbing", "insect",
    },
    "cactus_watering_schedule": {
        # Distractor: real plant-care content, but off-topic for a
        # yellowing-leaves question. Deliberately does not share any of
        # the diagnosis vocabulary the other four entries use.
        "cactus", "watering", "schedule", "succulent", "drought", "soil",
        "weeks",
    },
}
```

Everyday words such as "plant", "leaves" and "yellow" are deliberately left out of the index's vocabulary, because the entries use the technical terms a diagnosis actually uses ("chlorosis", "waterlogged") rather than the plain words a person types into a search box. That gap is exactly what query refinement works around.

Scoring a query against the index counts shared words:

```python
def score_query(query, index):
    """Score every doc in index by keyword overlap with query.

    Returns a dict of doc_id -> overlap count, including zero scores, so
    callers can see exactly how many words matched. Malformed entries
    (value is not a set/list of strings) are skipped rather than crashing.
    """
    query_words = tokenize(query)
    scores = {}
    for doc_id, content in index.items():
        if not isinstance(content, (set, list, tuple)):
            continue
        try:
            doc_words = set(content)
        except TypeError:
            continue
        scores[doc_id] = len(query_words & doc_words)
    return scores
```

The vague query "my plant's leaves are turning yellow, what's wrong" is scored against the index with no refinement at all, and comes back with nothing above zero, because none of its words appear in the index's vocabulary.

A small scripted function stands in for a model call. It is not a model: it is a lookup table keyed on a few trigger words, returning two or three hand-written rewrites that reuse the index's own vocabulary. The point of the demo is the pattern (rewrite, retrieve each separately, fuse), not a real generation step, so this stays a fixed function:

```python
def fake_rewrite_model(query):
    """Stands in for an LLM query-rewriter. Not a real model: a small
    lookup table of hand-written rewrites keyed by a few trigger words
    found in the input query. Returns 2-3 rewritten queries that reuse
    the index's own vocabulary.

    This is the one scripted piece of the whole demo: in a real system an
    LLM call would read the vague query and propose reformulations. Here
    that call is replaced with fixed output so the rest of the pipeline
    (retrieve each, fuse) can be shown without any API dependency.
    """
    words = tokenize(query)
    if not words:
        return []

    if {"yellow", "yellow,", "yellowing"} & words and "leaves" in words:
        return [
            "overwatering root rot waterlogged soil drainage",
            "nitrogen nutrient deficiency pale fertilizer growth",
            "insufficient light leggy pale stems stretching",
        ]

    if {"spots", "speckled", "webbing"} & words:
        return [
            "spider mites aphids pest damage leaves",
            "insect webbing speckled leaves damage",
        ]

    # No matching trigger: nothing to rewrite into, so return no variants.
    return []
```

Each of the three rewrites is scored against the index on its own, producing three separate ranked lists. Those lists are merged with reciprocal rank fusion:

```python
def reciprocal_rank_fusion(ranked_lists, k=1):
    """Merge several ranked lists of doc_ids into one fused ranking.

    Each doc's fused score is the sum of 1/(rank + k) across every list it
    appears in, rank counted from 0. A doc missing from a list simply does
    not get a term added for that list. Returns doc_ids sorted by fused
    score descending.
    """
    fused = defaultdict(float)
    for one_list in ranked_lists:
        for rank, doc_id in enumerate(one_list):
            fused[doc_id] += 1.0 / (rank + k)
    return [doc_id for doc_id, _ in sorted(
        fused.items(), key=lambda pair: pair[1], reverse=True
    )]
```

`multi_query_search` wires the three pieces together: rewrite, score each variant, fuse. If the rewrite model returns nothing (an unrelated query, or an empty one), it falls back to searching the original query alone, so the pipeline never silently returns no result at all.

Running `python3 query_refine.py` prints this:

```text
Query: my plant's leaves are turning yellow, what's wrong

Single-query keyword-overlap scores:
  overwatering: 0
  nitrogen_deficiency: 0
  low_light: 0
  pest_damage: 0
  cactus_watering_schedule: 0
Single-query relevant hits (score > 0): []

Rewritten queries from the scripted fake model:
 - overwatering root rot waterlogged soil drainage
 - nitrogen nutrient deficiency pale fertilizer growth
 - insufficient light leggy pale stems stretching

Fused multi-query ranking (best first):
 - nitrogen_deficiency
 - low_light
 - overwatering
 - cactus_watering_schedule
 - pest_damage

Relevant docs surfaced by fusion: ['nitrogen_deficiency', 'low_light', 'overwatering']
Distractor rank (1 = top): 4 of 5
```

The raw query alone returns no hits at all: every score is zero, because the query's everyday words share nothing with the index's technical vocabulary. The three rewrites, each written in that technical vocabulary, each retrieve something, and fusing the three ranked lists surfaces all three genuinely relevant entries and pushes the distractor down to fourth of five, well below every relevant result. Nothing about the index, the documents, or the scoring function changed between the two runs. Only the query changed, from one vague sentence into three targeted ones, and that alone is the difference between zero hits and three correct ones.

The test file checks the pieces on their own: an empty or unrelated query produces no rewrites and falls back to the original; a malformed index entry is skipped rather than crashing the scorer; a document that appears at a good rank in several of the merged lists outranks one that only appears in a single list. One test runs the exact comparison the demo output shows and asserts that the fused result finds strictly more of the three relevant documents than the raw query did, and that the distractor is never ranked first.

## Where it goes wrong

- Treating step-back prompting's benchmark numbers as retrieval numbers. The paper behind the technique measured reasoning accuracy on STEM, knowledge, and multi-hop tasks. Using the broader question as an extra retrieval query is a later idea borrowed from that paper, not something the paper itself tested, and no retrieval-quality figure should be pinned on it.
- Assuming more generated variants always helps. The method author behind multi-query retrieval reports that a weakly related variant can pull in results that stray off topic, so merging every variant unfiltered can cost precision even while it gains recall. A variant worth searching is one that still resembles the original question's intent.
- Reaching for rewriting, HyDE, or step-back when the real failure is multi-hop coverage. None of those three change how many separate facts a single query can reach at once. Only decomposition splits the question into pieces that can each be retrieved on their own.
- Running every technique on every query without checking the cost. Each one spends at least one extra model call before retrieval even starts. That is latency and token cost on every single request, whether or not the extra call changes the result, and it should be measured against the actual retrieval-quality gain rather than added by default.
- Treating HyDE's fabricated answer as something that needs to be factually correct. It is never shown to anyone; its only job is to steer the search toward documents with similar wording. A fabricated answer that gets a detail wrong can still retrieve the right document, because retrieval depends on word and meaning overlap, not on the fabricated answer being true.
- Confusing a query-side fix with a document-side one. Rewriting, HyDE, multi-query, step-back, and decomposition all change what gets searched for. None of them touch how a document got indexed in the first place. A retrieval problem caused by how documents were chunked or indexed will not go away just because the query got better.
- Expecting a technique here to also decide where to search. None of the five techniques pick a source, a collection, or a tool; they all assume the search target is already fixed. Sending a query to the right index in the first place, or breaking it into sub-queries aimed at different sources, is a separate problem (sometimes called routing or self-querying) that sits outside what this lesson covers.

## Check yourself

1. What is the difference between a pre-retrieval technique like query rewriting and a post-retrieval technique like reranking?
2. In HyDE, what gets embedded and searched: the user's question, or something else? Why does that help?
3. What specific failure mode does multi-query retrieval's own method author report, and what causes it?
4. Why doesn't rewording a single query fix a question that needs facts from several separate documents?
5. Does the step-back prompting paper measure retrieval quality? What should you be careful not to assume from it?
6. Name one cost that every query refinement technique shares, regardless of which one is used.
7. In multi-query retrieval, what typically happens after each reformulated query is searched separately?
8. In the code demo, why does the raw query score zero against every index entry, and what changes that?

<details>
<summary>Answers</summary>

1. A pre-retrieval technique changes the query before it is searched. Reranking reorders or filters results after they come back from the index.
2. A fabricated, model-generated answer gets embedded and searched, not the bare question, because an answer's wording tends to be closer to a real answer document's wording than a question's wording is.
3. A generated variant can drift enough from the original query's meaning that its results end up off topic.
4. One embedding of one query can only sit close to documents about one topic at a time. It cannot simultaneously be close to several unrelated documents holding different needed facts, so the question has to be split rather than reworded.
5. No, it measures reasoning accuracy on STEM, knowledge, and multi-hop tasks. You should not assume it reports any retrieval-quality number; its use in retrieval is a later adaptation, not something the paper tested.
6. Every technique adds at least one extra model call before retrieval starts, which adds latency and token cost that should be weighed against the retrieval-quality gain.
7. The separate ranked result lists are merged into one list, usually with reciprocal rank fusion or a reranker.
8. The index uses technical vocabulary the raw query's everyday words do not share. Rewriting the query into technical vocabulary and retrieving each rewrite separately, then fusing the results, is what surfaces the relevant entries.

</details>

## Sources

1. Gao, Ma, Lin, Callan, "Precise Zero-Shot Dense Retrieval without Relevance Labels" (HyDE paper). arXiv 2212.10496, 2022. https://arxiv.org/abs/2212.10496. Taken: the HyDE name and its generate-then-embed mechanism, and the claim that it outperforms the strongest zero-shot unsupervised dense retriever benchmarked in the paper. Licence: arXiv preprint, read for study only.
2. Rackauckas, "RAG-Fusion: a New Take on Retrieval-Augmented Generation." arXiv 2402.03367, 2024. https://arxiv.org/abs/2402.03367. Taken: the RAG-Fusion name and mechanism, and the author's own reported failure mode of results straying off topic when a generated variant drifts too far from the original query. Licence: arXiv preprint, read for study only.
3. Zheng, Mishra, Chen, Cheng, Chi, Le, Zhou, "Take a Step Back: Evoking Reasoning via Abstraction in Large Language Models." arXiv 2310.06117, ICLR 2024. https://arxiv.org/abs/2310.06117. Taken: the step-back prompting technique itself, and the fact that its benchmarked gains are reasoning-accuracy results, not retrieval results. Licence: arXiv preprint, read for study only.
4. Ammann, Golde, Akbik, "Question Decomposition for Retrieval-Augmented Generation." arXiv 2507.00355, ACL SRW 2025. https://arxiv.org/abs/2507.00355. Taken: the reported gain for an LLM-decompose-and-rerank pipeline on a multi-hop benchmark, flagged in this lesson as a single-source figure not independently repeated elsewhere. Licence: arXiv preprint, read for study only.
5. Kiran Shirol, "Query Transformation for RAG," The AI Atlas. https://kshirol-dev.github.io/learnAI. Taken: the per-technique latency estimate of a few hundred milliseconds, flagged in this lesson as one practitioner's own estimate, not a measured benchmark. Licence: independent personal and educational site, read for study only.
