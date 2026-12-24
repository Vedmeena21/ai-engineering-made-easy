"""Tests for file_handling_demo.py.

Every test works inside a fresh tempfile.TemporaryDirectory() and never
touches a fixed path, so nothing is left behind on disk.
"""

import csv
import os
import tempfile
import unittest

import file_handling_demo as demo


class CountEventsTest(unittest.TestCase):
    def test_counts_each_kind(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "events.log")
            with open(log_path, "w", encoding="utf-8") as handle:
                handle.write(demo.SAMPLE_LOG)

            counts = demo.count_events(log_path)

            self.assertEqual(counts, {"start": 2, "stop": 1, "warn": 2})


class SummaryWriterTest(unittest.TestCase):
    def test_buggy_writer_duplicates_on_rerun_and_runs_lines_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary_path = os.path.join(tmp, "summary.txt")
            counts = {"start": 2, "stop": 1}

            demo.write_summary_buggy(counts, summary_path)
            demo.write_summary_buggy(counts, summary_path)  # rerun

            with open(summary_path, encoding="utf-8") as handle:
                text = handle.read()

            # no newlines at all: everything landed on one run-on line
            self.assertNotIn("\n", text)
            # the first run's counts are still in there alongside the second
            self.assertEqual(text.count("start=2"), 2)
            self.assertEqual(text.count("stop=1"), 2)

    def test_fixed_writer_replaces_file_and_keeps_one_count_per_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary_path = os.path.join(tmp, "summary.txt")
            counts = {"start": 2, "stop": 1}

            demo.write_summary_fixed(counts, summary_path)
            demo.write_summary_fixed(counts, summary_path)  # rerun

            with open(summary_path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()

            # rerunning did not pile up a second copy
            self.assertEqual(lines, ["start=2", "stop=1"])


class CsvNewlineTest(unittest.TestCase):
    ROWS = [["alice", "start,ok"], ["bob", "line one\nline two"]]

    def test_buggy_write_doubles_the_carriage_return(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "rows.csv")
            demo.write_csv_rows_buggy(self.ROWS, csv_path)

            with open(csv_path, "rb") as handle:
                raw = handle.read()

            # the stacked translation leaves a doubled "\r" before "\n"
            self.assertIn(b"\r\r\n", raw)

    def test_fixed_write_has_no_doubled_carriage_return(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "rows.csv")
            demo.write_csv_rows_fixed(self.ROWS, csv_path)

            with open(csv_path, "rb") as handle:
                raw = handle.read()

            self.assertNotIn(b"\r\r\n", raw)
            # csv's own line terminator is still there, once
            self.assertIn(b"\r\n", raw)

    def test_fixed_write_round_trips_an_embedded_newline_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "rows.csv")
            demo.write_csv_rows_fixed(self.ROWS, csv_path)

            rows_back = demo.read_csv_rows(csv_path)

            self.assertEqual(rows_back, self.ROWS)

    def test_buggy_write_corrupts_the_embedded_newline_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "rows.csv")
            demo.write_csv_rows_buggy(self.ROWS, csv_path)

            rows_back = demo.read_csv_rows(csv_path)

            # reading it back with the standard csv.reader no longer
            # matches what was written, because the doubled "\r" broke
            # the embedded-newline field's quoting
            self.assertNotEqual(rows_back, self.ROWS)


class ReadSummarySafelyTest(unittest.TestCase):
    def test_reads_a_file_that_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary_path = os.path.join(tmp, "summary.txt")
            with open(summary_path, "w", encoding="utf-8") as handle:
                handle.write("start=2\nstop=1\n")

            result = demo.read_summary_safely(summary_path)

            self.assertEqual(result, "start=2\nstop=1\n")

    def test_missing_file_returns_message_instead_of_raising(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_path = os.path.join(tmp, "does_not_exist.txt")

            result = demo.read_summary_safely(missing_path)

            self.assertNotEqual(result, None)
            # only the filename is reported, never the full machine-specific
            # temp path, so this message is the same on every machine
            self.assertIn("does_not_exist.txt", result)
            self.assertNotIn(tmp, result)
            self.assertIn("no summary file", result)


class SeekTellTest(unittest.TestCase):
    def test_seek_and_tell_overwrite_the_first_character_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "seek_tell.txt")

            first_line, position_after_first_line, contents_after = (
                demo.demo_seek_tell(path)
            )

            # "AAAA\n" is 5 characters, so tell() right after reading it
            # reports the cursor sitting at offset 5
            self.assertEqual(first_line, "AAAA\n")
            self.assertEqual(position_after_first_line, 5)
            # seek(0) plus a one-character write overwrote only the very
            # first byte; "r+" does not truncate, so the rest survives
            self.assertEqual(contents_after, "ZAAA\nBBBB\n")


class PathlibReadWriteTest(unittest.TestCase):
    def test_builds_path_and_round_trips_text_with_pathlib(self):
        with tempfile.TemporaryDirectory() as tmp:
            name, suffix, contents = demo.demo_pathlib_read_write(tmp)

            self.assertEqual(name, "pathlib_demo.txt")
            self.assertEqual(suffix, ".txt")
            self.assertEqual(contents, "hello from pathlib\n")


class RunDemoTest(unittest.TestCase):
    def test_run_demo_produces_expected_contrast(self):
        with tempfile.TemporaryDirectory() as tmp:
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
            ) = demo.run_demo(tmp)

            self.assertNotIn("\n", buggy_summary)
            self.assertEqual(
                fixed_summary.splitlines(), ["start=2", "stop=1", "warn=2"]
            )
            self.assertIn(b"\r\r\n", buggy_csv)
            self.assertNotIn(b"\r\r\n", fixed_csv)
            self.assertEqual(found_message, fixed_summary)
            self.assertIn("no summary file", missing_message)
            self.assertEqual(seek_tell_first_line, "AAAA\n")
            self.assertEqual(seek_tell_position, 5)
            self.assertEqual(seek_tell_contents, "ZAAA\nBBBB\n")
            self.assertEqual(pathlib_name, "pathlib_demo.txt")
            self.assertEqual(pathlib_suffix, ".txt")
            self.assertEqual(pathlib_contents, "hello from pathlib\n")


if __name__ == "__main__":
    unittest.main()
