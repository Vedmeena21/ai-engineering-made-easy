# Code execution demo

Standard library only, no API key, no model. Needs a POSIX system. Tested on macOS only (Python 3.14.7), not on Linux.

**This runner is not a security boundary.** The code it runs can read, change or delete your files and use the network. Never give it hostile code.

Run the tests:

    cd code
    python3 -m unittest -v

Real output (last lines):

```
Ran 18 tests in 13.830s

OK
```

Run the demo:

    python3 run_code.py

Real output, also in demo_output.txt:

```
normal sum               ok            5050
a bug                    error         ZeroDivisionError: division by zero
endless wait             timeout
endless printing         output_limit  100 characters kept
sleep, CPU limit 1s      ok            woke
busy loop, CPU limit 1s  cpu_limit
file too big             error         OSError: [Errno 27] File too large
secret in parent         ok            None
helper process           ok            gone after the run
NOT a sandbox            ok            read from outside the workspace
limits refused here: RLIMIT_AS
```

Files: run_code.py (the runner and scripted snippets) and test_run_code.py (18 tests).
