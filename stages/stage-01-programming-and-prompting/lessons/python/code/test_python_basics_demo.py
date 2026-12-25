import unittest

from python_basics_demo import (
    clean_one,
    clean_records,
    clean_records_buggy,
    mutable_field_default_error,
    parse_priority,
    safe_clean,
    Ticket,
    to_ticket,
)


class TestParsePriority(unittest.TestCase):
    def test_reads_int_like_values(self):
        self.assertEqual(parse_priority(2), 2)
        self.assertEqual(parse_priority("3"), 3)

    def test_rejects_missing_priority(self):
        with self.assertRaises(ValueError):
            parse_priority(None)

    def test_rejects_malformed_priority(self):
        with self.assertRaises(ValueError):
            parse_priority("low")


class TestCleanOne(unittest.TestCase):
    def test_cleans_a_good_record(self):
        record = clean_one({"id": 1, "subject": "x", "priority": 2})
        self.assertEqual(record, {"id": 1, "subject": "x", "priority": 2})

    def test_defaults_missing_subject_to_empty_string(self):
        record = clean_one({"id": 1, "priority": 2})
        self.assertEqual(record["subject"], "")

    def test_raises_on_missing_id(self):
        with self.assertRaises(ValueError):
            clean_one({"priority": 2})

    def test_raises_on_bad_priority(self):
        with self.assertRaises(ValueError):
            clean_one({"id": 1, "priority": "low"})


class TestSafeClean(unittest.TestCase):
    def test_returns_record_for_good_input(self):
        self.assertIsNotNone(safe_clean({"id": 1, "priority": 1}))

    def test_returns_none_for_bad_input(self):
        self.assertIsNone(safe_clean({"priority": 1}))
        self.assertIsNone(safe_clean({"id": 1, "priority": "low"}))


class TestComprehensionSkipsOneBadRecord(unittest.TestCase):
    def test_one_bad_record_does_not_stop_the_batch(self):
        raw = [
            {"id": 1, "priority": 1},
            {"id": 2, "priority": "bad"},
            {"id": 3, "priority": 3},
        ]
        cleaned = [
            record
            for record in (safe_clean(r) for r in raw)
            if record is not None
        ]
        self.assertEqual([r["id"] for r in cleaned], [1, 3])


class TestMutableDefaultBug(unittest.TestCase):
    def test_buggy_version_leaks_seen_ids_across_calls(self):
        batch_a = [{"id": 1, "priority": 1}]
        batch_b = [{"id": 2, "priority": 1}]

        first = clean_records_buggy(batch_a)
        second = clean_records_buggy(batch_b)
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 1)

        # same id as the first call, with no seen= passed again:
        # the shared default list still remembers it from call one.
        repeat = clean_records_buggy(batch_a)
        self.assertEqual(len(repeat), 0)

    def test_fixed_version_does_not_leak_across_calls(self):
        batch_a = [{"id": 1, "priority": 1}]

        first = clean_records(batch_a)
        self.assertEqual(len(first), 1)

        repeat = clean_records(batch_a)
        self.assertEqual(len(repeat), 1)

    def test_fixed_version_still_dedupes_within_one_call(self):
        batch = [{"id": 1, "priority": 1}, {"id": 1, "priority": 2}]
        cleaned = clean_records(batch)
        self.assertEqual(len(cleaned), 1)

    def test_explicit_seen_list_is_respected_by_fixed_version(self):
        seen = [1]
        batch = [{"id": 1, "priority": 1}, {"id": 2, "priority": 1}]
        cleaned = clean_records(batch, seen=seen)
        self.assertEqual([r["id"] for r in cleaned], [2])


class TestTicketDataclass(unittest.TestCase):
    def test_to_ticket_builds_from_clean_record(self):
        ticket = to_ticket(clean_one({"id": 5, "subject": "slow", "priority": "2"}))
        self.assertEqual(ticket, Ticket(id=5, priority=2, note="slow"))

    def test_tags_are_not_shared_between_tickets(self):
        a, b = Ticket(1, 1), Ticket(2, 1)
        a.tags.append("urgent")
        self.assertEqual(b.tags, [])


class TestMutableFieldDefaultError(unittest.TestCase):
    def test_literal_list_default_is_rejected(self):
        message = mutable_field_default_error()
        self.assertIn("mutable default", message)
        self.assertIn("default_factory", message)


if __name__ == "__main__":
    unittest.main()
