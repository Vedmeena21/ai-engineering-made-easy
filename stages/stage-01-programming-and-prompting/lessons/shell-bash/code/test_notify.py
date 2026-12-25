"""Tests for notify.sh and buggy_notify.sh.

Each script is run as a real subprocess with bash, the same way a cron job
or a CI step would run it, so the exit code and output are checked for
real rather than assumed from reading the script text.
"""
import os
import subprocess
import unittest

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
NOTIFY = os.path.join(CODE_DIR, "notify.sh")
BUGGY_NOTIFY = os.path.join(CODE_DIR, "buggy_notify.sh")
LOG_PATH = os.path.join(CODE_DIR, "notify.log")


def run_script(path, args, env_overrides=None, unset=()):
    env = os.environ.copy()
    for key in unset:
        env.pop(key, None)
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        ["bash", path, *args],
        cwd=CODE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


class NotifyScriptTests(unittest.TestCase):
    def tearDown(self):
        if os.path.exists(LOG_PATH):
            os.remove(LOG_PATH)

    def test_notify_fails_when_key_unset(self):
        result = run_script(NOTIFY, ["build passed"], unset=("NOTIFY_API_KEY",))
        self.assertEqual(result.returncode, 1)
        self.assertIn("NOTIFY_API_KEY", result.stderr)
        self.assertFalse(os.path.exists(LOG_PATH))

    def test_notify_fails_when_message_missing(self):
        result = run_script(
            NOTIFY, [], env_overrides={"NOTIFY_API_KEY": "abc123"}
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("no message", result.stderr)

    def test_notify_succeeds_when_key_and_message_present(self):
        result = run_script(
            NOTIFY, ["build passed"], env_overrides={"NOTIFY_API_KEY": "abc123"}
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("notification sent", result.stdout)
        with open(LOG_PATH) as handle:
            contents = handle.read()
        self.assertIn("build passed", contents)
        # the fixed script never writes the key itself to the log
        self.assertNotIn("abc123", contents)

    def test_buggy_notify_exits_zero_even_with_no_key(self):
        result = run_script(BUGGY_NOTIFY, ["build passed"], unset=("NOTIFY_API_KEY",))
        self.assertEqual(result.returncode, 0)
        with open(LOG_PATH) as handle:
            contents = handle.read()
        # the bug: the log line is written with the key slot left blank,
        # and the script still reports success
        self.assertIn("key=)", contents)


if __name__ == "__main__":
    unittest.main()
