"""
SQL basics, worked in Python's stdlib sqlite3 module against an in-memory
database. Stdlib only, no network, no API key.

Covers: a tiny two-table schema, SELECT/WHERE/ORDER BY, GROUP BY with
COUNT, an INNER JOIN, a LEFT JOIN, NULL handling, DELETE, and then a side-by-side look at a string-concatenated
query broken by an injection payload versus a parameterized query that
is safe against the same payload.
"""

import sqlite3


def build_schema(conn):
    cur = conn.cursor()
    cur.execute("CREATE TABLE members (id INTEGER PRIMARY KEY, name TEXT)")
    cur.execute(
        "CREATE TABLE borrowed (member_id INTEGER, book_title TEXT)"
    )
    cur.executemany(
        "INSERT INTO members (id, name) VALUES (?, ?)",
        [(1, "Nora"), (2, "Priya"), (3, "Sam")],
    )
    cur.executemany(
        "INSERT INTO borrowed (member_id, book_title) VALUES (?, ?)",
        [
            (1, "Dune"),
            (1, "Foundation"),
            (2, "Neuromancer"),
            # member_id 3 (Sam) has borrowed nothing
        ],
    )
    conn.commit()


def select_where_order_by(conn):
    """Filter rows with WHERE, sort the result with ORDER BY."""
    cur = conn.execute(
        "SELECT name FROM members WHERE id >= 2 ORDER BY name"
    )
    return [row[0] for row in cur.fetchall()]


def inner_join(conn):
    """Match members to the books they borrowed. A member with no
    borrowed rows (Sam) does not appear, because INNER JOIN keeps only
    matched pairs on both sides."""
    cur = conn.execute(
        """
        SELECT members.name, borrowed.book_title
        FROM members
        INNER JOIN borrowed ON members.id = borrowed.member_id
        ORDER BY members.name, borrowed.book_title
        """
    )
    return cur.fetchall()


def group_by_with_having(conn):
    """Count books per member with GROUP BY, then show HAVING filtering
    groups after aggregation (something WHERE cannot do, since the
    aggregate does not exist until after grouping). Groups by id, not
    name, because names are not unique and ids are."""
    all_counts = conn.execute(
        """
        SELECT members.id, members.name, COUNT(*) AS books_out
        FROM members
        INNER JOIN borrowed ON members.id = borrowed.member_id
        GROUP BY members.id
        ORDER BY members.id
        """
    ).fetchall()
    more_than_one = conn.execute(
        """
        SELECT members.id, members.name, COUNT(*) AS books_out
        FROM members
        INNER JOIN borrowed ON members.id = borrowed.member_id
        GROUP BY members.id
        HAVING COUNT(*) > 1
        ORDER BY members.id
        """
    ).fetchall()
    return all_counts, more_than_one


def left_join(conn):
    """Like inner_join, but every member is kept. Sam has no borrowed
    rows, so his book_title comes back as NULL (None in Python)."""
    return conn.execute(
        """
        SELECT members.name, borrowed.book_title
        FROM members
        LEFT JOIN borrowed ON members.id = borrowed.member_id
        ORDER BY members.name, borrowed.book_title
        """
    ).fetchall()


def null_lookup(conn):
    """Adds a member whose name is NULL, then looks for it two ways.
    `= NULL` is never true (NULL is "unknown"), so it matches nothing;
    IS NULL is the correct test. Writes to conn, so pass a spare copy."""
    conn.execute("INSERT INTO members (id, name) VALUES (4, NULL)")
    conn.commit()
    with_equals = conn.execute(
        "SELECT id FROM members WHERE name = NULL"
    ).fetchall()
    with_is_null = conn.execute(
        "SELECT id FROM members WHERE name IS NULL"
    ).fetchall()
    return with_equals, with_is_null


def unsafe_lookup(conn, search_name):
    """Builds the query by pasting the input straight into the SQL text.
    Never do this: it is shown here only to demonstrate the injection it
    opens up."""
    query = "SELECT name FROM members WHERE name = '" + search_name + "'"
    return conn.execute(query).fetchall()


def safe_lookup(conn, search_name):
    """Same lookup, but the value travels as a bound parameter behind a
    ? placeholder, never as text pasted into the SQL."""
    query = "SELECT name FROM members WHERE name = ?"
    return conn.execute(query, (search_name,)).fetchall()


def update_row_count(conn, member_id, new_name, use_where=True):
    """Shows how many rows an UPDATE touches. With use_where=False, the
    WHERE clause is dropped on purpose, on a disposable copy of the
    table, to make the "no WHERE touches everything" danger concrete."""
    cur = conn.cursor()
    if use_where:
        cur.execute(
            "UPDATE members SET name = ? WHERE id = ?",
            (new_name, member_id),
        )
    else:
        cur.execute("UPDATE members SET name = ?", (new_name,))
    conn.commit()
    return cur.rowcount


def delete_row_count(conn, book_title, use_where=True):
    """Shows how many rows a DELETE removes. With use_where=False the
    WHERE clause is dropped on purpose (use a spare copy) and every
    borrowed row goes."""
    cur = conn.cursor()
    if use_where:
        cur.execute(
            "DELETE FROM borrowed WHERE book_title = ?", (book_title,)
        )
    else:
        cur.execute("DELETE FROM borrowed")
    conn.commit()
    return cur.rowcount


def main():
    conn = sqlite3.connect(":memory:")
    build_schema(conn)

    print("WHERE + ORDER BY (members with id >= 2, sorted by name):")
    print(" ", select_where_order_by(conn))

    print("\nINNER JOIN (member, book), Sam is absent (no borrowed rows):")
    for row in inner_join(conn):
        print(" ", row)

    print("\nLEFT JOIN (member, book), Sam now appears with NULL (None):")
    for row in left_join(conn):
        print(" ", row)

    print("\nGROUP BY + COUNT(*), then HAVING COUNT(*) > 1:")
    all_counts, more_than_one = group_by_with_having(conn)
    print("  all counts:", all_counts)
    print("  having > 1:", more_than_one)

    payload = "x' OR '1'='1"

    print("\nUnsafe, string-concatenated lookup for a name that does not exist,")
    print("using payload %r:" % payload)
    unsafe_result = unsafe_lookup(conn, payload)
    print("  rows returned:", unsafe_result)

    print("\nSafe, parameterized lookup with the same payload:")
    safe_result = safe_lookup(conn, payload)
    print("  rows returned:", safe_result)

    print("\nUPDATE with WHERE (only member id 3 renamed):")
    changed = update_row_count(conn, 3, "Samira", use_where=True)
    print("  rows changed:", changed)

    # Disposable copy to show the missing-WHERE danger without touching
    # the table used above.
    disposable = sqlite3.connect(":memory:")
    build_schema(disposable)
    print("\nUPDATE with WHERE dropped (on a disposable copy of the table):")
    changed_all = update_row_count(disposable, 3, "Everyone", use_where=False)
    print("  rows changed:", changed_all)

    spare = sqlite3.connect(":memory:")
    build_schema(spare)
    print("\nNULL: add a member with a NULL name, then search for it:")
    with_equals, with_is_null = null_lookup(spare)
    print("  name = NULL  ->", with_equals)
    print("  name IS NULL ->", with_is_null)

    print("\nDELETE with WHERE (only the Dune row removed):")
    print("  rows deleted:", delete_row_count(spare, "Dune", use_where=True))
    print("DELETE with WHERE dropped (same spare copy):")
    print("  rows deleted:", delete_row_count(spare, "", use_where=False))

    conn.close()
    disposable.close()
    spare.close()


if __name__ == "__main__":
    main()
