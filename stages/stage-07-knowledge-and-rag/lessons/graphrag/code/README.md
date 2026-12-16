# GraphRAG worked example

A small, hand-built stand-in for the "local search" half of GraphRAG.
Standard library only: no API key, no real graph library, no network call.

## What it shows

Plain RAG retrieves whichever single chunk sounds closest to a question's
wording. That works when one chunk contains the whole answer. It breaks on
a multi-hop question, where the answer only exists as a chain across
several separate facts.

This example builds that chain by hand as a dict-of-lists graph:

```
Aria --works_at--> Lumen Labs --located_in--> Port Hollow --has_mayor--> Dax Calloway
```

No single fact answers "who is the mayor of the city where Aria works?".
`bfs_find_relation` walks outward from `Aria`, edge by edge, until it finds
an edge labelled `has_mayor`, and returns the full chain of hops it took to
get there.

The graph also includes:
- a disconnected node (`Nera Atlas`), with no edges in or out, to show a
  traversal that correctly finds nothing instead of guessing, and
- a cycle (`Lumen Labs` and `Port Hollow` each point back at the other via
  `partners_with`), to show the traversal terminates instead of looping
  forever.

## Files

- `graph_rag.py` — the graph, the breadth-first traversal function
  (`bfs_find_relation`), and a small demo (`demo()`) that prints four
  questions and their answers.
- `test_graph_rag.py` — unittest coverage: the multi-hop path is found,
  disconnected nodes return no path, an unreachable relation returns no
  path, an unknown start node returns no path, and the cycle is handled
  without hanging.

## Run it

```
python3 -B graph_rag.py
python3 -B -m unittest test_graph_rag.py -v
```

## What this leaves out

This is a stand-in for local search only. A real GraphRAG system also
needs: building the graph automatically from text with an LLM extraction
step, entity resolution (merging differently-named mentions of the same
real entity), community detection, community summaries, and global search
over those summaries. This example is deliberately too small to need any
of that — it exists to make the traversal idea itself traceable by hand.
