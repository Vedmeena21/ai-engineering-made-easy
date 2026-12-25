import sqlite3
import unittest

import sql_basics_demo as demo


class SqlBasicsDemoTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        demo.build_schema(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_select_where_order_by(self):
        names = demo.select_where_order_by(self.conn)
        self.assertEqual(names, ["Priya", "Sam"])

    def test_inner_join_drops_unmatched_member(self):
        rows = demo.inner_join(self.conn)
        self.assertEqual(
            rows,
            [
                ("Nora", "Dune"),
                ("Nora", "Foundation"),
                ("Priya", "Neuromancer"),
            ],
        )
        names_in_result = {row[0] for row in rows}
        self.assertNotIn("Sam", names_in_result)

    def test_group_by_and_having(self):
        all_counts, more_than_one = demo.group_by_with_having(self.conn)
        self.assertEqual(all_counts, [(1, "Nora", 2), (2, "Priya", 1)])
        self.assertEqual(more_than_one, [(1, "Nora", 2)])

    def test_group_by_id_keeps_same_named_members_apart(self):
        self.conn.execute("INSERT INTO members VALUES (5, 'Nora')")
        self.conn.execute("INSERT INTO borrowed VALUES (5, 'Emma')")
        all_counts, _ = demo.group_by_with_having(self.conn)
        self.assertEqual(
            all_counts, [(1, "Nora", 2), (2, "Priya", 1), (5, "Nora", 1)]
        )

    def test_left_join_keeps_member_with_no_books(self):
        rows = demo.left_join(self.conn)
        self.assertIn(("Sam", None), rows)
        self.assertEqual(len(rows), 4)

    def test_null_equals_matches_nothing_but_is_null_finds_it(self):
        with_equals, with_is_null = demo.null_lookup(self.conn)
        self.assertEqual(with_equals, [])
        self.assertEqual(with_is_null, [(4,)])

    def test_delete_with_where_removes_one_row(self):
        self.assertEqual(demo.delete_row_count(self.conn, "Dune"), 1)
        left = self.conn.execute("SELECT COUNT(*) FROM borrowed").fetchone()[0]
        self.assertEqual(left, 2)

    def test_delete_without_where_removes_every_row(self):
        self.assertEqual(
            demo.delete_row_count(self.conn, "", use_where=False), 3
        )
        left = self.conn.execute("SELECT COUNT(*) FROM borrowed").fetchone()[0]
        self.assertEqual(left, 0)

    def test_unsafe_lookup_is_broken_by_injection_payload(self):
        payload = "x' OR '1'='1"
        # A name that matches nothing should return zero rows normally.
        self.assertEqual(demo.unsafe_lookup(self.conn, "nobody"), [])
        # But the crafted payload breaks out of the string literal and
        # matches every row instead of none.
        rows = demo.unsafe_lookup(self.conn, payload)
        self.assertEqual(len(rows), 3)

    def test_safe_lookup_resists_the_same_payload(self):
        payload = "x' OR '1'='1"
        rows = demo.safe_lookup(self.conn, payload)
        self.assertEqual(rows, [])

    def test_update_with_where_touches_one_row(self):
        changed = demo.update_row_count(self.conn, 3, "Samira", use_where=True)
        self.assertEqual(changed, 1)
        name = self.conn.execute(
            "SELECT name FROM members WHERE id = 3"
        ).fetchone()[0]
        self.assertEqual(name, "Samira")

    def test_update_without_where_touches_every_row(self):
        changed = demo.update_row_count(
            self.conn, 3, "Everyone", use_where=False
        )
        self.assertEqual(changed, 3)
        names = [
            row[0]
            for row in self.conn.execute("SELECT name FROM members").fetchall()
        ]
        self.assertEqual(names, ["Everyone", "Everyone", "Everyone"])


if __name__ == "__main__":
    unittest.main()
