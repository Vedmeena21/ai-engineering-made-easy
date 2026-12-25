# Code Execution (Sandboxed)

## The idea in a paragraph

A code-running tool turns text written by a model into actions on a real computer. That text may simply be wrong, or it may have been steered by hostile content the model read, such as a web page or a document. So the program is treated as untrusted, even when the person asking is honest. Safety does not come only from reading the code first or from asking the model to behave. It comes from deciding, before the run, what the process can reach and how much it may consume, having something outside the program enforce that decision, and treating whatever comes back as data from a stranger. This lesson builds a small Python runner that stops programs that run too long or print too much, caps the size of each file, and does not pass your environment variables on to the program. **That runner is not a security boundary.** Its code runs as your user, can read, change or delete your files and can use the network. It does not prevent accidental damage, so never give it hostile code.

## How it works

### Five separate questions

Answering one says nothing about the others.

| Question | Typical controls | What goes wrong without them |
|---|---|---|
| What can it reach? | isolation boundary, filesystem view, network policy | damaged files, stolen data |
| How much can it use? | wall-clock time, CPU, memory, file size, process count, disk, output size | a loop or a huge allocation takes the machine down |
| What does it already hold? | environment, open files, credentials, mounted data | anything present can be read and, with a way out, sent |
| What survives the run? | throwaway workspace, process cleanup | one run affects the next |
| What comes back? | size cap, decoding, careful handling | the result misleads the model or another system |

### Isolation levels

"Sandbox" covers very different things. Roughly from weakest to strongest:

1. **Same process.** Running the code with `eval` or `exec`, perhaps with some built-in names removed or some words blocked. This is not a boundary, because the code shares memory and privileges with your program.
2. **Child process.** Separate memory and something you can kill, but the same user, files and network. It keeps crashes and runaway loops away from your program, and does little else.
3. **Child process with operating system restrictions.** A separate unprivileged user, a filter on system calls, rules about which paths may be opened, separate namespaces. The host kernel still serves every call that is allowed.
4. **Container.** Namespaces limit what the program can see, control groups limit what it can consume, and privileges are trimmed. It still shares the host kernel, and it gets memory or CPU caps only if you configure them.
5. **User-space kernel.** The program's system calls are served by an intermediate kernel, which itself has a narrow opening to the host.
6. **Virtual machine or microVM.** The program gets its own guest kernel behind hardware virtualisation. A microVM offers a smaller set of virtual devices.

Stronger levels tend to cost more in start time, compatibility or effort. No level is completely safe, since each relies on some trusted code that can have bugs, so layers are stacked. Isolation also does not fix a broad file mount, extra privileges, a mistake in the service that manages the sandboxes, hardware side channels, or access you gave the program on purpose. Whether a container is enough depends on the threat model.

For code you do not trust, a reasonable starting point is a container or microVM with no network, a non-root user with extra privileges dropped, a read-only root filesystem with one writable scratch area, caps on memory, CPU and process count, no credentials inside, and disposal after the run. Asking a person to approve consequential actions is a useful extra layer, not a replacement for containment.

### Limits on time and resources

A **wall-clock timeout** is enforced by the parent and bounds only how long the run lasts. It catches a program that loops and one that sleeps or waits.

A **CPU time limit** counts processor seconds. A sleeping program uses almost none, so this limit alone never stops it. A **file size limit** caps each file the process writes, not the total across files. An **address space limit** makes large allocations fail, where the operating system accepts it. A limit on the number of processes exists too, but on Linux it is counted per user rather than per run, which makes it awkward for this job.

The CPU, file size and address space limits are inherited by children, and each child gets its own allowance. They are not one shared budget for the whole tree. A shared budget needs a control group or an outer container or virtual machine. Behaviour also differs between operating systems. On the macOS machine used for this lesson the address space limit was refused, so **the demo does not cap memory there**. Linux was not tested.

### Filesystem and network

Give every run a fresh directory, make it the working directory, and delete it afterwards. Under stronger isolation, expose only what the task needs, read-only where possible.

A working directory is only a starting point: a plain child process can still open any absolute path that its user can open, so a temporary directory only keeps the files of a well-behaved program together. If you add your own path checks, resolve links before judging where a path points.

For the network, default to none. If something must be reachable, list it, and remember that allowing a destination also allows whatever that destination can do, including receiving your data. The network policy has to be enforced outside the program, by the container, virtual machine or host firewall. The runner below has no network restriction at all.

### Secrets and environment

A child process inherits the parent's whole environment unless you pass a different one, and environments often hold API keys. Build a small one from nothing instead of copying yours and deleting the names you remember.

A clean environment is not enough by itself. Code running as your user can still read credential files that user can read, and some systems also let it inspect the environment of your other processes, including the parent. Keeping credentials outside the sandbox entirely is stronger than trying to hide them inside it. If the run truly needs an identity, give it a narrow, short-lived one.

### Output is untrusted

Whatever the program prints is collected by the parent. If the parent captures everything and trims later, a program that prints forever can exhaust the parent's memory even though the child is limited. Cap the output while reading it, and say when it was cut.

The content is untrusted too. It may contain instructions aimed at the model, secrets the code managed to read, markup or shell commands. Never pass it to a shell, `eval`, a database query or a web page without the handling that destination needs. When you return it to the model, mark it clearly as data. That lowers the risk that the model obeys it but does not remove it.

A useful reply to the model holds the status, the exit code, both capped streams and the truncation flag, so the model can correct an error on a retry. In the runner here each call starts fresh: variables and files do not carry over. Some hosted tools keep state, so check.

## A small version in code

The file `run_code.py` uses only modules that ship with Python and needs a POSIX system. The code was tested on macOS only, not on Linux. It uses no model and no network access of its own; a short list of scripted snippets stands in for the model. **It guards against runaway programs, not against an attacker or a script that deletes your files.**

The blocks below are excerpts from that file. There, `seconds` is the time limit, `max_bytes` caps each stream, `collect` reads the output and `kill_group` kills the child's process group.

The first piece is a tiny launcher. It sets limits on its own process, reports any the system refused, and then replaces itself with the program.

```python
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
```

A refused limit is recorded rather than ignored, so the caller can see which protection is missing. The report uses a separate pipe, outside the program's output. Next, the parent sets up the run.

```python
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
```

The parent passes only three environment entries, all chosen by it, though Python or the system may add a few of its own. The `-I` flag starts Python in isolated mode, so it ignores Python's own environment settings and your personal packages. That is tidiness, not confinement. `start_new_session=True` gives the child its own process group. Cleanup sits in a `finally` block.

```python
        try:
            output, stopped = collect(proc, seconds, max_bytes)
        finally:
            kill_group(proc.pid)
            proc.wait()
```

The reading loop is where the time limit and the output cap live.

```python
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
```

Each stream keeps only its first part, so a final error message can be lost. A program that closes both pipes and sleeps is still caught, because the deadline is checked on every pass.

The result carries a status (`ok`, `error`, `timeout`, `cpu_limit` or `output_limit`), the exit code, both captured streams, a truncation flag and the refused limits.

### Probing it

The `main` function runs the scripted snippets, checks that a helper process is gone after its run, and then asks a program to read a harmless marker file it created outside the workspace.

```python
    with tempfile.TemporaryDirectory() as outside:
        marker = Path(outside, "marker.txt")
        marker.write_text("read from outside the workspace")
        show("NOT a sandbox", run_code(f"print(open({str(marker)!r}).read())"))
```

Run `python3 run_code.py` in the `code` folder. This is the output from a run on the macOS machine:

```text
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

The child prints `None` for the made-up secret set in the parent, which shows only that it was not inherited. The marker outside the workspace is read without difficulty, the plainest sign that this is not a sandbox.

One warning about the file size probe. The probe writes inside a `with` block, so the failure surfaces as an exception and the status is `error`. A program that writes without closing its file can have the write cut short, finish with status `ok`, and leave only a message in the error output. Do not treat `ok` as proof that every write succeeded.

The tests are in `test_run_code.py`. Run them with `python3 -m unittest` from the same folder. They report `Ran 18 tests` and `OK`. They cover the runner and also how the standard `subprocess` calls behave on their own.

### What a subprocess with a timeout does not give you

The shortest version is one call to `subprocess.run` with a timeout. On timeout it does kill its direct child. The tests show the gaps in this and in related standard calls:

- A helper process started by the child keeps running after the timeout.
- If the child has exited but a helper still holds the output pipe open, `run` keeps waiting. With a timeout, it raises if the pipe is still held when the time is up. Without one, it waits until the helper closes the pipe.
- Writing the steps yourself does not fix this automatically: if you kill the child and then call `communicate`, it still waits for a helper that holds the pipe.
- A timeout passed to `communicate` raises an exception but kills nothing.

A timeout also says nothing about files, network, memory, disk or output. The group kill used here is better but still incomplete: a descendant that moves itself into another session would escape it.

## Where it goes wrong

1. Treating a timeout, a temporary directory or a virtual environment as a sandbox.
2. Filtering words or imports and then calling `exec` safe.
3. Assuming a container is automatically limited and cut off from the network.
4. Passing the parent's full environment to the child.
5. Capturing all output first and truncating it afterwards.
6. Killing the direct child and forgetting its helpers.
7. Assuming a limit that works on one operating system works on another, or ignoring a refused one.
8. Treating a printed result as trustworthy because your own tool produced it.

## Check yourself

1. Why is model-written code untrusted even when the user is honest?

<details>
<summary>Answer</summary>

The model can make mistakes or be steered by hostile content it has read.

</details>

2. What does a wall-clock timeout bound, and what does it leave open?

<details>
<summary>Answer</summary>

Only the duration of the run. It does not restrict files, network, memory, disk or output.

</details>

3. Why can a CPU time limit miss a hung program?

<details>
<summary>Answer</summary>

A sleeping or waiting program uses almost no processor time.

</details>

4. Why start the run in its own process group?

<details>
<summary>Answer</summary>

So helpers it started can be killed with it. A descendant that moves to another session still escapes.

</details>

5. Why cap output while reading rather than after?

<details>
<summary>Answer</summary>

Otherwise the parent holds all of it in memory first.

</details>

6. What does a container share with its host that a microVM does not?

<details>
<summary>Answer</summary>

The kernel.

</details>

7. A file write exceeds the size limit. Can the run still report `ok`?

<details>
<summary>Answer</summary>

Yes. If the file is not closed properly the write can be cut short while the program carries on.

</details>
