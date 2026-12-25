import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from run_code import is_running, run_code

# A child that starts a short-lived helper sharing its output pipe.
SPAWN = """
import subprocess, sys, time
helper = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep({life})"])
print(helper.pid, flush=True)
time.sleep({stay})
"""


def stop(pid):
    """Kill a helper this test started, if it is still there."""
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class RunCodeTest(unittest.TestCase):
    def test_unclosed_write_cut_short_can_still_be_ok(self):
        r = run_code("open('big', 'wb').write(b'x' * 5000)\n"
                     "import os\nprint(os.path.getsize('big'))", file_bytes=1000)
        self.assertEqual((r.status, r.stdout), ("ok", "1000\n"))
        self.assertIn("File too large", r.stderr)

    def test_ok(self):
        r = run_code("print(2 + 3)")
        self.assertEqual((r.status, r.exit_code, r.stdout, r.truncated), ("ok", 0, "5\n", False))

    def test_error_keeps_stderr(self):
        r = run_code("raise ValueError('boom')")
        self.assertEqual((r.status, r.exit_code), ("error", 1))
        self.assertIn("ValueError: boom", r.stderr)

    def test_timeout_keeps_earlier_output(self):
        r = run_code("print('before', flush=True)\nimport time\ntime.sleep(30)", seconds=1)
        self.assertEqual((r.status, r.stdout), ("timeout", "before\n"))
        self.assertEqual(r.exit_code, -signal.SIGKILL)

    def test_timeout_when_pipes_are_closed(self):
        r = run_code("import os, time\nos.close(1)\nos.close(2)\ntime.sleep(30)", seconds=1)
        self.assertEqual(r.status, "timeout")

    def test_output_cap_on_each_stream(self):
        for stream in ("stdout", "stderr"):
            r = run_code(f"import sys\nwhile True:\n    sys.{stream}.write('x' * 1000)", max_bytes=50)
            self.assertEqual((r.status, r.truncated, getattr(r, stream)), ("output_limit", True, "x" * 50))

    def test_output_exactly_at_cap_is_not_truncated(self):
        r = run_code("print('x' * 49)", max_bytes=50)
        self.assertEqual((r.status, r.truncated, len(r.stdout)), ("ok", False, 50))

    def test_cpu_limit_stops_busy_loop_but_not_sleep(self):
        busy = run_code("while True:\n    pass", seconds=20, cpu_seconds=1)
        self.assertEqual((busy.status, busy.exit_code), ("cpu_limit", -signal.SIGXCPU))
        asleep = run_code("import time\ntime.sleep(1.5)", cpu_seconds=1)
        self.assertEqual(asleep.status, "ok")

    def test_file_size_limit_is_per_file_not_total(self):
        r = run_code("for n in 'abc':\n    open(n, 'wb').write(b'x' * 900)\nprint('ok')", file_bytes=1000)
        self.assertEqual(r.status, "ok")
        r = run_code("with open('big', 'wb') as f:\n    f.write(b'x' * 5000)", file_bytes=1000)
        self.assertEqual(r.status, "error")
        self.assertIn("File too large", r.stderr)

    def test_environment_is_not_inherited(self):
        os.environ["DEMO_SECRET"] = "made-up"
        self.addCleanup(os.environ.pop, "DEMO_SECRET", None)
        r = run_code("import os\nprint('DEMO_SECRET' in os.environ, "
                     "os.path.samefile(os.environ['HOME'], '.'))")
        self.assertEqual(r.stdout, "False True\n")

    def test_workspace_is_removed(self):
        r = run_code("import os\nopen('left.txt', 'w').write('x')\nprint(os.getcwd())")
        self.assertFalse(Path(r.stdout.strip()).exists())

    def test_not_a_security_boundary(self):
        with tempfile.TemporaryDirectory() as outside:
            marker = Path(outside, "marker.txt")
            marker.write_text("marker")
            r = run_code(f"print(open({str(marker)!r}).read())")
        self.assertEqual(r.stdout, "marker\n")

    def test_grandchild_killed_on_timeout(self):
        r = run_code(SPAWN.format(life=5, stay=30), seconds=1)
        pid = int(r.stdout)
        self.addCleanup(stop, pid)
        self.assertEqual(r.status, "timeout")
        self.assertFalse(is_running(pid))

    def test_grandchild_killed_on_normal_exit_without_delay(self):
        start = time.monotonic()
        r = run_code(SPAWN.format(life=5, stay=0), seconds=10)
        pid = int(r.stdout)
        self.addCleanup(stop, pid)
        self.assertLess(time.monotonic() - start, 4)
        self.assertEqual(r.status, "ok")
        self.assertFalse(is_running(pid))


class PlainSubprocessBehaviourTest(unittest.TestCase):
    """What the standard calls do without a process group. Helpers live a few seconds."""

    def command(self, life, stay):
        return [sys.executable, "-I", "-c", SPAWN.format(life=life, stay=stay)]

    def test_run_timeout_leaves_grandchild_running(self):
        start = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            subprocess.run(self.command(life=5, stay=30), capture_output=True, timeout=1)
        pid = int(caught.exception.stdout)
        self.addCleanup(stop, pid)
        self.assertLess(time.monotonic() - start, 4)  # run() did not wait for the helper
        self.assertTrue(is_running(pid, wait=0.2))

    def test_run_waits_on_held_pipe_after_child_has_exited(self):
        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            subprocess.run(self.command(life=5, stay=0), capture_output=True, timeout=1)
        self.addCleanup(stop, int(caught.exception.stdout))
        start = time.monotonic()
        done = subprocess.run(self.command(life=2, stay=0), capture_output=True)
        self.assertEqual(done.returncode, 0)
        self.assertGreater(time.monotonic() - start, 1.5)  # waited for the helper

    def test_kill_then_communicate_waits_for_grandchild(self):
        start = time.monotonic()
        with subprocess.Popen(self.command(life=3, stay=30), stdout=subprocess.PIPE) as proc:
            pid = int(proc.stdout.readline())
            self.addCleanup(stop, pid)
            proc.kill()
            proc.communicate()
        self.assertGreater(time.monotonic() - start, 2.5)

    def test_communicate_timeout_does_not_kill(self):
        with subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(5)"],
                              stdout=subprocess.PIPE) as proc:
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    proc.communicate(timeout=0.3)
                self.assertIsNone(proc.poll())
            finally:
                proc.kill()


if __name__ == "__main__":
    unittest.main()
