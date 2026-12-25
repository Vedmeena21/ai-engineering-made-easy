# SQL basics - code

Stdlib only (Python's `sqlite3`), in-memory database, no API key, no network.

Files:
- `sql_basics_demo.py` - builds a tiny two-table schema (`members`, `borrowed`),
  then shows SELECT/WHERE/ORDER BY, GROUP BY id with COUNT and an ordered
  HAVING, an INNER JOIN next to a LEFT JOIN, NULL handling (`= NULL` versus
  `IS NULL`), an unsafe string-concatenated query broken by an injection payload
  next to a parameterized version that resists the same payload, and
  UPDATE and DELETE row-count comparisons with and without a WHERE clause.
- `test_sql_basics_demo.py` - unittest coverage for each of the above.

Run the tests:

    python3 -B -m unittest

Run the demo:

    python3 -B sql_basics_demo.py
