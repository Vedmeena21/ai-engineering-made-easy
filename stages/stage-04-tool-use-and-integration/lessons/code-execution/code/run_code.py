"""Run model-written Python in a child process with limits. Stdlib only, POSIX only.

WARNING: this stops runaway programs only. It is NOT a security boundary.
The child runs as your user, can read and change your files and can use the network.
Do not give it hostile code.
"""
import os
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

# Sets limits on its own process, reports the refused ones, then becomes the program.
LAUNCHER = """
import os, resource, sys
report, cpu, fsize, memory = (int(x) for x in sys.argv[1:])
refused = []
for name, soft, hard in (("RLIMIT_CPU", cpu, cpu + 1),
                         ("RLIMIT_FSIZE", fsize, fsize),
                         ("RLIMIT_AS", memory, memory)):
    try:
        resource.setrlimit(getattr(resource, name), (soft, hard))
    except (AttributeError, ValueError, OSError):
        refused.append(name)
os.write(report, ",".join(refused).encode())
os.close(report)
os.execv(sys.executable, [sys.executable, "-I", "-X", "utf8", "main.py"])
"""


@dataclass
class Result:
    status: str           # ok, error, timeout, cpu_limit or output_limit
    exit_code: int        # negative means ended by that signal
    stdout: str
    stderr: str
    truncated: bool       # True if output was cut at the cap
    refused_limits: list  # limits this operating system would not set


def kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # group already gone (macOS can answer PermissionError)


def run_code(code, seconds=5.0, max_bytes=2000, cpu_seconds=2,
             file_bytes=1_000_000, memory_bytes=1_000_000_000):
    with tempfile.TemporaryDirectory() as workdir:  # fresh, removed on exit
        Path(workdir, "main.py").write_text(code, encoding="utf-8")
        env = {"PATH": os.defpath, "HOME": workdir, "TMPDIR": workdir}  # nothing inherited
        report_read, report_write = os.pipe()
        limits = [report_write, cpu_seconds, file_bytes, memory_bytes]
        proc = subprocess.Popen(
            [sys.executable, "-I", "-c", LAUNCHER, *map(str, limits)],
            cwd=workdir, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            pass_fds=[report_write],
            start_new_session=True)  # own process group, so helpers can be killed too
        os.close(report_write)
        try:
            output, stopped = collect(proc, seconds, max_bytes)
        finally:
            kill_group(proc.pid)
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()
            refused = os.read(report_read, 200).decode()
            os.close(report_read)

    status = stopped
    if status is None:
        if proc.returncode == 0:
            status = "ok"
        elif proc.returncode == -signal.SIGXCPU:
            status = "cpu_limit"
        else:
            status = "error"
    out, err = (output[name].decode("utf-8", "replace") for name in ("out", "err"))
    return Result(status, proc.returncode, out, err, stopped == "output_limit",
                  refused.split(",") if refused else [])


def collect(proc, seconds, max_bytes):
    """Read both pipes as data arrives, keeping at most max_bytes of each."""
    output = {"out": bytearray(), "err": bytearray()}
    deadline = time.monotonic() + seconds
    exited = False
    with selectors.DefaultSelector() as pipes:
        pipes.register(proc.stdout, selectors.EVENT_READ, "out")
        pipes.register(proc.stderr, selectors.EVENT_READ, "err")
        while True:
            if not exited and proc.poll() is not None:
                exited = True
                kill_group(proc.pid)  # leftover helpers would hold the pipes open
            if exited and not pipes.get_map():
                return output, None
            if time.monotonic() >= deadline:
                return output, None if exited else "timeout"
            if not pipes.get_map():
                time.sleep(0.02)  # pipes closed but the child is still running
                continue
            for key, _ in pipes.select(timeout=0.02):
                chunk = os.read(key.fd, 4096)
                if not chunk:
                    pipes.unregister(key.fileobj)
                    continue
                room = max_bytes - len(output[key.data])
                output[key.data] += chunk[:room]
                if len(chunk) > room:
                    return output, "output_limit"


def scripted_model():
    """Stands in for a model: the same snippets every time."""
    yield "normal sum", "print(sum(range(101)))", {}
    yield "a bug", "print(1 / 0)", {}
    yield "endless wait", "import time\ntime.sleep(30)", {"seconds": 1}
    yield "endless printing", "while True:\n    print('spam')", {"max_bytes": 100}
    yield "sleep, CPU limit 1s", "import time\ntime.sleep(1.5)\nprint('woke')", {"cpu_seconds": 1}
    yield "busy loop, CPU limit 1s", "while True:\n    pass", {"cpu_seconds": 1, "seconds": 20}
    yield "file too big", "with open('big', 'wb') as f:\n    f.write(b'x' * 5000)", {"file_bytes": 1000}
    yield "secret in parent", "import os\nprint(os.environ.get('DEMO_SECRET'))", {}


HELPER = """
import subprocess, sys
helper = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(5)"])
print(helper.pid)
"""


def is_running(pid, wait=2.0):
    """False once the process has gone, checking for up to `wait` seconds."""
    end = time.monotonic() + wait
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)  # signal 0 only asks whether the process exists
        except ProcessLookupError:
            return False
        time.sleep(0.02)
    return True


def show(label, result):
    text = result.stdout.strip() or (result.stderr.strip().splitlines() or [""])[-1]
    if result.truncated:
        text = f"{len(result.stdout)} characters kept"
    print(f"{label:<24} {result.status:<13} {text}".rstrip())


def main():
    os.environ["DEMO_SECRET"] = "not-a-real-secret"  # made up for the probe
    for label, code, options in scripted_model():
        result = run_code(code, **options)
        show(label, result)
    del os.environ["DEMO_SECRET"]

    result = run_code(HELPER)
    left = "still running" if is_running(int(result.stdout)) else "gone"
    print(f"{'helper process':<24} {result.status:<13} {left} after the run")

    # Probe: the demo makes its own marker file outside the workspace.
    with tempfile.TemporaryDirectory() as outside:
        marker = Path(outside, "marker.txt")
        marker.write_text("read from outside the workspace")
        show("NOT a sandbox", run_code(f"print(open({str(marker)!r}).read())"))

    print("limits refused here:", ", ".join(result.refused_limits) or "none")


if __name__ == "__main__":
    main()
