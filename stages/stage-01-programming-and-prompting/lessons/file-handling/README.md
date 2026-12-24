# File handling

## The idea in a paragraph

A running program keeps its variables in memory, and memory empties the moment the program ends. A file is the plain way a program keeps something around after it exits, or hands data to a different program: a log that survives a crash, a config another run reads back, a report a person opens later. File handling is the small set of steps wrapped around that: ask the operating system for a handle to a named file, move data through that handle, then give it back. Python folds this into one function, `open()`, plus a few methods on the object it returns. Many bugs in file-handling code trace back to one of three things: the handle was never given back, the bytes on disk were read as the wrong kind of text, or the line-ending bytes got rewritten in a way the reader did not expect. None of this is exotic; it is just easy to miss, because the code that causes it runs without raising an error.

## How it works

### Opening a file: modes

`open(path, mode)` answers two questions. First, what you can do, and where the cursor starts: `r` reads only and fails if the file is missing; `w` writes only and erases existing content the instant it opens, whether or not anything is written; `a` writes only and forces every write to the end without erasing what is there; `x` creates a new file and fails loudly if one already exists, the right choice when overwriting would be a bug. A plus sign adds reading to a write mode or writing to a read mode, but `w+` still truncates and `a+` still forces writes to the end. No mode given defaults to `r`.

Second, text or raw bytes. With no `b`, read and write both work in strings, decoded and encoded against a chosen encoding; with a `b` suffix, everything moves as raw bytes with no decoding at all. Mixing these up rarely crashes; it quietly corrupts data instead, because text mode runs every read and write through a line-ending translator that binary content was never meant to pass through. Opening an image file this way is the clearest case: the translator can rewrite a byte sequence that happened to look like a line ending, so the file saved back no longer matches the one read.

### Why `with` matters

Opening a file reserves a resource from the operating system, and writes may sit in memory before reaching disk; something has to give that resource back and flush that memory, which is `close()`. If something raises between `open()` and `close()`, the call never runs and the file stays open. A short script usually gets away with this, but a long-running program, or a loop opening many files, has no such safety net.

A `with` block ties a file's lifetime to the block itself: `with open(path, mode) as f:` guarantees `f.close()` runs once the block ends, normally, through a `return`, or through an exception, the same guarantee `try`/`finally` gives, written more compactly. A `try`/`except` alone does not close the file; it stops the crash but arranges no cleanup.

### Encodings

A file on disk is nothing but bytes. Text mode translates those to and from strings, and needs to be told, or has to guess, which encoding produced them. UTF-8 is the practical default: it covers essentially any character in use today and is what most modern tools produce. Some versions of Python assume UTF-8 when none is named, rather than falling back to the operating system's locale, which differs machine to machine and used to cause bugs that only showed up elsewhere.

A mismatch between the encoding used to write a file and the one used to read it shows up two ways: either the bytes are invalid under the assumed encoding and Python raises a decode error, or the bytes happen to also be valid under the wrong encoding and the read quietly succeeds with garbled characters and no error. The second is worse, since nothing flags it, which is why naming `encoding="utf-8"` explicitly matters whenever a file's origin is not fully under your control.

### Reading a file

`f.read()` reads everything remaining into one string, simple but risky for a file larger than available memory. `f.readline()` reads one line at a time and returns an empty string once the file runs out, a clean end signal since a real blank line comes back as a newline character, not nothing. `f.readlines()` reads every remaining line into a list, but shares `read()`'s memory habit. Iterating the file object directly pulls one line at a time without holding much more than that, and is the usual default for walking a file line by line. A format-specific reader for structured records is generally handed the open file object directly instead.

### Writing and appending

`f.write(data)` pushes one string, or one bytes object in binary mode, at the current position, and adds no newline on its own; line-per-record output needs an explicit newline written in.

`w` says this call owns the whole file and discards anything there before; `a` says whatever was there stays, and this call only adds to the end. A script run twice with `w` produces the same file both times; run twice with `a` it doubles the content, an easy-to-miss source of logs that quietly grow past what happened.

### Moving the cursor: seek, tell, and r+

A file object tracks one cursor position, where the next read or write happens, moving forward by whatever it consumed or produced. `f.tell()` reports that position; `f.seek(offset)` moves it, back to the start with `f.seek(0)` or to any earlier point, without closing and reopening. `r+` opens a file for both reading and writing while leaving existing content alone, unlike `w+`, which still truncates on open. A common shape: write a chunk, `f.seek(0)`, then read it back to check, all inside one open file object.

### Paths

Building paths by gluing strings with a slash breaks on a system with a different separator. A path object represents the path itself, joins with a slash operator that produces the correct separator for whatever platform the code runs on, and carries operations you would otherwise write by hand: name, suffix, whether it exists. A path object also exposes shortcut methods that open a whole file, read or write it, and close it again internally, so there is nothing left to forget.

### Reading and writing JSON

JSON is a plain-text way of storing nested data, numbers, strings, true and false, null, lists, and key-value structures, a common choice when a script needs to save something more structured than lines of text. Four functions split along two axes: file versus plain string, encode versus decode. One serializes an object straight into an already-open file; a second serializes it into a string instead; a third reads an already-open file back into ordinary values; a fourth parses a string that already holds JSON text. The trailing "s" on two of the names marks "string" rather than "file."

A JSON file opens in plain text mode, since these functions only handle strings. A mismatched encoding on read often raises an error, because JSON's strict syntax tends to catch malformed input a loose text file would let through, but not always: a wrong-but-valid decode can still land on bytes that form syntactically correct JSON, with the damage hiding as garbled characters inside a string value rather than as a parse failure. Naming the right encoding on both ends is the only real safeguard.

### Reading and writing CSV, and the newline pitfall

A CSV file stores tabular data as plain text, one row per line, fields separated by a delimiter, usually a comma. A reader function iterates an open file's rows as lists of strings, and a writer function wraps an open file with a method for writing one row at a time, both taking an already-open file object rather than a filename.

One sharp edge: a CSV file should always be opened with an empty newline argument, for both reading and writing, rather than left at its default. Text mode already does its own newline translation on the way in and out, and the CSV-handling code does its own separate handling on top of that, since a field can legitimately contain a newline inside quotes and needs the raw, untranslated line endings to parse correctly. Left switched on, the two translations stack: an extra line-ending character on write, a mishandled newline inside a quoted field on read. The empty argument tells the open step to do no translation of its own, leaving that to the code already built for it.

This bug is easy to miss since it depends on platform and data: code tested in one setting can look fine, then produce blank-looking rows or a split field once it meets a different line ending or an embedded break.

## A small version in code

The script below counts how often each kind of event shows up in a small text log, writes one summary line per kind, and reads a summary file back without crashing if it is missing; a seek/tell/r+ demo and a pathlib demo run alongside it. Each writing step has a buggy version next to a fixed one, so running both side by side shows where things diverge. Twelve tests cover the counting, both writer pairs, the safe-read function, and the two demos.

The summary writer's bug stacks two mistakes: the wrong mode, and a missing newline.

```python
def write_summary_buggy(counts, summary_path):
    """Buggy: "a" mode keeps the previous run's counts around, and the
    missing "\\n" runs every count into one line."""
    with open(summary_path, "a", encoding="utf-8") as handle:
        for kind, total in counts.items():
            handle.write(f"{kind}={total}")  # bug: no trailing newline


def write_summary_fixed(counts, summary_path):
    """Fixed: "w" replaces the file each run, each count gets its own line."""
    with open(summary_path, "w", encoding="utf-8") as handle:
        for kind, total in counts.items():
            handle.write(f"{kind}={total}\n")
```

Running the buggy writer twice in a row, then reading both summary files back, produces this:

```text
--- summary_buggy.txt after running twice ---
'start=2stop=1warn=2start=2stop=1warn=2'
--- summary_fixed.txt after running twice ---
'start=2\nstop=1\nwarn=2\n'
```

The buggy file is both runs' counts jammed onto one line, since `a` mode kept adding to what was there and nothing wrote a newline. The fixed file looks identical after either run, since `w` replaces the whole file each time and each count gets its own newline.

The CSV pair shows the newline-argument pitfall, by having one writer leave text mode's own newline translation switched on and the other turn it off.

```python
def write_csv_rows_buggy(rows, csv_path):
    """Buggy CSV write. newline="\\r\\n" here stands in for what a Windows
    machine's default text mode does on its own: every "\\n" written gets
    turned into "\\r\\n". csv.writer already ends each row with "\\r\\n",
    so the two translations stack into "\\r\\r\\n" on disk."""
    with open(csv_path, "w", encoding="utf-8", newline="\r\n") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)


def write_csv_rows_fixed(rows, csv_path):
    """Fixed: newline="" turns off text mode's own newline translation and
    leaves csv.writer's single "\\r\\n" per row untouched."""
    with open(csv_path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)
```

Reading the two files back in binary mode, so nothing hides the raw bytes behind another layer of translation, gives this:

```text
--- rows_buggy.csv raw bytes (watch for \r\r\n) ---
b'alice,"start,ok"\r\r\nbob,"line one\r\nline two"\r\r\n'
--- rows_fixed.csv raw bytes ---
b'alice,"start,ok"\r\nbob,"line one\nline two"\r\n'
```

The buggy file shows the doubled ending: `\r\r\n` at the end of each row, since text mode turned the writer's own `\n` into `\r\n` on top of the `\r\n` already appended, and it also turns the embedded newline in the second row's quoted field into `\r\n` rather than leaving it plain. The fixed file has one `\r\n` per row and the embedded newline left exactly as written, since the empty newline argument switched text mode's translation off.

Both pairs show the same shape of mistake: a setting that looks reasonable on its own, a mode of `"a"`, a newline argument left at its default, produces output that looks fine at a glance and is wrong in a way that only shows up on rereading, rerunning, or looking at raw bytes instead of printed text.

The seek/tell/r+ idea gets the same kind of check: write a two-line file, reopen it in `"r+"`, read the first line, and look at where the cursor landed.

```python
def demo_seek_tell(path):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("AAAA\nBBBB\n")

    with open(path, "r+", encoding="utf-8") as handle:
        first_line = handle.readline()
        position_after_first_line = handle.tell()
        handle.seek(0)
        handle.write("Z")  # overwrite just the first character

    with open(path, encoding="utf-8") as handle:
        contents_after = handle.read()

    return first_line, position_after_first_line, contents_after
```

```text
--- demo_seek_tell: first line, tell() position, file after overwrite ---
'AAAA\n' 5 'ZAAA\nBBBB\n'
```

`readline()` returns the first line including its newline, five characters, matching what `tell()` reports. `seek(0)` moves the cursor to the start without closing or reopening, and the one-character write in `"r+"` overwrites only that byte; the second line survives untouched. Opened as `"w+"`, the file would already be empty before any seeking happened.

The pathlib paragraph gets the same treatment: the same read and write this script already does with `open()`, done instead through a path object.

```python
def demo_pathlib_read_write(work_dir):
    directory = Path(work_dir)
    file_path = directory / "pathlib_demo.txt"
    name = file_path.name
    suffix = file_path.suffix
    file_path.write_text("hello from pathlib\n", encoding="utf-8")
    contents = file_path.read_text(encoding="utf-8")
    return name, suffix, contents
```

```text
--- demo_pathlib_read_write: .name, .suffix, contents ---
pathlib_demo.txt .txt 'hello from pathlib\n'
```

The `/` operator builds the path with no string concatenation, `.name` and `.suffix` read the filename and extension off the path object, and `write_text()`/`read_text()` open, do the one operation, and close again internally, leaving no handle to forget.

A different mistake is not handling a failure at all. `open()` can fail before mode or newline matters, simply because the path does not exist:

```python
def read_summary_safely(path):
    """Read a summary file without crashing if it is missing."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except FileNotFoundError:
        return f"no summary file named {os.path.basename(path)}"
```

Calling it once on the fixed summary file, and once on a path never written, produces this:

```text
--- read_summary_safely on a file that exists ---
'start=2\nstop=1\nwarn=2\n'
--- read_summary_safely on a path that does not exist ---
'no summary file named does_not_exist.txt'
```

Catching `FileNotFoundError` specifically matters: a bare `except` would also swallow a real bug and report it as if the file were simply missing. The message names only the file, not the full path, since here that path sits inside a temporary directory that differs on every run and every machine.

## Where it goes wrong

- Treating `close()` as optional because a short script "ends anyway." Fine until a long-running program, or a loop opening many files, piles up handles or leaves writes unflushed.
- Assuming `try`/`except` closes the file. It only stops the crash; cleanup still needs `with` or `finally`.
- Using a bare `except` for a missing file, which also hides a real bug behind the same message.
- Treating `w` mode as "create, or add to." It erases existing content the instant the file opens, before any writing happens.
- Opening a binary file in text mode, or a string into a binary-mode file. Either raises an error or quietly corrupts the data.
- Assuming the default encoding is close enough. It depends on the OS and locale, so unnamed-encoding code can behave differently machine to machine.
- Mixing up `readline()` and `readlines()`: a loop that runs once instead of many, or memory use that spikes on a larger file.
- Opening a CSV file without the empty newline argument, producing blank-looking rows or a split field on a different platform or with an embedded line break.
- Forgetting `write()` adds no newline by itself, so line-per-record output runs together.
- Building paths with string concatenation, assuming the separator matches the platform the code runs on.

## Check yourself

1. What happens differently between `open(path, "w")` and `open(path, "a")` if `path` already has content?
2. Why does a `with` block close the file even when an exception happens partway through?
3. A script reads a file assuming one encoding, but the file was saved with a different one. What are the two possible outcomes, and why is one more dangerous than the other?
4. When would iterating a file object directly, one line at a time, be a better choice than calling `read()` on the whole thing?
5. Why does a CSV file need to be opened with an empty newline argument, and what goes wrong on disk if it is left out?
6. What is the difference between what the two file-writing JSON functions do and what the two string-returning ones do?
7. Why is a path object generally a steadier choice than building a path by joining strings with a slash?
8. A program wraps file code in `try`/`except` but has no `with` block and no `finally`. If an error is caught, is the file guaranteed to be closed?

<details>
<summary>Answers</summary>

1. `"w"` erases existing content on open; `"a"` leaves it untouched and writes only at the end.
2. A `with` block closes no matter how the block ends: normal completion, an early `return`, or an exception, the same guarantee as `try`/`finally`.
3. Either Python raises a decode error, since the bytes are invalid under the assumed encoding, or the read succeeds with garbled text, since the bytes are also valid under the wrong one. The second is worse, since nothing crashes.
4. When the file might be large, or only one line needs attention at a time; iterating never holds much more than one line in memory, while `read()` loads the whole file first.
5. Text mode's newline translation and the CSV module's own would otherwise both run on the same bytes, adding a line ending on write and mishandling a newline inside a quoted field. The empty argument turns text mode's translation off and lets the CSV code manage line endings alone.
6. One pair writes serialized data into an already-open file and reads one back into values; the other does the same against a plain string, taking or returning a string instead of a file.
7. A path object joins segments with an operator that gives the correct separator for whatever platform the code runs on, and exposes operations a bare string needs manual slicing for, like a name or a suffix.
8. No. Catching the error stops the crash but does not run the close step; the file stays open unless cleanup is arranged with `with` or `finally`.

</details>
