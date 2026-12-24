# File handling worked example

Stdlib only (`csv`, `os`, `tempfile`). No API key, no network call.

## What it does

`file_handling_demo.py` counts how many lines in a small event log mention
`start`, `stop`, or `warn`, then writes those counts out two ways, each with
a buggy version next to a fixed one:

- **Summary writer** — the buggy version opens the output file in `"a"`
  mode and never writes a newline, so running the script twice piles the
  old counts and the new counts onto one run-on line. The fixed version
  uses `"w"` (replaces the file each run) and writes `"\n"` after each
  count.
- **CSV writer** — the buggy version opens the file with
  `newline="\r\n"`, which stands in for what a Windows machine's default
  text mode does on its own (every `"\n"` written becomes `"\r\n"`).
  Stacked on top of `csv.writer`'s own `"\r\n"` line terminator, every row
  ends in a doubled `"\r\r\n"` on disk, and a field with an embedded
  newline comes back corrupted when read with a plain `csv.reader`. The
  fixed version opens with `newline=""`, which hands all newline handling
  to the `csv` module and writes each row's terminator exactly once.
- **Safe read** — `read_summary_safely(path)` shows the failure that
  happens before any mode or newline choice matters: `open()` itself
  raising `FileNotFoundError` because the path is not there. It is
  called once on a summary file that exists and once on a path inside
  the same temp directory that was never written, and catches
  `FileNotFoundError` specifically (not a bare `except`) to return a
  plain message instead of letting the script crash. The message reports
  only the filename (`os.path.basename(path)`), not the full path, since
  the full path is a machine-specific temp directory that differs on
  every run.
- **seek() / tell() / "r+"** — `demo_seek_tell(path)` writes a two-line
  file, reopens it in `"r+"` (read and write without truncating), reads
  the first line, calls `tell()` to show where the cursor landed, then
  `seek(0)` to jump back to the start and overwrite one character there.
  `"r+"` overwrites in place rather than truncating the file, so the
  rest of the content survives untouched.
- **pathlib** — `demo_pathlib_read_write(work_dir)` does the same basic
  read/write the rest of this module does with `open()`, but through
  `pathlib.Path`: builds a path with the `/` operator, reads its `.name`
  and `.suffix`, then writes and reads the file back with
  `Path.write_text()` / `Path.read_text()` instead of an `open()` call.

## Run it

```
python3 -B file_handling_demo.py
```

Runs entirely inside a `tempfile.TemporaryDirectory()` and prints the
buggy and fixed output side by side; nothing is left on disk afterward.

Sample output:

```
--- summary_buggy.txt after running twice ---
'start=2stop=1warn=2start=2stop=1warn=2'
--- summary_fixed.txt after running twice ---
'start=2\nstop=1\nwarn=2\n'
--- rows_buggy.csv raw bytes (watch for \r\r\n) ---
b'alice,"start,ok"\r\r\nbob,"line one\r\nline two"\r\r\n'
--- rows_fixed.csv raw bytes ---
b'alice,"start,ok"\r\n...
--- read_summary_safely on a file that exists ---
'start=2\nstop=1\nwarn=2\n'
--- read_summary_safely on a path that does not exist ---
'no summary file named does_not_exist.txt'
--- demo_seek_tell: first line, tell() position, file after overwrite ---
'AAAA\n' 5 'ZAAA\nBBBB\n'
--- demo_pathlib_read_write: .name, .suffix, contents ---
pathlib_demo.txt .txt 'hello from pathlib\n'
```

## Run the tests

```
python3 -B -m unittest
```

12 tests, all passing. Every test opens its own `tempfile.TemporaryDirectory()`
and never writes to a fixed path, so no `__pycache__` or temp file survives
a run. Tests cover: event counting, the buggy-vs-fixed summary writer
(rerun duplication and run-on lines vs a clean replace with one line per
count), the buggy-vs-fixed CSV writer (doubled `\r` and a corrupted
embedded-newline field vs a clean round trip), `read_summary_safely` on
both a file that exists and a path that does not (checking the message
names only the filename, never the full temp path), `demo_seek_tell`'s
cursor position and in-place overwrite, and `demo_pathlib_read_write`'s
`.name`/`.suffix` and read/write round trip.
