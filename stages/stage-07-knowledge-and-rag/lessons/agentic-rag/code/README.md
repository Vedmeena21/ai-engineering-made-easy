# Agentic RAG: a six-document houseplant store

A tiny invented knowledge base: five plant-care facts and one distractor
sentence about a train timetable. A scripted model decides whether a query
is worth retrieving for at all, a keyword-overlap retriever fetches the two
closest documents, and a scripted judge counts how many query words show up
in what came back. Below a fixed ratio, the loop rewrites the query once
(dropping the one word that matches no document anywhere) and retries
retrieval exactly once before answering from whatever it has, flagged as
low confidence.

Standard library only, no API key. The model and the judge are scripted, so
every decision is a readable line of Python.

```
python3 -B agentic_rag.py
python3 -B -m unittest -v
```

The demo has four queries:

| Query | Result |
| --- | --- |
| Light needs for healthy ferns | high confidence on the first try |
| A query with one word ("hydration") nothing matches | low confidence, one retry, retry succeeds |
| A query with two words nothing matches | low confidence, one retry, still low, falls back |
| An unrelated question about a train | retrieval skipped entirely |

The rewrite step only ever drops one word and only ever retries once. A
retry that still scores below the threshold is answered anyway, marked
"Low confidence", rather than retried again. This is a toy keyword
retriever, not a real search; it says nothing about how a real embedding
index or a real model judge would score these same queries.
