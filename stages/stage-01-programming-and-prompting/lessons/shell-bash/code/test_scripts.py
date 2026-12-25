"""Tests for pipeline_demo.sh, control_flow_demo.sh and safety_flags_demo.sh.

Each script is run as a real bash subprocess and its output and exit code
are checked. The scripts work in their own temp folders, so nothing is left
behind in this folder.
"""
import os
import subprocess
import unittest

CODE_DIR = os.path.dirname(os.path.abspath(__file__))


def run(script, *args):
    return subprocess.run(
        ["bash", os.path.join(CODE_DIR, script), *args],
        cwd=CODE_DIR,
        capture_output=True,
        text=True,
    )


class PipelineTests(unittest.TestCase):
    def test_pipe_counts_and_ranks(self):
        result = run("pipeline_demo.sh")
        self.assertEqual(result.returncode, 0)
        lines = [l.strip() for l in result.stdout.splitlines()]
        self.assertIn("4", lines)  # four lines contain "build"
        self.assertIn("3 build passed", lines)
        # ranked: the most common message comes first after the heading
        start = lines.index("most common messages:")
        self.assertEqual(lines[start + 1], "3 build passed")


class ControlFlowTests(unittest.TestCase):
    def test_and_or_and_redirects(self):
        result = run("control_flow_demo.sh")
        self.assertEqual(result.returncode, 0)
        out = result.stdout
        self.assertEqual(out.count("second step ran"), 1)  # only after success
        self.assertIn("fallback ran", out)
        self.assertIn("captured: error: NOTIFY_API_KEY is not set", out)
        self.assertIn("exit code was 1 and nothing was printed", out)
        self.assertFalse(os.path.exists(os.path.join(CODE_DIR, "notify.log")))


class SafetyFlagTests(unittest.TestCase):
    def test_without_set_e_failure_is_ignored(self):
        result = run("safety_flags_demo.sh", "loose")
        self.assertEqual(result.returncode, 0)
        self.assertIn("backup complete", result.stdout)
        self.assertIn("No such file", result.stderr)

    def test_set_e_stops_at_first_failure(self):
        result = run("safety_flags_demo.sh", "errexit")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("backup complete", result.stdout)

    def test_set_u_catches_unset_variable(self):
        strict = run("safety_flags_demo.sh", "nounset")
        self.assertNotEqual(strict.returncode, 0)
        self.assertIn("unbound variable", strict.stderr)
        loose = run("safety_flags_demo.sh", "nounset-off")
        self.assertEqual(loose.returncode, 0)
        self.assertIn("would delete: /old", loose.stdout)

    def test_pipefail_reports_failed_stage(self):
        off = run("safety_flags_demo.sh", "pipefail-off")
        on = run("safety_flags_demo.sh", "pipefail")
        self.assertIn("pipe exit status: 0", off.stdout)
        self.assertIn("pipe exit status: 1", on.stdout)


if __name__ == "__main__":
    unittest.main()
