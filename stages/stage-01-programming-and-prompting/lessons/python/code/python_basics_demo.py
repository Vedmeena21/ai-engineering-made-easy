"""
Ticket record cleaning, in plain Python.

Shows four things from the python-basics lesson in one small script:
  1. A list comprehension that skips a bad record, by calling a helper
     function that does the actual try/except (a comprehension cannot
     catch an exception for a single item on its own; if clean_one()
     raised directly inside the comprehension, one bad record would
     stop the whole comprehension, not just get skipped).
  2. f-string output for the kept records.
  3. A small dataclass (Ticket) that holds a cleaned record, plus the
     ValueError Python raises for a mutable [] default on a dataclass field.
  4. A buggy-then-fixed pair showing the mutable default argument
     mistake, using a "seen ids" de-dup list passed as a default.

Stdlib only. No API key needed.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def parse_priority(raw_priority: object) -> int:
    """Read a ticket's priority as an int, or raise ValueError."""
    if raw_priority is None:
        raise ValueError("missing priority")
    return int(raw_priority)


def clean_one(raw: dict) -> dict:
    """Turn one raw ticket dict into a clean record.

    Raises ValueError if the id is missing or priority can't be read
    as an int.
    """
    ticket_id = raw.get("id")
    if ticket_id is None:
        raise ValueError("missing id")
    priority = parse_priority(raw.get("priority"))
    return {"id": ticket_id, "subject": raw.get("subject", ""), "priority": priority}


def safe_clean(raw: dict) -> dict | None:
    """Return a clean record, or None if the raw record is bad.

    The try/except lives here, not inside the comprehension that
    calls this. That is what lets the comprehension in main() skip
    one bad record instead of raising for the whole batch.
    """
    try:
        return clean_one(raw)
    except ValueError as exc:
        print(f"skipped ticket {raw.get('id', '?')}: {exc}")
        return None


# --- dataclass version of a clean record ---

@dataclass
class Ticket:
    """A cleaned ticket. Fields are named and typed; __init__ and __repr__ come free."""

    id: int
    priority: int
    note: str = ""
    tags: list = field(default_factory=list)  # a fresh list for each Ticket


def to_ticket(record: dict) -> Ticket:
    """Build a Ticket from a clean dict record (the subject becomes the note)."""
    return Ticket(id=record["id"], priority=record["priority"], note=record["subject"])


def mutable_field_default_error() -> str:
    """Try to define a dataclass whose field defaults to a literal [].

    Python refuses at class-definition time, the same trap as the mutable
    default argument below. Returns the error message instead of crashing.
    """
    try:
        @dataclass
        class BadTicket:
            id: int
            tags: list = []  # shared by every instance, so dataclass rejects it
    except ValueError as exc:
        return str(exc)
    return "no error"


# --- buggy version: mutable default argument ---

def clean_records_buggy(raw_records: list, seen: list = []) -> list:
    """Clean a batch of records, skipping ids already seen before.

    Bug: `seen` defaults to one list object created once, when this
    function was defined, not a fresh list on every call. A call that
    doesn't pass its own `seen` shares and mutates that same list, so
    ids added by an earlier, unrelated call silently block records in
    a later call.
    """
    cleaned = []
    for raw in raw_records:
        record = safe_clean(raw)
        if record is None:
            continue
        if record["id"] in seen:
            continue
        seen.append(record["id"])
        cleaned.append(record)
    return cleaned


# --- fixed version ---

def clean_records(raw_records: list, seen: list | None = None) -> list:
    """Clean a batch of records, skipping ids already seen before.

    Fixed: `seen` defaults to None, and a fresh list is created inside
    the function body on every call that doesn't pass its own.
    """
    if seen is None:
        seen = []
    cleaned = []
    for raw in raw_records:
        record = safe_clean(raw)
        if record is None:
            continue
        if record["id"] in seen:
            continue
        seen.append(record["id"])
        cleaned.append(record)
    return cleaned


def main() -> None:
    raw_tickets = [
        {"id": 101, "subject": "login fails", "priority": 2},
        {"id": 102, "subject": "typo on homepage", "priority": "low"},
        {"id": 103, "priority": 1},
        {"id": 104, "subject": "slow export", "priority": 3},
    ]

    print("cleaning with a plain for loop:")
    looped = []
    for raw in raw_tickets:
        record = safe_clean(raw)
        if record is not None:
            looped.append(record)
    print(f"  kept {len(looped)} of {len(raw_tickets)}")

    print()
    print("same cleaning as a comprehension (shorthand for the loop above):")
    cleaned = [
        record
        for record in (safe_clean(raw) for raw in raw_tickets)
        if record is not None
    ]
    for ticket in cleaned:
        print(f"  ticket {ticket['id']:>4} | priority {ticket['priority']} | {ticket['subject']}")

    print()
    print("the same records as dataclass Tickets:")
    tickets = [to_ticket(record) for record in cleaned]
    for ticket in tickets:
        print(f"  {ticket}")
    tickets[0].tags.append("urgent")
    print(f"  tags are per ticket: {tickets[0].tags} vs {tickets[1].tags}")
    print(f"  tags = [] on a dataclass field: ValueError: {mutable_field_default_error()}")

    print()
    print("mutable default argument bug:")
    batch_a = [{"id": 1, "subject": "a", "priority": 1}]
    batch_b = [{"id": 2, "subject": "b", "priority": 1}]
    first = clean_records_buggy(batch_a)
    second = clean_records_buggy(batch_b)
    print(f"  buggy: first call kept {len(first)}, second call kept {len(second)}")
    third = clean_records_buggy(batch_a)
    print(f"  buggy: calling with batch_a again keeps {len(third)} (shared seen list blocks it)")

    print()
    print("fixed version, same calls:")
    first_fixed = clean_records(batch_a)
    second_fixed = clean_records(batch_b)
    third_fixed = clean_records(batch_a)
    print(f"  fixed: first call kept {len(first_fixed)}, second call kept {len(second_fixed)}")
    print(f"  fixed: calling with batch_a again keeps {len(third_fixed)} (fresh seen list each call)")


if __name__ == "__main__":
    main()
