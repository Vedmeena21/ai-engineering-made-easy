"""Event log summarizer: a worked example of file handling pitfalls.

Reads a small text log of timed events, counts how many lines mention
each kind of event, and writes the counts to a summary file. Each step
has a deliberately buggy version next to a fixed version:

- the summary writer: wrong mode ("a" instead of "w") plus a missing
  newline, so rerunning the script piles counts onto one run-on line
- the CSV writer: missing newline="" when opening the file for csv.writer,
  which stacks text-mode newline translation on top of the csv module's
  own line terminator
- read_summary_safely: open() itself can fail before any mode or newline
  question matters, if the path just is not there. This shows catching
  that specific failure instead of letting the script crash.
- demo_seek_tell: seek() and tell() on a file opened in "r+", showing the
  cursor position after a read and an overwrite at a known offset.
- demo_pathlib_read_write: the same basic read/write this module does
  with open(), done instead with pathlib.Path.

Stdlib only (csv, os, pathlib, tempfile). No API key, no network call.
"""

import csv
import os
import tempfile
from pathlib import Path

EVENT_KINDS = ("start", "stop", "warn")

SAMPLE_LOG = """\
2026-01-03 09:15 start user=alice
2026-01-03 09:16 warn disk=low
2026-01-03 09:20 stop user=alice
2026-01-03 09:25 start user=bob
2026-01-03 09:40 warn disk=low
"""


def count_events(log_path):
    """Count how many lines in log_path mention each kind in EVENT_KINDS."""
    counts = {kind: 0 for kind in EVENT_KINDS}
    with open(log_path, encoding="utf-8") as handle:
        for line in handle:
            for kind in EVENT_KINDS:
                if kind in line:
                    counts[kind] += 1
    return counts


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


def read_csv_rows(csv_path):
    """Read a CSV file back into a list of row lists."""
    with open(csv_path, encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def read_summary_safely(path):
    """Try to open and read a summary file, without crashing if it is
    missing. open() can fail before any mode or newline choice matters,
    simply because the path does not exist, so FileNotFoundError is
    caught on its own (not a bare except) and turned into a plain
    message instead of an unhandled traceback."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except FileNotFoundError:
        # only the filename is reported, not the full path: the full path
        # is a machine-specific temp directory and would differ on every
        # run and every machine, so it is not something a reader can check
        return f"no summary file named {os.path.basename(path)}"


def demo_seek_tell(path):
    """Write a two-line file, then reopen it in "r+" to show seek() and
    tell(). Reads the first line, records the cursor position right after
    it with tell(), seeks back to the very start with seek(0), and
    overwrites one character there. "r+" overwrites in place rather than
    truncating, so the rest of the file survives untouched."""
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


def demo_pathlib_read_write(work_dir):
    """The same basic read/write count_events and write_summary_fixed do
    with open(), done instead with pathlib.Path: build a path with the /
    operator, read its .name and .suffix, then write and read it back with
    Path.write_text()/read_text() instead of an open() call."""
    directory = Path(work_dir)
    file_path = directory / "pathlib_demo.txt"
    name = file_path.name
    suffix = file_path.suffix
    file_path.write_text("hello from pathlib\n", encoding="utf-8")
    contents = file_path.read_text(encoding="utf-8")
    return name, suffix, contents


def run_demo(work_dir):
    """Run the log-to-summary pipeline once with the buggy writer and once
    with the fixed writer, twice each, and return both summary files' text
    plus both CSV files' raw bytes."""
    log_path = os.path.join(work_dir, "events.log")
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(SAMPLE_LOG)

    counts = count_events(log_path)

    buggy_summary = os.path.join(work_dir, "summary_buggy.txt")
    fixed_summary = os.path.join(work_dir, "summary_fixed.txt")
    for _ in range(2):  # simulate running the script twice
        write_summary_buggy(counts, buggy_summary)
        write_summary_fixed(counts, fixed_summary)

    rows = [["alice", "start,ok"], ["bob", "line one\nline two"]]
    buggy_csv = os.path.join(work_dir, "rows_buggy.csv")
    fixed_csv = os.path.join(work_dir, "rows_fixed.csv")
    write_csv_rows_buggy(rows, buggy_csv)
    write_csv_rows_fixed(rows, fixed_csv)

    with open(buggy_summary, encoding="utf-8") as handle:
        buggy_summary_text = handle.read()
    with open(fixed_summary, encoding="utf-8") as handle:
        fixed_summary_text = handle.read()
    with open(buggy_csv, "rb") as handle:
        buggy_csv_bytes = handle.read()
    with open(fixed_csv, "rb") as handle:
        fixed_csv_bytes = handle.read()

    found_message = read_summary_safely(fixed_summary)
    missing_path = os.path.join(work_dir, "does_not_exist.txt")
    missing_message = read_summary_safely(missing_path)

    seek_tell_path = os.path.join(work_dir, "seek_tell_demo.txt")
    first_line, position_after_first_line, seek_tell_contents = demo_seek_tell(
        seek_tell_path
    )

    pathlib_name, pathlib_suffix, pathlib_contents = demo_pathlib_read_write(
        work_dir
    )

    return (
        buggy_summary_text,
        fixed_summary_text,
        buggy_csv_bytes,
        fixed_csv_bytes,
        found_message,
        missing_message,
        first_line,
        position_after_first_line,
        seek_tell_contents,
        pathlib_name,
        pathlib_suffix,
        pathlib_contents,
    )


def main():
    with tempfile.TemporaryDirectory() as work_dir:
        (
            buggy_summary,
            fixed_summary,
            buggy_csv,
            fixed_csv,
            found_message,
            missing_message,
            seek_tell_first_line,
            seek_tell_position,
            seek_tell_contents,
            pathlib_name,
            pathlib_suffix,
            pathlib_contents,
        ) = run_demo(work_dir)

        print("--- summary_buggy.txt after running twice ---")
        print(repr(buggy_summary))
        print("--- summary_fixed.txt after running twice ---")
        print(repr(fixed_summary))
        print("--- rows_buggy.csv raw bytes (watch for \\r\\r\\n) ---")
        print(repr(buggy_csv))
        print("--- rows_fixed.csv raw bytes ---")
        print(repr(fixed_csv))
        print("--- read_summary_safely on a file that exists ---")
        print(repr(found_message))
        print("--- read_summary_safely on a path that does not exist ---")
        print(repr(missing_message))
        print("--- demo_seek_tell: first line, tell() position, file after overwrite ---")
        print(repr(seek_tell_first_line), seek_tell_position, repr(seek_tell_contents))
        print("--- demo_pathlib_read_write: .name, .suffix, contents ---")
        print(pathlib_name, pathlib_suffix, repr(pathlib_contents))


if __name__ == "__main__":
    main()
