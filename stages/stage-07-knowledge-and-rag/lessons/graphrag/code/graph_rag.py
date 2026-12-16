"""
A tiny, hand-built stand-in for GraphRAG's local search.

No API key, no real graph library, standard library only. The "graph" below
is written directly, the way an LLM extraction step would have produced it
from a handful of one-line invented facts. The point is to show that a
multi-hop question can be answered by walking edges, when no single fact
(no single sentence, no single retrieved chunk) contains the whole answer.

Invented mini-corpus this graph stands in for:
  1. Aria works at Lumen Labs.
  2. Lumen Labs is located in Port Hollow.
  3. Port Hollow's mayor is Dax Calloway.
  4. Port Hollow and Lumen Labs are partner organisations (a cycle, so a
     traversal that is not careful about revisiting nodes could loop
     forever between the two).
  5. Nera Atlas is a town with no recorded connection to anything else
     in this corpus (a disconnected node).

A plain vector search over the three sentences in the question "who is
the mayor of the city where Aria works?" would retrieve whichever single
sentence sounds closest to the question (probably the Aria one) and stop
there, because no single sentence contains the full chain. Walking the
graph instead follows the chain hop by hop.
"""

from collections import deque

Graph = dict  # node name -> list of (relation, neighbor) edges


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


def demo():
    graph = build_graph()

    print("Question: Who is the mayor of the city where Aria works?")
    print(answer_multihop_question(graph, "Aria", "has_mayor"))
    print()

    print("Question (no path exists): what is Nera Atlas's mayor?")
    print(answer_multihop_question(graph, "Nera Atlas", "has_mayor"))
    print()

    print("Question (unreachable relation from a connected node):")
    print(answer_multihop_question(graph, "Aria", "has_capital"))
    print()

    print("Question (start node not in the graph):")
    print(answer_multihop_question(graph, "Someone Else", "has_mayor"))


if __name__ == "__main__":
    demo()
