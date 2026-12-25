# SQL

This lesson is self-contained. It needs only basic Python. It covers the parts of SQL that matter most when an agent talks to a database: reading rows, summarising them, joining tables, changing data without damage, and keeping untrusted text out of a query.

## The idea in a paragraph

SQL is the language for asking a relational database questions and for changing what it stores. Data lives in tables. A table is a grid with named columns, and each row is one record, such as one member of a book club. You describe the result you want, and the database works out how to produce it. Two habits matter more than any single keyword. First, know which clause decides which rows appear, which decides how they are combined and which decides their order. Second, never build a query by pasting outside text into it, and never run a change without saying which rows it covers.

## How it works

### Tables, rows and keys

Every row in a table has the same columns, in the same order, though a value can be missing (null). Most tables also have a key: a column whose value is unique per row. A key identifies a row and lets another table point at it. In the example below, `members` has an `id`, and `borrowed` stores that id in a `member_id` column so each loan points at a person.

### SELECT, WHERE and ORDER BY

`SELECT` builds a result table from a source table. You name the columns you want and the table to read from.

`WHERE` filters rows one at a time. Each row is checked against a condition and kept only if the condition is true. A row where the condition is false, or unknown because of a null, is dropped. `ORDER BY` sorts the rows that remain, ascending unless you add `DESC`. The two do different jobs: `WHERE` decides which rows show up, and `ORDER BY` decides in what order they show up.

The order of steps is: join, `WHERE`, group, `HAVING`, then `ORDER BY`.

### INNER JOIN

A join puts split tables back together. An `INNER JOIN` takes a condition, written after `ON`, and keeps only the pairs of rows where the condition is true. For each loan it finds the member whose id matches and produces one wider row holding columns from both.

"Inner" means only matched pairs survive. A member with no loans does not appear. A member with three loans appears three times. After the join, the rest of the query (`WHERE`, `GROUP BY`, `ORDER BY`) works on the wider rows as if they were one table.

### GROUP BY, aggregates and HAVING

`GROUP BY` collapses rows that share a value into one group, giving one output row per distinct value. On its own that only removes duplicates. The useful part is pairing it with an aggregate function, which reduces each group to one number. `COUNT(*)` counts the rows in a group, `SUM(column)` adds a numeric column and `AVG(column)` averages it.

Once a query groups, every column in the select list should be either a grouping column or inside an aggregate. A plain column that is neither could hold several different values inside one group, so there is no single value to return for it. The SQL standard and most engines reject such a query with an error. SQLite, which the demo below uses, allows it and silently picks a value from the group. Either way the result cannot be trusted, so the habit is the same: every selected column should be grouped, aggregated or functionally dependent on a grouped column. A column is functionally dependent when the grouped columns fix its value. The demo selects `members.name` while grouping only by `members.id`. That is fine, because `id` is the table's primary key, so each id has exactly one name and there is no ambiguity. Selecting `borrowed.book_title` there would not be fine, since one member can have several titles.

Group by a key such as `id`, not by a name. Names can collide: two members called Sam would be merged into one group, while their ids stay distinct.

`HAVING` filters groups after they are formed, the way `WHERE` filters rows before. The difference is timing. When `WHERE` runs, no group exists yet, so it cannot refer to `COUNT(*)`. When `HAVING` runs, each group already has its count. Writing `WHERE COUNT(*) > 1` is therefore an error, and the correct form is `GROUP BY ... HAVING COUNT(*) > 1`. A query can use both. `WHERE` narrows which rows are counted at all, and `HAVING` narrows which groups are reported.

### INSERT, UPDATE and DELETE

`INSERT` adds rows. It names the table, optionally the columns, and the values. Columns left out get a default or null.

`UPDATE` and `DELETE` differ from `SELECT` in one way that matters a great deal: they change the stored data, and `WHERE` is optional on both. An `UPDATE` with no `WHERE` rewrites every row in the table. A `DELETE` with no `WHERE` removes every row. The database does not treat this as a mistake. It is a valid statement that runs and reports success. By the time the row count looks too large, the change has been made.

Two safeguards help. Run the same `WHERE` as a `SELECT` first and read what it matches. Then wrap the change in a transaction, which takes effect only when you commit it, so a wrong result can be rolled back.

### NULL and LEFT JOIN

A null means unknown, not empty. Comparing anything to unknown gives unknown, which `WHERE` treats as not true, so `name = NULL` matches no row, even a row whose name is null. The test that works is `name IS NULL`.

A `LEFT JOIN` keeps every row of the left table. Where the right table has no match, its columns come back as null. That brings back the member with no loans that an inner join drops.

### SQL injection and parameterised queries

Suppose a program builds its query as text by joining a fixed piece of SQL with a value typed by a user, and only then sends the finished text to the database. The database receives one string. It cannot tell which characters the programmer wrote and which arrived inside the value. If the value contains a quote mark, the quote can close the string the programmer opened, and whatever follows is read as more SQL. A lookup meant to match one row can be turned into one that matches every row, or, with a driver that allows several statements in one call, into one that carries a second, destructive statement.

The fix is to stop building SQL out of untrusted values at all. A parameterised query sends the SQL with placeholders where the values go, and sends the values separately. The database fixes the structure of the query first and binds the values in afterwards, as data. A value full of quotes and keywords is then just a long odd string to compare against. Nothing in it is parsed as SQL, so there is nothing to break out of.

Checking that input "looks safe" or escaping it by hand is not a substitute, because the value is still pasted into the text and the dangerous characters differ between dialects.

Some parts of a query cannot be parameters: table names, column names and a sort direction are structure, not data. When one of those must vary, the program should choose it from a short fixed list that it controls, and never copy it from user input as it arrived.

### Why this matters for AI engineering

An agent connected to a database, whether to answer questions about business data or to record its own activity, builds queries from text that came from somewhere else: a user, a tool result or the model's own output. Any of that text can contain a quote mark, so the injection risk is the same as in any other program, and the cure is the same. Questions like "how many" over logs of agent runs are `COUNT` and `SUM` over grouped rows.

Agents that keep their own logs often use SQLite, which needs no server and ships with Python. Its `execute` method takes the SQL text and a separate sequence of values, filled into `?` placeholders.

## A small version in code

The script uses only Python's standard `sqlite3` module and an in-memory database, so it needs no setup. Two tables hold a tiny book club. `members` has an id and a name. `borrowed` has a member id and a book title. Sam has borrowed nothing.

```python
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
```

### Filtering, joining and grouping

```python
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
```

The first query keeps members 2 and 3 and sorts them by name. The second pairs each loan with its member. The grouping function runs the same join twice, once counting every group and once keeping only groups with more than one row. It groups by `members.id`, for the reason given above.

```python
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
```

The script also has a `left_join` function: the same query as `inner_join` with `LEFT JOIN` in place of `INNER JOIN`. Real output from running the script:

```
WHERE + ORDER BY (members with id >= 2, sorted by name):
  ['Priya', 'Sam']

INNER JOIN (member, book), Sam is absent (no borrowed rows):
  ('Nora', 'Dune')
  ('Nora', 'Foundation')
  ('Priya', 'Neuromancer')

LEFT JOIN (member, book), Sam now appears with NULL (None):
  ('Nora', 'Dune')
  ('Nora', 'Foundation')
  ('Priya', 'Neuromancer')
  ('Sam', None)

GROUP BY + COUNT(*), then HAVING COUNT(*) > 1:
  all counts: [(1, 'Nora', 2), (2, 'Priya', 1)]
  having > 1: [(1, 'Nora', 2)]
```

Sam is missing from the inner join because he has no loan to match. Nora appears twice because she has two loans. `HAVING` removes Priya's group after the counts exist, which `WHERE` could not do.

### The same lookup, unsafe and safe

```python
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
```

Both look up a member by name with the same input, `x' OR '1'='1`. No member has that name, so a correct lookup returns nothing.

```
Unsafe, string-concatenated lookup for a name that does not exist,
using payload "x' OR '1'='1":
  rows returned: [('Nora',), ('Priya',), ('Sam',)]

Safe, parameterized lookup with the same payload:
  rows returned: []
```

In the unsafe version the quote in the payload closes the string, and `OR '1'='1'` is true for every row. The query still parses and runs, but no longer means what its author intended. In the safe version the payload is compared as a literal name and matches nobody.

### An UPDATE with and without WHERE

```python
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
```

The demo runs this once with `WHERE` on the real table and once without it on a throwaway copy:

```
UPDATE with WHERE (only member id 3 renamed):
  rows changed: 1

UPDATE with WHERE dropped (on a disposable copy of the table):
  rows changed: 3
```

Both statements are valid and both report success. The second has renamed every member.

### DELETE and NULL

```python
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
```

The `NULL` test lives in its own function:

```python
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
```

`null_lookup` writes to its connection, so the demo hands it a spare copy, and the same goes for the `DELETE`. Real output:

```
NULL: add a member with a NULL name, then search for it:
  name = NULL  -> []
  name IS NULL -> [(4,)]

DELETE with WHERE (only the Dune row removed):
  rows deleted: 1
DELETE with WHERE dropped (same spare copy):
  rows deleted: 2
```

The `DELETE` follows the same pattern as the `UPDATE`. Without `WHERE` it removes every remaining row, two here because Dune is already gone. The `NULL` member exists, yet `= NULL` finds nothing and `IS NULL` finds it.

## Where it goes wrong

- Treating `WHERE` and `HAVING` as interchangeable. `WHERE` filters rows before grouping and cannot see an aggregate. `HAVING` filters groups after aggregation.
- Selecting a plain column next to `GROUP BY` when it is neither grouped, aggregated nor determined by a grouped key. Strict engines raise an error. SQLite quietly returns one arbitrary value.
- Grouping or joining on a name when an id exists. Two people with the same name merge into one group.
- Writing `= NULL` and expecting it to find null values. It matches nothing. Use `IS NULL`.
- Expecting an inner join to give one output row per row of the main table. A row without a match disappears, and a row with several matches repeats. Use `LEFT JOIN` when unmatched rows must stay.
- Believing validation or hand escaping is enough against injection. The value is still pasted into the text, and escaping depends on the dialect. Keep values out of the text.
- Assuming a missing `WHERE` on `UPDATE` or `DELETE` will be refused or confirmed. It runs, it succeeds and it touches every row. Preview with `SELECT` and run the change inside a transaction you can roll back.
- Letting a model write SQL that runs with broad rights. Generated text is as untrusted as typed text, so use a connection that can only read the tables the task needs.

## Check yourself

1. What is a row, and what must be true of every row in the same table?
2. In `SELECT name FROM users WHERE age > 30 ORDER BY name`, what changes if you remove `ORDER BY name`, and what changes if you remove `WHERE age > 30`?
3. Why can `WHERE` not keep only the groups where `COUNT(*) > 5`, and which clause does that job?
4. In an `INNER JOIN` between customers and orders, what happens to a customer with no orders, and what changes with a `LEFT JOIN`?
5. Why is a missing `WHERE` on an `UPDATE` dangerous, and not merely unusual?
6. When an injection succeeds against a query built from joined strings, what is happening mechanically?
7. Why does a placeholder with a separate value prevent that, when validating the input first does not?
8. Why does `WHERE city = NULL` return nothing, and what is the correct test?
9. Why does an agent that logs its own activity or answers questions over stored data need both grouping with aggregates and parameterised queries?

<details>
<summary>Answers</summary>

1. A row is one record. Every row in a table has the same named columns, even where a value is null.
2. Removing `ORDER BY` keeps the same rows but gives no promised order. Removing `WHERE` returns every row instead of only those over 30.
3. `WHERE` runs before grouping, so the count does not exist yet. `HAVING` runs after grouping and can use aggregates.
4. The customer is absent from the result, because an inner join keeps only rows that matched on both sides. A left join keeps the customer, with null in the order columns.
5. The statement is valid, runs without a warning and applies to every row instead of the one intended.
6. The untrusted value becomes part of the SQL text before it is parsed, so the database cannot separate the attacker's characters from the query's own syntax, and they change what the query does.
7. The value travels apart from the SQL and is bound as literal data after the structure is fixed, so it is never parsed as SQL. Validation only inspects the value and leaves the pasting step unchanged.
8. Null means unknown, and a comparison with unknown is never true. `IS NULL` is the test made for it.
9. Counting and summing grouped rows is how logged activity and stored data are summarised. Parameters are needed because text from a user, a tool or the model can contain SQL characters, and pasting it into a query makes it injectable.

</details>
