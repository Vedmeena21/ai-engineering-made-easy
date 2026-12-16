# GraphRAG

## The idea in a paragraph

Plain RAG splits documents into chunks, turns each chunk into a vector, and at query time pulls back the chunks whose vectors sit closest to the question. That works when one chunk already contains the answer. It falls apart on a question whose answer is spread across several documents, or one that needs several hops to reach ("what did the company founded by this person's former employer later acquire?"). GraphRAG adds an extra pass before any question is asked: an LLM reads the chunks and pulls out named entities and how pairs of them relate, those become nodes and edges in a knowledge graph, the graph gets grouped into clusters of densely connected entities, and each cluster gets a written summary. A question can then be answered by walking the graph outward from a named entity, or by combining the pre-written cluster summaries, instead of asking chunk-level similarity search to notice connections it was never built to find.

## How it works

Indexing starts the same way plain RAG does: the source documents get split into chunks, because an extraction call needs a bounded amount of text to work with. Chunk size is a real choice here, not a detail to skip past. Smaller chunks give the extraction step less text per call, so it tends to find more distinct entities and relationships; larger chunks are cheaper per token but extraction quality drops because more gets missed in a single pass.

Inside each chunk, an LLM is asked to name the entities (people, organisations, places, concepts, events) and state how pairs of them relate: "works at", "located in", "acquired". That step turns loose prose into structured, connectable facts. Every extracted entity becomes a node, every extracted relationship becomes an edge, and descriptions get merged where the same entity shows up in more than one chunk.

The same real entity is often spelled or phrased differently across chunks: a person's full name in one sentence, then just a nickname or a pronoun reference two paragraphs later. Left alone, these end up as separate nodes, and a traversal that should pass through one entity instead dead-ends at a barely-connected duplicate. Entity resolution merges those near-duplicate mentions so the graph has one node per real-world thing rather than one node per mention. Skipping this step is a common way an otherwise correct traversal fails for a reason that looks like a bug but is really upstream, at extraction.

Once the graph exists, a clustering step groups it into communities: sets of entities that connect to each other more densely than they connect to the rest of the graph. The algorithm named in the method behind GraphRAG is the Leiden algorithm (a way of detecting these dense clusters in a graph, run here so that closely related entities land in the same group). It runs recursively, so a tight cluster of closely related entities sits inside a larger, looser one, which sits inside a larger one again. This exists for the same reason a flat pile of ungrouped chunks is unsearchable: a huge graph with no structure on top of it still needs some way to decide which part of it is relevant to a broad question.

Each cluster, at each level of that hierarchy, gets an LLM-written summary of what it is about, generated once while indexing rather than at question time. Those summaries are what a corpus-wide question actually gets answered from. In the paper behind the method, a summary built from the top level of this hierarchy used about 97 percent fewer tokens than summarising the source text directly, and still scored a little higher than a plain RAG baseline on how complete and how varied the resulting answers were (Edge et al., arXiv:2404.16130).

Two retrieval modes sit on top of that index. Global search answers a question with no single anchor, such as asking what the recurring topics across an entire folder of reports are, by splitting the community summaries into batches, asking the question against each batch independently (a map step), then combining the partial answers into one (a reduce step). It is map-reduce run over pre-written summaries instead of raw chunks, and it is the part of GraphRAG that can answer a question with no matching passage anywhere in the source text. Local search answers a question anchored to a specific named thing ("what does this entity do?") by finding the matching node and walking outward along its edges, optionally pulling in the original chunks too. This is closer to what chunk-based retrieval does, except the neighbourhood searched is defined by graph edges instead of embedding distance. Microsoft's own documentation also names a third mode, DRIFT search, that starts from a community summary for a broad first answer, then runs local search on the entities that answer touched, and combines the two; it exists because many real questions are partly broad and partly specific, and committing to only one of the two plain modes misses whichever half the question needed.

Global search cost scales with the size of the corpus, since every relevant community summary at the chosen level gets its own call during the map step. Local search stays cheap because it only ever walks one neighbourhood, bounded by how connected that one entity is. Building the graph in the first place is the expensive part: every chunk needs an extraction call, every entity or relationship can need its own summarisation call on top of that, and clustering plus cluster summarisation run after that again. One published account of running this pipeline on about 2,000 news articles reported roughly 13,000 entities and 16,000 relationships extracted, taking about 35 minutes and roughly 30 dollars of LLM calls on GPT-4o, and separately noted that summarising the elements of a graph that size alone could mean upward of 29,000 individual LLM calls (Bratanič, Neo4j developer blog, 2024-07-09). That cost is worth paying when questions are regularly about the whole corpus rather than one document, when they regularly need several hops or combining several entities' relationships, or when the same index will answer many such questions, spreading the one-time build cost over many queries. It is not worth paying when most real questions are single-hop lookups a plain chunk search already answers, when the corpus is small enough that a plain index is already cheap to rebuild, or when the corpus changes often: nothing in the method points to an efficient way to update the graph and its summaries incrementally, so a change to the source documents looks like redoing extraction, resolution, clustering and summarisation again, which is a heavier update than re-embedding the changed chunks in plain RAG.

Whether the extra build cost pays off is not a settled question in GraphRAG's favour across every question type, and it is worth stating plainly rather than picking a side. The paper behind the method reports comprehensiveness win rates of 72 to 83 percent for global search over a baseline RAG system on the corpus-wide "sensemaking" questions its own evaluation was built around (Edge et al., arXiv:2404.16130). A later, independent evaluation not affiliated with that paper ran a separate controlled comparison across question answering and summarisation, and narrowed the claim rather than overturning it: GraphRAG does better specifically on multi-hop, reasoning-heavy and synthesis questions, and on comparison and temporal question types, but plain vector RAG performs better on single-hop questions that need fine-grained detail, and on detail-oriented queries generally (Han et al., arXiv:2502.11371v2, dated 2025-10-17). Neither result cancels the other out; they were measured on different question shapes. The fair summary is that GraphRAG is a trade, not a universal upgrade: it wins on one class of question and loses on another, and which one matters more depends on what the people asking questions of a given corpus actually ask.

That same independent evaluation also reported a concrete limitation in the extraction step itself, worth stating without softening: on the HotpotQA dataset they tested, only around 65.8 percent of the entities that actually appeared in correct answers were present in the knowledge graph their pipeline had built. Roughly a third of the entities a correct answer needed were never captured by extraction in the first place. That is a limitation of building the graph, not a tuning problem with the search step on top of it, and it means a traversal can fail even when the traversal logic is entirely correct, because the node it needed to hop to was never created. This single finding comes from one paper's evaluation on one dataset, so it may not generalise to other extraction prompts, models or corpora, but it is a documented and recent result, not an isolated anecdote, and it is a reasonable thing to check directly on a graph before trusting it: pick a set of questions with known answers, and measure what fraction of the expected answer entities actually show up as nodes.

A smaller note on currency, separate from any of the disputed numbers above: the original GraphRAG project's own maintainers describe it as largely in maintenance mode and not accepting new features, reasoning that frontier models have changed substantially since the project's release in July 2024 (microsoft/graphrag GitHub README, accessed 2026-12-16). That does not contradict anything about the technique; it is a note about which codebase is actively evolving, which matters when choosing what to build on top of.

## A small version in code

The code below needs nothing but the standard library: no API key, no graph package, no network call. It builds a graph by hand, the way an LLM extraction step would have produced it from five one-line invented facts, and answers a multi-hop question by walking edges outward from a named entity. This is a stand-in for the local search half of GraphRAG only. Building the graph automatically from text, entity resolution, clustering and global search are all left out; the point here is to make the traversal idea itself traceable by hand.

The graph is a plain dict of lists of `(relation, neighbor)` pairs:

```python
def build_graph():
    """Return the hand-built knowledge graph for this worked example."""
    return {
        "Aria": [("works_at", "Lumen Labs")],
        "Lumen Labs": [
            ("located_in", "Port Hollow"),
            ("partners_with", "Port Hollow"),
        ],
        "Port Hollow": [
            ("has_mayor", "Dax Calloway"),
            ("partners_with", "Lumen Labs"),  # cycle: Lumen Labs <-> Port Hollow
        ],
        "Dax Calloway": [],
        "Nera Atlas": [],  # disconnected: no edges in or out
    }
```

Besides the three-hop chain from Aria to the mayor, the graph has a cycle (Lumen Labs and Port Hollow each name the other with a `partners_with` edge) and a disconnected node (`Nera Atlas`, with no edges at all), so the walk has to handle both without looping forever or crashing.

The walk itself is a breadth-first search that stops as soon as it finds an edge with the wanted relation name, and keeps a visited set so the cycle cannot make it loop:

```python
def bfs_find_relation(graph: Graph, start: str, target_relation: str):
    """
    Breadth-first walk outward from `start`, following edges, until an
    edge labelled `target_relation` is found.

    Returns the list of hops taken, as (node, relation, neighbor) tuples,
    ending in the edge that matched. Returns None if `start` is not in
    the graph, if `start` has no path to any edge of that relation, or
    if the relation is never found (frontier exhausted).

    A visited set keeps this safe on graphs with cycles: a node already
    expanded is never re-queued, so a cycle (Lumen Labs <-> Port Hollow
    above) cannot make this loop forever.
    """
    if start not in graph:
        return None

    frontier = deque([(start, [])])
    visited = {start}

    while frontier:
        node, path_so_far = frontier.popleft()
        for relation, neighbor in graph.get(node, []):
            hop = (node, relation, neighbor)
            new_path = path_so_far + [hop]
            if relation == target_relation:
                return new_path
            if neighbor not in visited:
                visited.add(neighbor)
                frontier.append((neighbor, new_path))

    return None
```

A thin wrapper turns a found path into a one-line answer, or says plainly that no path exists, which is the behaviour a system should have whenever the question names something the graph never captured:

```python
def answer_multihop_question(graph: Graph, start: str, target_relation: str) -> str:
    """
    Turn a found path into a one-line answer, or say plainly that no path
    was found. This is the "local search" half of GraphRAG: start from a
    named entity, walk edges, report what was reached.
    """
    path = bfs_find_relation(graph, start, target_relation)
    if path is None:
        return f"No path found from '{start}' to a '{target_relation}' edge."

    final_answer = path[-1][2]
    chain = ", ".join(f"{a} --{r}--> {b}" for a, r, b in path)
    return f"{final_answer} (path: {chain})"
```

Running the demo prints four questions and their answers. This is the actual output from running it:

```
Question: Who is the mayor of the city where Aria works?
Dax Calloway (path: Aria --works_at--> Lumen Labs, Lumen Labs --located_in--> Port Hollow, Port Hollow --has_mayor--> Dax Calloway)

Question (no path exists): what is Nera Atlas's mayor?
No path found from 'Nera Atlas' to a 'has_mayor' edge.

Question (unreachable relation from a connected node):
No path found from 'Aria' to a 'has_capital' edge.

Question (start node not in the graph):
No path found from 'Someone Else' to a 'has_mayor' edge.
```

No single one of the five invented facts answers "who is the mayor of the city where Aria works?". A chunk-level similarity search over those five one-line facts would most likely retrieve the sentence about Aria, since it sounds closest to the question's wording, and stop there without the answer. The graph walk instead starts at the entity the question names and follows edges until it reaches one labelled `has_mayor`, regardless of how the wording along the way compares to the original question. That is the core difference local search is built on: a traversal step does not need the next fact in the chain to resemble the question text, only to be reachable by an edge from the fact before it.

The accompanying test file covers the cycle and the disconnected node directly: a search starting from `Lumen Labs` still reaches the mayor through `Port Hollow` despite the two nodes pointing at each other, and a search starting from `Nera Atlas` or from a name not in the graph at all returns `None` rather than raising an error. Every test passes against this code.

## Where it goes wrong

- Treating GraphRAG as a strict upgrade over plain RAG. The disputed finding above is the central point here: it is ahead on multi-hop, synthesis and comparison questions, and behind on single-hop, detail-level ones. Picking one over the other without knowing which question shape dominates in practice is a guess, not a decision.
- Skipping entity resolution. Left unmerged, near-duplicate mentions of the same entity fragment the graph, and a traversal that should pass through one node instead dead-ends at a different, barely-connected node for what is really the same thing. The failure looks like a bug in the traversal code when the real cause sits upstream, at extraction.
- Trusting the graph as complete. A built graph can be missing a meaningful share of the entities a correct answer actually needs, as the 65.8 percent figure above shows on one dataset. Checking what fraction of expected answer entities actually appear as nodes, on a sample of questions with known answers, catches this before it shows up as a confusing wrong answer later.
- Picking chunk size without testing it on the corpus at hand. Smaller chunks tend to raise extraction recall at the cost of more calls; larger chunks are cheaper but miss more. Treating this as a minor setting rather than something to compare directly on real documents is a common way to end up with a disappointing graph.
- Forgetting that global search cost grows with corpus size, not with how hard the question is. A short, simple corpus-wide question still triggers a map step over every relevant community summary at the chosen level, so cost tracks the index, not the query.
- Comparing two systems' answers with an LLM acting as judge without checking for order bias. One evaluation found that simply swapping which system's answer the judge saw first measurably changed which one it preferred, independent of which answer was actually better. A before/after comparison between a plain RAG setup and a GraphRAG one needs to control for the order the judge sees the answers in, or the comparison method itself can decide the result.

## Check yourself

1. What specific kind of question does GraphRAG's extra indexing pass exist to answer, that plain chunk-based retrieval struggles with?
2. Name two of the steps that go into building a GraphRAG index, and say what each one produces.
3. Why does merging near-duplicate entity mentions matter, and what does the graph look like if it is skipped?
4. What is the difference between local search and global search, in what each one starts from and what it costs?
5. According to the independent evaluation named above, on what kind of question does plain RAG still do better than GraphRAG?
6. What did that same evaluation find about how complete the built knowledge graph was, and why does that matter even if the search step on top of it works correctly?
7. In the worked example, why does the cycle between Lumen Labs and Port Hollow not make the search loop forever?
8. Why can't any single one of the five invented facts in the worked example answer the question about Aria's mayor on its own?

## Sources

1. Edge, Trinh, Cheng, Bradley, Chao, Mody, Truitt, Metropolitansky, Ness, Larson, "From Local to Global" (Microsoft Research's GraphRAG method paper), arXiv:2404.16130, submitted 2024-04-24, revised 2025-02-19, https://arxiv.org/abs/2404.16130. Taken: the comprehensiveness win rate of 72 to 83 percent for global search over baseline RAG, the roughly 97 percent token reduction for root-level community summaries, and the Leiden algorithm as the community-detection method. Licence: CC BY 4.0.
2. Han, Ma, Wang, Shomer, Lei, Guo, Hua, Long, Liu, Aggarwal, Tang, "RAG vs. GraphRAG" (a systematic evaluation), arXiv:2502.11371v2, dated 2025-10-17, https://arxiv.org/html/2502.11371v2. Taken: the finding that plain RAG wins on single-hop and detail-oriented questions while GraphRAG wins on multi-hop, reasoning, comparison and temporal questions; the finding that only around 65.8 percent of answer entities existed in the constructed knowledge graph for the HotpotQA dataset tested; and the position-bias finding in LLM-as-judge comparisons. Licence: unknown, standard arXiv terms; check before reuse.
3. Tomaž Bratanič, Neo4j developer blog post on building the method's graph and community summaries with Neo4j and LangChain, dated 2024-07-09, https://neo4j.com/developer-blog/global-graphrag-neo4j-langchain/. Taken: the concrete implementation cost figures (roughly 13,000 entities and 16,000 relationships from 2,000 articles, about 35 minutes and 30 dollars with GPT-4o, and upward of 29,000 possible element-summarisation calls). Licence: unknown; check Neo4j blog terms before reuse.
4. microsoft/graphrag GitHub repository, README file, accessed 2026-12-16, https://github.com/microsoft/graphrag. Taken: the project's own maintenance-mode status note and its stated reasoning. Licence: unknown; check the repository's own LICENSE file before reuse.
5. Microsoft's GraphRAG documentation site, accessed 2026-12-16, https://microsoft.github.io/graphrag/. Taken: the naming of Global Search, Local Search and DRIFT Search as the three retrieval modes. Licence: unknown; check repository licence before reuse.
