import unittest

from graph_rag import build_graph, bfs_find_relation, answer_multihop_question


class TestGraphRag(unittest.TestCase):
    def setUp(self):
        self.graph = build_graph()

    def test_multihop_path_found(self):
        path = bfs_find_relation(self.graph, "Aria", "has_mayor")
        self.assertIsNotNone(path)
        self.assertEqual(
            path,
            [
                ("Aria", "works_at", "Lumen Labs"),
                ("Lumen Labs", "located_in", "Port Hollow"),
                ("Port Hollow", "has_mayor", "Dax Calloway"),
            ],
        )

    def test_answer_string_names_final_entity(self):
        answer = answer_multihop_question(self.graph, "Aria", "has_mayor")
        self.assertIn("Dax Calloway", answer)

    def test_disconnected_node_has_no_path(self):
        # Nera Atlas has no edges in or out: nothing is reachable from it.
        path = bfs_find_relation(self.graph, "Nera Atlas", "has_mayor")
        self.assertIsNone(path)

    def test_no_path_found_for_unreachable_relation(self):
        # Aria is connected to the rest of the graph, but no edge
        # anywhere is labelled "has_capital".
        path = bfs_find_relation(self.graph, "Aria", "has_capital")
        self.assertIsNone(path)
        answer = answer_multihop_question(self.graph, "Aria", "has_capital")
        self.assertIn("No path found", answer)

    def test_start_node_not_in_graph(self):
        path = bfs_find_relation(self.graph, "Someone Else", "has_mayor")
        self.assertIsNone(path)

    def test_cycle_does_not_hang_and_still_finds_target(self):
        # Lumen Labs and Port Hollow point at each other via
        # "partners_with", forming a cycle. The walk from Lumen Labs
        # must still terminate and still find has_mayor via Port Hollow,
        # proving the visited set stops infinite looping.
        path = bfs_find_relation(self.graph, "Lumen Labs", "has_mayor")
        self.assertIsNotNone(path)
        self.assertEqual(path[-1], ("Port Hollow", "has_mayor", "Dax Calloway"))

    def test_cycle_edge_itself_is_reachable_as_a_target(self):
        # The cycle edge's own relation can be matched directly without
        # looping, since Lumen Labs has a partners_with edge one hop away.
        path = bfs_find_relation(self.graph, "Lumen Labs", "partners_with")
        self.assertEqual(path, [("Lumen Labs", "partners_with", "Port Hollow")])

    def test_terminal_node_with_no_outgoing_edges(self):
        # Dax Calloway has no outgoing edges; searching from there for
        # anything must return None, not raise.
        path = bfs_find_relation(self.graph, "Dax Calloway", "has_mayor")
        self.assertIsNone(path)


if __name__ == "__main__":
    unittest.main()
