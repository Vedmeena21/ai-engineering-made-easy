# Python basics: ticket record cleaning

A small, runnable example for the python-basics lesson. Stdlib only, no API key.

## What it shows

- `clean_one()` turns one raw ticket dict into a clean record, raising
  `ValueError` if the id is missing or the priority can't be read as an int.
- `safe_clean()` wraps that in a `try`/`except` and returns `None` for a bad
  record instead of letting the error escape. A plain comprehension cannot
  catch an exception for a single item on its own, so the catching has to
  live in a helper function the comprehension calls, not inside the
  comprehension's expression itself.
- `main()` builds the cleaned list with exactly that pattern: a comprehension
  over `safe_clean(raw)` results, filtering out the `None`s, then prints each
  kept ticket with an f-string.
- `clean_records_buggy()` / `clean_records()` are a buggy-then-fixed pair for
  the mutable default argument mistake: the buggy version defaults `seen` to
  a literal `[]`, which is created once when the function is defined, so
  later calls that don't pass their own `seen` keep mutating that same list.
  The fixed version defaults `seen` to `None` and creates a fresh list inside
  the function body on every call.
- `main()` first shows the cleaning as a plain `for` loop, then the same thing
  as a comprehension, so the comprehension reads as shorthand for the loop.
- `Ticket` is a `@dataclass` (id, priority, note, and `tags` with
  `field(default_factory=list)`). `to_ticket()` builds one from a clean record.
- `mutable_field_default_error()` tries to define a dataclass field with a
  literal `[]` default, catches the `ValueError` ("mutable default ... is not
  allowed: use default_factory") and returns the message, so the module does
  not crash.

## Run it

```
python3 python_basics_demo.py
```

## Test it

```
python3 -m unittest
```
