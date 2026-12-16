# Agentic RAG

Assumes you have read [Self-reflection loops](../../../stage-02-basics-of-ai-agents/lessons/self-reflection-loops/README.md), which already covers the generator, the checker, where feedback comes from and the stop rules that end a loop. This lesson does not repeat any of that. It only covers what changes when the thing being judged is a retrieved document instead of a generated answer.

## The idea in a paragraph

Plain retrieval-augmented generation runs once, the same way every time: a query comes in, a fixed number of chunks come back from one knowledge base, and the model writes an answer from whatever it got, whether those chunks helped or not. Agentic RAG puts the retrieval step inside a loop that can make decisions about it: whether to retrieve at all, where from, whether what came back is actually useful, and what to do next if it is not. Retrieval stops being a pipeline stage that always runs once in the same spot, and becomes a call the loop can skip, repeat with a different query, or redirect to a different source.

## How it works

### The parts specific to retrieval

The generator, checker and stop rule are the same three parts covered in self-reflection loops. Retrieval adds two things on top of them, plus one decision that has to happen before either runs.

- **Retrieval decision**: a choice, made before anything is fetched, about whether retrieving will help at all for this query. A query the model can already answer does not need a fetch, and fetching anyway can pull in text that crowds out what the model already knew.
- **Retriever**: fetches candidate chunks from a knowledge base - a vector index, a keyword index, a SQL table, a web search, or several at once. Once there is more than one place to look, something also has to decide which to query; a routing step that picks a source or plans a multi-step query is itself a small agent doing that job. The code below does not build this: it works against one knowledge base only, with no routing and no multi-hop chaining. Adaptive-RAG's classifier is the cited example of what a trained router for that harder problem looks like.
- **Evaluator**: looks at what came back and scores or classifies it, separate from the step that writes the final answer. This is the checker role from the self-reflection lesson, pointed at retrieved documents instead of at a generated answer.
- **Action trigger**: what the evaluator's verdict leads to - accept the chunks, trim them down to the useful parts, rewrite the query and retrieve again from the same source, switch to a different or broader source, or give up on retrieval and answer from the model's own knowledge, flagged as such.

### Why retrieval needs its own decision

A pipeline that always retrieves cannot tell a query that needs outside facts from one the model already knows, so it either pays the retrieval cost every time or never does. Self-RAG trains the generating model to emit a special token for this choice at each step of its own output, with a two-phase setup that also trains a separate critic model (Asai et al., 2023). Adaptive-RAG instead trains a small, separate classifier that looks at a query before generation starts and sends it down one of three paths: skip retrieval, retrieve once, or retrieve several times in a row (Jeong et al., 2024). Neither paper claims the other's mechanism; they agree only that retrieval should depend on something about the query, not run unconditionally.

### The mechanism, step by step

1. Decide whether to retrieve. A query that looks answerable without outside information skips straight to generation.
2. If retrieving, pick a source and fetch candidate chunks.
3. Evaluate the chunks against the query. Corrective RAG (CRAG) does this with a lightweight trained evaluator model that scores each query-document pair and places the result into one of three tiers: Correct (good evidence exists), Incorrect (none of it is usable), or Ambiguous (unclear) (Yan et al., 2024).
4. Act on the tier:
   - **Correct**: keep the useful parts, drop the rest. CRAG calls this decompose-then-recompose - splitting a document into short strips and keeping only the ones the evaluator still rates as relevant.
   - **Incorrect**: treat the retrieval as failed. CRAG's own fallback is a web search for a fresh source; a system without web access could instead rewrite the query against the same index, or widen the search.
   - **Ambiguous**: use whatever filtered material scored as relevant, and also fetch more from elsewhere.
   - A same-source retry built around rewriting the query, rather than switching sources, is the pattern LangGraph's own agentic RAG tutorial uses: grade the documents, and if not relevant, rewrite the question and retrieve again.
5. Generate the answer from whatever context the loop ends up with. A second check can run on the generated answer itself, at which point the self-reflection loop from the earlier lesson takes over.
6. Stop on a satisfied evaluator, a round cap, or a spent budget - the stop rules covered in that lesson, now attached to the retrieval half of the system.

Microsoft's course on building agents describes this shape - propose, call a tool, evaluate, refine - as a maker-checker cycle, one more name for the same pattern.

LangGraph's own docs frame this differently: retrieval there is one tool among several that a general-purpose reasoning loop decides to call, the way a ReAct agent picks any other tool, rather than a dedicated two-step gate-then-judge mechanism. The code below takes the simpler route on purpose - a named `should_retrieve` check followed by a named `judge` check, not a general tool-choosing loop - so a reader who goes on to LangGraph's docs should expect retrieval framed as a tool the agent reaches for, not as these two separate functions.

CRAG's tiers and Adaptive-RAG's classifier answer different questions that are easy to conflate. CRAG decides what to do once documents have already come back weak; Adaptive-RAG decides, before retrieval happens, how much effort a query is worth at all - no retrieval, one pass, or iterative retrieval for a query predicted to need multiple hops. A system does not need both ideas to use either one: a fixed single-pass retriever can still carry a CRAG-style evaluator and fallback, and a complexity router can still hand off to a plain single-shot retriever once it decides one pass is enough.

### Document quality at run time versus chunk quality at index time

Keep two separate questions apart. One is retrieval quality at index time: making the chunks themselves easier to find, for example by writing a short note of surrounding context onto a chunk before it goes into the index. One vendor's reported figures put this at cutting failed top-20 retrievals by about a third on its own, and by around two-thirds combined with a re-ranking step (Anthropic's contextual retrieval write-up, 2024). That is a claim about indexing, not about a decision loop; it matters here because "the retrieved chunk looked irrelevant" can be an indexing problem rather than a reasoning problem. The other question is what the loop does once documents are already in hand: judging them, and deciding whether to act, retry, or go elsewhere. A better index lowers how often the evaluator rejects anything, but it does not remove the need for one, because any single retrieval can still miss even against a well-indexed collection.

### What it costs to add a decision loop

Every added decision point is an added model or classifier call, and every retry pays for another retrieval plus another evaluation. One framing puts it plainly: more steps mean more tokens and more latency per call, and more moving parts mean more ways for the system to disagree with itself or fail outright, so a single-pass pipeline that already clears the accuracy bar should not be replaced just because an agentic version exists (IBM's explainer on agentic RAG). The other sources used here measure accuracy gains, not cost or latency, so treat this claim as resting on one source.

### What is agreed and what is not

Every source used here agrees that a fixed, always-retrieve pipeline cannot adapt to a query that does not need outside facts, or to a retrieval that comes back empty or wrong, and that some decision point has to sit between retrieval and generation for a system to act on that difference.

How that decision gets made is not agreed. Self-RAG bakes it into the generating model's own training through special tokens. CRAG trains a separate small evaluator just for scoring documents. Adaptive-RAG trains yet another separate classifier, for query complexity rather than document quality. LangGraph's and Microsoft's framings use a general-purpose model call as the judge, with no trained component at all. None of the sources used here test these choices against one another, and none address whether a trained evaluator or classifier can show the same leniency a model judge shows when grading its own output, which the self-reflection lesson raises for answer-checking. That is a gap in what is available here, not a settled answer either way.

## A small version in code

The code lives in `code/agentic_rag.py`. It uses the standard library only, with no network call and no real model: a scripted function stands in for the retrieval decision, another for the judge that grades what came back. Every decision is a readable line of Python, which is why it can be traced by hand, and exactly why it says nothing about how a real model or embedding index would score the same queries.

The knowledge base is six short strings: five plant-care facts and one distractor sentence about a train timetable, so a bad retrieval has somewhere concrete to go wrong.

```python
DOCUMENTS = [
    "Ferns thrive in indirect light and need consistently damp soil to stay healthy.",
    "Succulents store water in their leaves and need very little watering.",
    "Orchids prefer bright indirect light and should dry out slightly between waterings.",
    "Pothos vines tolerate low light and grow well in both soil and water.",
    "Cactus plants need full sun and sandy, well draining soil to avoid root rot.",
    "The 8:15 train to the city centre now departs from platform two on weekdays.",
]
```

The retrieval decision checks whether the query names a plant topic at all, before anything is fetched:

```python
def should_retrieve(query):
    """Scripted model: retrieve only if the query names a plant topic."""
    return bool(set(tokenize(query)) & PLANT_TRIGGERS)
```

The toy retriever scores every document by keyword overlap with the query and returns the top two. The judge then counts how many of the query's content words show up anywhere in what came back:

```python
def judge(query_words, docs):
    """Scripted judge: fraction of query words found in the retrieved text."""
    if not query_words:
        return 0.0
    combined = set()
    for doc in docs:
        combined |= set(tokenize(doc))
    matched = sum(1 for word in query_words if word in combined)
    return matched / len(query_words)
```

If that fraction falls at or below a fixed threshold, the loop rewrites the query exactly once, by dropping the first word that matches nothing anywhere in the knowledge base, and retries retrieval exactly once before giving up:

```python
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
```

This is the full loop that ties the decision, the fetch, the judgment and the one retry together:

```python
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
```

Running `python3 -B agentic_rag.py` prints this, from four queries chosen to hit each path through the loop:

```text
Query: How much light do ferns need for healthy growth?
  confidence: high | retried: False
  answer: Ferns thrive in indirect light and need consistently damp soil to stay healthy. Succulents store water in their leaves and need very little watering.

Query: What hydration routine helps ferns stay healthy?
  confidence: high | retried: True
  answer: Ferns thrive in indirect light and need consistently damp soil to stay healthy.

Query: What hydration routine and feeding schedule helps ferns?
  confidence: low | retried: True
  answer: Low confidence: Ferns thrive in indirect light and need consistently damp soil to stay healthy.

Query: What time does the train leave?
  confidence: skipped | retried: False
  answer: I don't have information on that.
```

The first query shares enough words with the fern document on the first try, so it answers with no retry. The second query uses "hydration," which matches nothing in the knowledge base, so the first retrieval scores low; dropping that word and retrying finds the fern document and answers with high confidence. The third query drops two words nothing matches ("hydration" and "feeding"), and even after the one allowed retry the score stays at or below the threshold, so the loop answers from what it has, marked low confidence, rather than retrying again. The fourth query never mentions a plant, so the retrieval decision skips the fetch entirely. All four paths - accept, retry and succeed, retry and still fall back, skip outright - show up in this one run.

## Where it goes wrong

- Treating "a grading step was added" as proof the system is now more accurate. The evaluator can itself be wrong, the same way a self-reflection judge can be lenient, and none of the sources used here report how often their own evaluators mis-score a document.
- Retrying with the same query against the same source after a bad retrieval. A retry only helps if something changes - the query, the source, or both.
- Making the retrieval decision once at the start of a conversation and never revisiting it, which throws away the point Self-RAG and Adaptive-RAG both make: this decision can be made per query, not just once.
- Blaming the loop's reasoning when the real problem is upstream, in how the documents were chunked and indexed. A smarter loop cannot fully make up for a badly indexed knowledge base.
- Adding retrieval-decision machinery to a system whose knowledge base and query mix are narrow enough that a single always-retrieve pass already works well. Every extra decision point is an extra cost and an extra way to fail.

## Check yourself

1. What can a retrieval decision do that a pipeline which always retrieves cannot?
2. Name the three tiers CRAG's evaluator can assign to a retrieved document, and what each one triggers.
3. How does Adaptive-RAG's problem differ from CRAG's, even though both involve a decision about retrieval?
4. Why might a cheap, always-retrieve pipeline sometimes be the better choice over an agentic one?
5. In the code demo, what causes a query to be rewritten, and what happens if the rewritten query still scores low?
6. Why does better chunking or indexing not remove the need for an evaluator at run time?
7. What open question about evaluators, raised for answer-checking in the self-reflection lesson, is left unanswered here?
8. Name two fallbacks a loop could take when retrieved documents score as unusable, besides retrying the same source with the same query.

<details>
<summary>Answers</summary>

1. It lets the system skip retrieval when a query does not need outside facts, and act differently depending on whether a fetch actually returned anything useful, instead of always pulling the same fixed number of chunks regardless of the query.
2. Correct (the evaluator finds at least one document it trusts), Incorrect (every document fails the evaluator's check), and Ambiguous (the score lands in between). Correct keeps and trims the documents; Incorrect falls back to an outside source; Ambiguous does some of both.
3. CRAG decides what to do after documents have already been retrieved and scored. Adaptive-RAG decides, before any retrieval happens, how much retrieval effort a query is worth at all - none, one pass, or several.
4. Every added decision point is an extra model or classifier call, which costs more and adds latency, and every extra moving part is another way the system can fail or disagree with itself. If a single-pass pipeline already meets the accuracy bar, that extra cost buys nothing.
5. The judge counts too few overlapping words between the query and the retrieved text, so the match score falls at or below the threshold. That triggers one query rewrite and one more retrieval attempt. If the retry still scores low, the loop answers from what it has and marks the answer low confidence instead of retrying again.
6. Indexing quality affects how often good documents are available to find at all. The evaluator's job is to judge whatever actually came back for a specific query, which still has to happen even against an excellent index, because any single retrieval can still miss or mismatch.
7. Whether a trained evaluator or classifier used for the retrieval decision is itself prone to the same leniency or blind spots an LLM judge can show when checking its own output. None of the sources used here test this for CRAG's evaluator, Self-RAG's reflection tokens, or Adaptive-RAG's classifier.
8. For example: rewriting or broadening the query against the same source, or switching to a different knowledge source entirely. Answering from the model's own knowledge with a stated low-confidence flag, instead of retrieved evidence, is a third option; a web-search fallback, as CRAG uses, is a fourth.

</details>

## Sources

1. Asai, Wu, Wang, Sil, Hajishirzi, "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection" (arXiv 2310.11511, 2023). https://arxiv.org/abs/2310.11511. Taken: the name, the reflection-token mechanism, and the two-phase critic/generator training. Licence: CC BY 4.0.
2. Yan, Gu, Zhu, Ling, "Corrective Retrieval Augmented Generation" (arXiv 2401.15884, 2024). https://arxiv.org/abs/2401.15884. Taken: the name, the three confidence tiers, decompose-then-recompose, and the web-search fallback. Licence: arXiv non-exclusive distribution licence, not an open licence.
3. Jeong, Baek, Cho, Hwang, Park, "Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity" (arXiv 2403.14403, 2024). https://arxiv.org/abs/2403.14403. Taken: the name and the three-strategy routing by a trained complexity classifier. Licence: CC0 1.0 (public domain).
4. Anthropic, "Introducing Contextual Retrieval" (2024). https://www.anthropic.com/engineering/contextual-retrieval. Taken: the reported reduction in failed top-20 retrievals from contextual chunking and from adding a re-ranking step. Licence: no open licence stated; treated as all rights reserved, figures cited with attribution only.
5. LangChain, Inc., LangGraph docs, "Agentic RAG" tutorial (undated). https://docs.langchain.com/oss/python/langgraph/agentic-rag. Taken: the grade-then-rewrite-and-retry pattern as an alternative to switching sources. Licence: no open licence stated; treated as all rights reserved, no text quoted.
6. IBM Think, "What is agentic RAG?" (undated). https://www.ibm.com/think/topics/agentic-rag. Taken: the cost, latency and reliability tradeoff framing for adding decision points to a RAG pipeline. Licence: no open licence stated; treated as all rights reserved, no text or example quoted.
7. Microsoft, "AI Agents for Beginners," Lesson 5, "Agentic RAG" (undated). https://microsoft.github.io/ai-agents-for-beginners/05-agentic-rag/. Taken: "maker-checker" as a name for the propose-call-evaluate-refine cycle. Licence: open-source course site; licence of this specific page not independently checked, treated as study-only, no worked example reused.
