# Shell / bash basics - worked example code

Two versions of a small notification script, used to show why checking
inputs and exit codes matters.

- `buggy_notify.sh` - reads `NOTIFY_API_KEY` from the environment and an
  argument for the message, but never checks either one. It always exits
  `0`, even when the key was never set, so a caller watching `$?` has no
  way to notice the problem.
- `notify.sh` - the fixed version. It captures `$1` into a quoted
  variable right away, checks that `NOTIFY_API_KEY` is set and that a
  message was given, and exits `1` with an error on standard error if
  either check fails. Only then does it do the real work (here, an
  `echo` stands in for an actual network call) and append a line to
  `notify.log`.

## Running them directly

```bash
unset NOTIFY_API_KEY
./buggy_notify.sh "build passed"; echo $?     # prints "notification sent", exit 0
./notify.sh "build passed"; echo $?           # prints the error to stderr, exit 1

export NOTIFY_API_KEY=abc123
./notify.sh "build passed"; echo $?           # appends to notify.log, exit 0
```

## More demos

Each of these builds its own temp folder and removes it on exit.

- `pipeline_demo.sh` - a real pipe: `grep ... | wc -l` counts matching
  log lines, and `cut | sort | uniq -c | sort -rn` ranks messages.
- `control_flow_demo.sh` - runs `notify.sh` with `&&` (second step only
  on success), `||` (fallback on failure), `2>&1` (errors down the same
  pipe as normal output) and `> /dev/null 2>&1` (discard everything, keep
  the exit code).
- `safety_flags_demo.sh MODE` - `loose` vs `errexit` shows a failed `cp`
  being ignored (and "backup complete" printed anyway) versus `set -e`
  stopping at once. `nounset` vs `nounset-off` shows `set -u` catching a
  mistyped variable name. `pipefail` vs `pipefail-off` shows the pipe's
  exit status (`$?`) turning from 0 to 1 when an early stage fails.

```bash
./pipeline_demo.sh
./control_flow_demo.sh
./safety_flags_demo.sh loose; echo $?
./safety_flags_demo.sh errexit; echo $?
```

## Tests

`test_scripts.py` runs the three demo scripts the same way and checks
their output and exit codes. `test_notify.py` runs both notify scripts as real subprocesses with different
environments and arguments, and checks their exit codes, stdout/stderr,
and the contents of `notify.log`.

```bash
python3 -B -m unittest -v
```

Each test cleans up the `notify.log` file it created, so nothing from a
run is left behind in this folder.
