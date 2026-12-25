# Python

Every later lesson in this repo has code in it, and that code is Python. This lesson covers a handful of habits those lessons lean on, so that the code in them is easier to follow. It does not cover everything AI code uses: imports and modules, JSON, reading environment variables and async code are left out. It assumes you can already write an `if`, a `for` or `while` loop, and work with a list or a dictionary; this lesson covers what comes next. Use a current Python 3. The demo file starts with `from __future__ import annotations`, which lets the `X | None` hint syntax appear in function signatures on older 3.x versions too; using `X | None` in code that is evaluated at run time, such as an `isinstance` check, needs Python 3.10 or newer.

## The idea in a paragraph

Python is a language where a program is a list of instructions read from top to bottom, with names attached to values, and with blocks marked by indentation. Much of the Python you meet in AI engineering uses a small set of moves: wrap a step in a function, hold a few fields together in a record, build a new list from an old one, survive the failures you expect, and keep each project's installed packages apart. Knowing them makes the later lessons easier to follow.

## How it works

### Functions

A function gives a chunk of behaviour a name and a single place where it is defined. Writing a step once makes it cheaper to fix, and a good name such as `build_prompt(record)` says what a block is for.

`def name(params):` opens a fresh local scope. Parameters are bound to whatever the caller passes in. The caller's object is referenced, not copied, so if a function changes a list it was given, the caller sees the change. Assigning a new value to the parameter name inside the function is different: that only rebinds the local name, and the caller's variable still points at the old object. A function with no `return` gives back `None`. Parameters can have defaults and can be passed by position or by keyword. A string placed as the first statement is a docstring: a note for humans and tools that has no effect on how the function runs.

One detail matters more than the rest, because it causes a famous bug. A default value is evaluated once, when the `def` line runs, not each time the function is called. For a number or a string that makes no difference. For a list or a dictionary, it means every call that skips the argument shares one object. The section on mistakes comes back to this.

### Classes and dataclasses

A class groups data and the behaviour that works on it under one name. Class names are written in `UpperCamelCase`, and the first parameter of a method is called `self`. The method `__init__` runs when an instance is created and is where attributes are usually set.

Many classes only hold a few named fields. Writing `__init__`, a readable printout and a comparison by hand for each is tedious. The `@dataclass` decorator, from a module that ships with Python, writes them for you from annotated names in the class body. A class with `x: int` and `y: int` gets a constructor taking both, a sensible printout and equality that compares field by field. A field can have a default, and fields without defaults must come first. A dataclass is still an ordinary object; the decorator only saves typing.

### Comprehensions

A comprehension builds a new collection from an existing one in a single expression. The list form is `[expr for item in iterable if condition]`: the `if` is a filter, and `expr` is what each kept item becomes. The dict form is `{key_expr: value_expr for item in iterable}`, and a set form exists with the same shape. A comprehension is shorthand for a loop that starts empty and appends or assigns on each pass. One difference from a plain loop is that its loop variable does not leak into the surrounding code.

### try and except

Some operations can fail for reasons you do not control: a file may be missing, text from outside may not parse as a number, a network call may time out. A `try` block runs the risky code. A matching `except` block runs only if the named kind of failure happens.

The order of events is fixed. The `try` block runs. If nothing raises, every `except` is skipped and an optional `else` block runs. If something raises, the rest of the `try` block is skipped, and Python looks for the first `except` whose type matches the error or is a parent of it. That makes order matter: list a specific error such as `ValueError` before its parent `Exception`, or the parent catches everything first. If none matches, the error moves outward to any enclosing `try`, and if nothing handles it, the program stops and prints a traceback. A `finally` block, if present, runs last in every case, which makes it the place for cleanup such as closing a file. The `with` statement is the usual shorter way to get that cleanup: in `with open(path) as f:`, the file is closed when the block ends, even if an error was raised inside it. Real code uses `with` for files all the time; the demo here does not touch files.

Use `try` for failures you cannot cheaply rule out beforehand. If you can test a condition with an `if`, do that instead. Name the specific error you expect, such as `ValueError`, rather than catching everything, so that mistakes you did not predict still show up. Your own code can signal a problem with `raise`, and a bare `raise` inside an `except` block re-raises the error being handled, which is useful when you want to log something and still let it travel on.

### Virtual environments and pip

`python -m venv <path>` creates a folder holding its own interpreter link and its own place for installed packages. The point is isolation. Packages installed in one environment do not touch the system Python or any other project, so two projects can need different versions of the same package without colliding. An environment is disposable: recreate it rather than repairing it, and do not commit it to version control.

Activating an environment changes the shell's search path so that `python` and `pip` resolve to the copies inside it. `pip install <name>` fetches a package and what it depends on from the public package index, and `pip install -r requirements.txt` installs every line of a plain list of packages. Run from inside an activated environment, pip installs there without being told. Outside one, recent Debian, Ubuntu and Homebrew Pythons often refuse with an `externally-managed-environment` error, which is the system protecting its own packages; the fix is to create and activate a virtual environment, not to override the check. On Debian and Ubuntu, `python3 -m venv` may also fail until the separate `python3-venv` package is installed.

The commands, from a project folder:

```text
python3 -m venv .venv
source .venv/bin/activate          # macOS and Linux
.venv\Scripts\activate             # Windows
which python                       # Windows: where python
python -m pip install requests     # any package; requests is only an example
pip freeze > requirements.txt
python -m pip install -r requirements.txt   # later, or on another machine
```

On Windows, use `py -m venv .venv` (or `python`) instead of `python3`, and if PowerShell refuses to run `Activate.ps1` because of its execution policy, use Command Prompt or relax the policy for your user.

After activating, the prompt usually shows `(.venv)`, and `which python` (or `where python` on Windows) should point inside the `.venv` folder. If it does not, the environment is not active. Writing `python -m pip` guarantees the install goes to that same `python`. `pip freeze > requirements.txt` saves what is installed, with versions, so someone else can recreate it with `pip install -r requirements.txt`. Type `deactivate` to leave the environment.

### Type hints and f-strings

A type hint states what type a value is expected to be: `def f(x: int) -> str:` or `name: str`. Python does not enforce hints when the program runs. The value comes from other tools, such as editors and type checkers, which read hints and flag mismatches before the code runs, and from the hint being readable documentation. The simple forms are enough here: `list[str]` for a list of strings, and `X | None` for a value that may be absent.

An f-string is a string with an `f` in front, such as `f"hello {name}"`. Anything inside the braces is an expression, evaluated when the string is built. Braces can hold arithmetic or a call, and a format spec after a colon, such as `{price:.2f}` for two decimals or `{n:>4}` to right-align in four spaces.

## A small version in code

The example cleans a few raw support tickets. Each ticket is a dictionary that may be missing a field or hold a priority that is not a number. The demo starts with this import, and `main()` begins with this input:

```python
from dataclasses import dataclass, field
```

```python
    raw_tickets = [
        {"id": 101, "subject": "login fails", "priority": 2},
        {"id": 102, "subject": "typo on homepage", "priority": "low"},
        {"id": 103, "priority": 1},
        {"id": 104, "subject": "slow export", "priority": 3},
    ]
```

Ticket 102 has a priority that is text, and 103 has no subject. The code uses a function, a loop and a comprehension, `try` and `except`, a dataclass, a type hint and f-strings, and it needs nothing installed.

Run it with `python3 python_basics_demo.py` from the `code` folder. The file ends with `if __name__ == "__main__": main()`, which runs `main()` only when the file is run directly and not when another file imports it.

### Turning one record into a clean one

```python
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
```

`parse_priority` has a type hint on its input and its result, and the hint is only documentation. The demo never breaks a hint, but you can see the effect with the dataclass below: `Ticket(id="abc", priority="high")` runs without any error even though both fields are hinted `int`, because Python does not check. It raises `ValueError` itself when the priority is absent, and `int()` raises the same error type when the text is something like `"low"`. `clean_one` calls it and builds the clean record. Notice `raw.get("subject", "")`: the second argument is a default, so a ticket with no subject gets an empty string instead of an error. Only `ValueError` is expected here. A record shaped differently can raise another kind of error. A priority that is a list, such as `{"id": 105, "priority": [3]}`, makes `int()` raise `TypeError`, which the `except ValueError` below does not catch, so it would travel on and stop the program.

### Catching the error in one place

```python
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
```

In the cleaning code this is the only place that catches anything, and it names `ValueError`. A comprehension has no way to catch an error for a single item. If `clean_one` raised straight inside a comprehension, the first bad record would stop the whole thing. So the catching goes into a helper that returns `None` for a bad record, and the comprehension filters the `None` values out.

### The loop, then the comprehension

```python
    looped = []
    for raw in raw_tickets:
        record = safe_clean(raw)
        if record is not None:
            looped.append(record)
```

This is the plain loop: start empty, clean each record, keep it unless it is `None`. The comprehension below does the same job in one expression.

```python
    cleaned = [
        record
        for record in (safe_clean(raw) for raw in raw_tickets)
        if record is not None
    ]
    for ticket in cleaned:
        print(f"  ticket {ticket['id']:>4} | priority {ticket['priority']} | {ticket['subject']}")
```

The inner parentheses hold a generator expression, which produces its values one at a time as the loop asks for them instead of building a whole list first. The outer list keeps those that are not `None`. The f-string right-aligns each id in four characters. Running the script gives this for the two versions:

```text
cleaning with a plain for loop:
skipped ticket 102: invalid literal for int() with base 10: 'low'
  kept 3 of 4

same cleaning as a comprehension (shorthand for the loop above):
skipped ticket 102: invalid literal for int() with base 10: 'low'
  ticket  101 | priority 2 | login fails
  ticket  103 | priority 1 | 
  ticket  104 | priority 3 | slow export
```

Ticket 102 was skipped with a reason, and the other three survived in both versions. Ticket 103 had no subject, so its line ends in blank space.

### A dataclass for the clean record

```python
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
```

The decorator writes `__init__` and a readable printout from the four annotated names. `note` has a plain default, and `tags` uses `field(default_factory=list)` so each ticket gets its own list. Building tickets from the cleaned records and appending to the first one's tags gives:

```text
the same records as dataclass Tickets:
  Ticket(id=101, priority=2, note='login fails', tags=[])
  Ticket(id=103, priority=1, note='', tags=[])
  Ticket(id=104, priority=3, note='slow export', tags=[])
  tags are per ticket: ['urgent'] vs []
```

Writing `tags: list = []` instead is refused when the class is defined. The demo triggers it inside a `try` and prints the message (the exact wording may vary by Python version):

```text
  tags = [] on a dataclass field: ValueError: mutable default <class 'list'> for field tags is not allowed: use default_factory
```

### The default argument bug

```python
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
```

Each call without a `seen` argument is meant to start clean. The fixed version differs in two places.

```python
def clean_records(raw_records: list, seen: list | None = None) -> list:
    """Clean a batch of records, skipping ids already seen before.

    Fixed: `seen` defaults to None, and a fresh list is created inside
    the function body on every call that doesn't pass its own.
    """
    if seen is None:
        seen = []
```

The default is now `None`, and the real empty list is made inside the body, on every call. Here is the driver code and what both versions print:

```python
    batch_a = [{"id": 1, "subject": "a", "priority": 1}]
    batch_b = [{"id": 2, "subject": "b", "priority": 1}]
    first = clean_records_buggy(batch_a)
    second = clean_records_buggy(batch_b)
    print(f"  buggy: first call kept {len(first)}, second call kept {len(second)}")
    third = clean_records_buggy(batch_a)
    print(f"  buggy: calling with batch_a again keeps {len(third)} (shared seen list blocks it)")
```

```text
mutable default argument bug:
  buggy: first call kept 1, second call kept 1
  buggy: calling with batch_a again keeps 0 (shared seen list blocks it)

fixed version, same calls:
  fixed: first call kept 1, second call kept 1
  fixed: calling with batch_a again keeps 1 (fresh seen list each call)
```

The first two buggy calls look fine, which is why this bug survives testing. The third call repeats the first batch and keeps nothing, because the shared list still holds id 1. The fixed version keeps it. A dataclass field has the same trap, which is why Python refuses a literal `[]` there.

## Where it goes wrong

- A mutable default argument. As shown above, a list or dictionary written as a default is created once and shared by every call that does not pass its own. The symptom is data from one call showing up in another, with no error at all. Default to `None` and build the container inside the function.
- A bare `except:`. With no type named, it catches everything, including a typo that causes a `NameError` and a keyboard interrupt. It hides bugs. Name the error you expect.
- The wrong environment. Running `pip install` in a terminal where the environment was never activated, or where a different one is active, puts the package somewhere you did not intend, often in the system Python. Check which `python` the terminal is using.
- Believing hints are checked. Python does not enforce them; code that ignores its own hints runs until something unrelated fails. Run a type checker if you want them to catch mistakes.
- Stuffing logic into a comprehension. Past a filter and one expression, use a plain loop.

## Check yourself

1. Why does a list used as a function's default argument cause trouble?
2. In the demo, why does the `try` and `except` live in `safe_clean` instead of inside the comprehension?
3. What does `@dataclass` generate, and what do you write for a list field's default?
4. When should you reach for `try` and `except` instead of an `if`?
5. How do you check that a virtual environment is active, and what does activating change?
6. Does Python stop you from calling a function with the wrong type for a hinted parameter?
7. In the demo output, why does the third buggy call keep 0 records while the third fixed call keeps 1?

<details>
<summary>Answers</summary>

1. The default is evaluated once, when the `def` line runs, so every call that skips the argument shares one list.
2. A comprehension cannot catch an error for one item, so a helper catches it and returns `None`, and the comprehension filters those out.
3. `__init__`, a readable printout and field-by-field equality. For a list, write `field(default_factory=list)`.
4. When the failure is outside your control and cannot be cheaply tested first, such as parsing outside text or calling a service.
5. `which python` (`where python` on Windows) points inside `.venv`. Activating changes the shell's search path.
6. No. Editors and type checkers read the hints; Python does not enforce them at run time.
7. The shared `seen` list still holds id 1 from the first call. The fixed version makes a fresh list each call.

</details>
