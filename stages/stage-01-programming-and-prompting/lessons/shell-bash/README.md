# Shell / Bash

## The idea in a paragraph

A shell is a program that reads a line of text, works out which program you meant, starts it, waits for it to end and then reads the next line. Bash is the most common one. Almost everything you do with AI tooling at the command line goes through it: starting a training run, calling a model from a script, running a nightly job, setting up a server. The shell has no special knowledge of any command. It only decides how programs are started and how they are connected to each other. Four ideas cover most of what you need: pipes join programs together, environment variables carry settings and secrets into a program, exit codes tell the caller whether a program worked, and redirection decides where output goes. This lesson explains each, builds a small notification script next to a twin that skips its checks, then runs short demos of pipes, chaining and the shell's safety flags.

## How it works

### Running a command

When you type `ls -l /tmp`, the shell splits the line on whitespace. The first word is the command name. The rest are arguments, handed over as separate pieces of text. The shell then finds a program with that name by looking through the directories listed in the `PATH` variable, from left to right, and it uses the first match. The program runs as its own process. When it ends, control returns to the shell.

A shell script is nothing more than those same lines saved in a file and run from top to bottom. The first line of a script usually starts with `#!` followed by the path to the interpreter, such as `#!/bin/bash`. That line lets you run the file directly instead of passing it to bash by hand, provided the file is marked executable.

### Pipes

A pipe, written `|`, connects the output of one command to the input of the next. The shell creates a channel in memory and starts both programs, and the second reads data as the first produces it. No temporary file is involved. This works because most command line tools read standard input, write standard output and do one small job, so they combine in ways their authors never planned.

Only standard output crosses a pipe. Programs have a second stream, standard error, for complaints and diagnostics. It bypasses the pipe, so an error from an early stage still reaches your terminal while the good data flows on, and error text never gets mixed into the data the next stage parses. The demo further down shows a pipe running.

### Environment variables

Every process has an environment: a set of name and value pairs that it received when it started. A variable you set in the shell with `NAME=value` belongs to that shell only. Programs the shell starts do not see it. To pass it down, you export it, with `export NAME=value`. From then on, every program started from that shell gets its own copy.

This is how a script receives an API key without the key being written in the script. The caller sets the variable before the script starts, and the script reads it by name, for example `"$NOTIFY_API_KEY"`. Reasons to prefer this to typing the key into the file:

- A key written into a script becomes part of that file. If the file is committed to version control, the key is in the history for good, and anyone who can read the repository can read the key.
- The same script can run with different keys on a laptop, a test server and a production server, with no edits.

Reading a variable that was never set does not cause an error. The shell quietly gives you an empty string. That detail matters a great deal later in this lesson.

### Variables and tests

Inside a script, you assign a variable with `name=value`, with no spaces around the equals sign, and read it back with `$name`. Everything is text.

Positional arguments are the words the caller put after the script name. The first is `$1`, the second is `$2`, and so on. `$@` stands for all of them, and `$0` is the script's own name. Nothing guarantees the caller passed them.

The `if` statement in bash looks different from most languages. It does not evaluate a true or false expression. It runs a command and looks at whether that command succeeded:

```bash
if some_command; then
  echo "it worked"
else
  echo "it failed"
fi
```

The square bracket form, `[ -z "$NAME" ]`, is itself a command. It is a program called `test` with a friendlier spelling, and it reports success or failure like any other. The flag `-z` is true when the text is empty, which covers both a variable that is unset and one set to nothing. This is why checks slot into `if` so naturally.

### Quoting

When you write `$name` without quotes, the shell takes its value and does two more things before running the command. It splits the value on whitespace, and it expands anything that looks like a filename pattern. A value such as `build passed` becomes two separate arguments. A value containing `*` can turn into a list of every file in the current folder. Writing `"$name"` keeps the value as one piece of text. Quote variables whenever you read them, and treat leaving the quotes off as an exception you can justify. A plain assignment such as `MESSAGE=$1` is not affected, because the shell never splits or expands the right-hand side of an assignment. The risk comes later, when the value is used.

### Exit codes

Every program that finishes hands back a small whole number called its exit status. The convention is simple. `0` means success, and anything from `1` to `255` means some kind of failure. For most tools the only meaningful split is zero against nonzero. The exact nonzero number usually belongs to that one program, so do not assume it means the same thing elsewhere.

Two values are worth knowing: a command the shell cannot find ends with 127, and a file that exists but is not executable ends with 126.

Your script tells whoever ran it how it went in exactly one way, through this number. A script ends with the status of its last command, or with an explicit `exit N`. The special variable `$?` holds the status of the most recent command, and you must read it straight away, because the next command you run replaces it.

A nightly job or deployment pipeline does not read your printed text to decide whether a step worked. It reads this one number. A script that prints "done" and exits `0` after failing has told the pipeline everything is fine.

### Redirection

Redirection changes where a stream goes, away from the terminal. Three forms cover most uses:

- `>` sends standard output to a file and replaces whatever was in that file.
- `>>` sends standard output to a file and adds to the end.
- `2>` sends standard error to a file, separately from standard output.

Writing `>&2` after an `echo` sends that message to standard error. Scripts use it for error messages, so that the message does not get mixed into data going down a pipe.

The shell does the redirecting before the command starts. Two things come from that. With `>`, the target file is emptied the moment the shell opens it, even if the command then fails or prints nothing. A command that reads a file and writes back to the same file with `>` therefore destroys its own input before it can read it. Write to a different file, then move it into place.

The second consequence involves elevated privileges. In `sudo echo hello > /etc/protected.txt`, the `sudo` applies only to `echo`. The shell opens the file as you, so the open fails. Use a program that does the writing itself with the extra rights.

## A small version in code

The example is a script that sends a notification to some service. The network call is replaced by an `echo` so you can run it anywhere. The script takes the message as its first argument, needs `NOTIFY_API_KEY` in the environment, and records what it did in a file called `notify.log`.

First, a version with no checks:

```bash
#!/bin/bash
# A notification script with no checks: it reads an API key from the
# environment, logs a message, and always claims success.
MESSAGE=$1
echo "notify: $MESSAGE (key=$NOTIFY_API_KEY)" >> notify.log
echo "notification sent"
exit 0
```

Trace it by hand with the key never exported. `$NOTIFY_API_KEY` expands to nothing, so the log line is written with an empty slot where the key should be. The script prints "notification sent" and exits `0`. Nothing was sent, and the one number a caller reads says everything worked. Two other weaknesses sit in the same few lines. If the caller forgets the argument, `MESSAGE` is empty and the script goes on regardless. And the log line writes the key itself into a file, which is the kind of leak the environment variable was meant to prevent.

Here is the run, from a folder where `NOTIFY_API_KEY` is not set:

```
$ ./buggy_notify.sh "build passed"
notification sent
$ echo $?
0
$ cat notify.log
notify: build passed (key=)
```

Now the fixed version:

```bash
#!/bin/bash
# A notification script that checks its inputs before doing any work.
MESSAGE="$1"

if [ -z "$NOTIFY_API_KEY" ]; then
  echo "error: NOTIFY_API_KEY is not set" >&2
  exit 1
fi

if [ -z "$MESSAGE" ]; then
  echo "error: no message given as the first argument" >&2
  exit 1
fi

echo "notify: $MESSAGE" >> notify.log
echo "notification sent"
exit 0
```

Each change answers one weakness. `MESSAGE="$1"` captures the argument once, in quotes. That is a safe habit that matters wherever the value is read later in the script, not because the assignment itself needs it. The first `if` stops the script before any work happens if the key is missing, prints the reason on standard error and exits `1`. The second `if` does the same for the message. The log line no longer includes the key. The `>>` appends, so each run adds a line and earlier lines are kept.

The same unset-key situation now ends differently:

```
$ ./notify.sh "build passed"
error: NOTIFY_API_KEY is not set
$ echo $?
1
```

No `notify.log` is created in this case, because the script stopped before reaching the `echo` that writes it.

With a key present, the script does its job:

```
$ NOTIFY_API_KEY=abc123 ./notify.sh "build passed"
notification sent
$ echo $?
0
$ cat notify.log
notify: build passed
```

The prefix `NOTIFY_API_KEY=abc123` sets the variable for that one run only. The log holds the message and not the key.

With the key set and no message:

```
$ NOTIFY_API_KEY=abc123 ./notify.sh
error: no message given as the first argument
$ echo $?
1
```

Those four runs show the point. The buggy script succeeds when it should fail. The fixed script fails early, says why on the error stream, and reports the failure through the exit code. A scheduler, a deploy pipeline or another script can act on that without reading any text.

### A real pipe

`pipeline_demo.sh` writes a five-line log to a temporary folder, then counts and ranks lines with pipes:

```bash
grep "build" "$LOG" | wc -l
cut -d' ' -f2- "$LOG" | sort | uniq -c | sort -rn
```

Output:

```
lines mentioning build:
       4
most common messages:
   3 build passed
   1 deploy failed
   1 build failed
```

`grep` keeps four lines and `wc -l` counts them. In the second command, `cut` drops the `notify:` prefix, `sort` groups equal lines, `uniq -c` counts each group and `sort -rn` puts the biggest count first (lines with tied counts can come out in a different order on other platforms). No stage knows about the others.

### Chaining and redirecting

`control_flow_demo.sh` runs `notify.sh` in a temporary folder with `&&`, `||` and redirects. `&&` runs the next command only if the previous one exited `0`. `||` runs it only if the previous one failed. `2>&1` sends standard error to the same place as standard output. Here is the output, with the key set for the first step and unset after that:

```
--- && runs the second step only if the first succeeded
notification sent
second step ran
--- && skips the second step after a failure
exit code was 1
--- || runs only when the first command fails
fallback ran
--- 2>&1 sends error output down the same pipe as normal output
captured: error: NOTIFY_API_KEY is not set
--- > /dev/null discards output, 2>&1 discards the errors too
exit code was 1 and nothing was printed
```

In the fourth block, the error text went through the pipe and `sed` added the `captured: ` prefix to each line it received. The pipe itself does not change the text. It only carries it, and `2>&1` is what put the error on the pipe. In the last block `/dev/null` threw everything away, yet the exit code survived. Output can be silenced, but the status still reports the failure.

### Safety flags

`safety_flags_demo.sh` runs the same few lines with and without three flags. Each pair below is the real output.

`set -e` stops the script at the first failing command in most cases. It is not a complete safety net: bash exempts failures inside `if` conditions, inside `&&` and `||` lists (except the last command) and in every pipeline stage except the last, so check important commands yourself. The script copies a file that does not exist, then prints a success message:

```
loose:   cp: missing_input.txt: No such file or directory
         backup complete            (exit 0)
errexit: cp: missing_input.txt: No such file or directory
                                    (exit 1)
```

`set -u` treats an unset variable as an error. The script has a typo, `${TARGE}` for `${TARGET}`:

```
off: would delete: /old             (exit 0)
on:  line 25: TARGE: unbound variable   (exit 1)
```

With the flag off, the typo silently turned a path into `/old`, which is the shape of a real data-loss bug.

`set -o pipefail` changes the status of a pipe. By default it is the status of the last stage only, so a failure in the first stage is hidden:

```
off: cat: missing_input.txt: No such file or directory
     pipe exit status: 0
on:  cat: missing_input.txt: No such file or directory
     pipe exit status: 1
```

This is the concrete answer to the question of whether a failed early stage should stop the run. Without the flag, it cannot.

The folder has tests that run the notify scripts and the three demos as real processes. They check exit codes, output text and the contents of the log. The outputs above are condensed by hand and match what those tests check. The tests do not cover every combination of flags and environments, so treat them as evidence for the cases shown, not a proof about all shells.

## Where it goes wrong

- **Unset variables expand to nothing.** A missing key does not raise an error by itself. The script carries on and fails later, somewhere harder to trace. Check required variables at the top.
- **Printed text is not a status.** Callers read the exit code, so set it honestly. Check `$?` right after the command you care about.
- **Unquoted variables break on spaces and wildcards.** Quote variables when you read them.
- **Positional arguments are not validated.** `$1` may be empty or wrong. Test it before use.
- **A secret ends up in a log or a file.** Printing a key into a log line, as the buggy script does, spreads it to every place that log goes. Keep secrets out of output, out of version control and out of command lines that other users on the machine can see.
- **`>` destroys what was there.** The target is emptied before the command runs. A failing command can leave a good file empty, and redirecting a command's output onto its own input loses the input. Use `>>` when you mean to add, and write to a new file when you transform an old one.
- **A pipeline hides errors.** Error messages bypass the pipe, and the pipe's status comes from its last stage only, so an early failure is easy to miss. Use `set -o pipefail`, and `set -e` and `set -u` as well when a half-finished run would do harm.
- **Redirection with `sudo` does not do what it seems.** The shell opens the file as you.

## Check yourself

1. What does the shell do when you run a command like `ls -l`?
2. What is the difference between `>` and `>>`?
3. Why must a variable be exported before a separate script can read it?
4. Give two reasons to keep an API key in the environment instead of in the script text.
5. What do exit codes 0 and nonzero mean, and why does a scheduler care about them?
6. What does `$?` hold, and why do you read it immediately?
7. Why write `"$name"` and not `$name` when you use a variable in a command?
8. In the example, what does the fixed script add that the buggy one lacks?
9. A script runs `sort data.txt > data.txt`. What happens to the file, and why?
10. In `build && deploy || echo failed`, when does each part run?
11. Why can `cat missing.txt | sort` exit `0`, and which flag changes that?

<details>
<summary>Answers</summary>

1. It splits the line into a program name and arguments, finds the program by searching the directories in `PATH` from left to right, and starts it as a separate process with the other words as its arguments.
2. `>` replaces the file's contents, and `>>` adds to the end of them.
3. A plain shell variable belongs to the shell alone. Exporting it places it in the environment that is copied into each program the shell starts afterwards.
4. Any two of: a key in a file ends up in version control history; the same script can use different keys in different places; a key can be changed without editing code.
5. Zero means success and nonzero means failure. A scheduler or pipeline decides what to do next from that number alone, not from any printed text.
6. The exit status of the most recently finished command. The next command overwrites it.
7. Without quotes the shell splits the value on whitespace and expands wildcard patterns, so one value can turn into several arguments. Quotes keep it as one piece. A plain assignment is not split either way.
8. It checks that the key and the message are present, exits `1` with an error on standard error when they are not, and no longer writes the key into the log.
9. The file is emptied before `sort` starts reading, because the shell opens the target first. The result is an empty file.
10. `build` always runs. `deploy` runs only if `build` exited `0`. `echo failed` runs if either `build` or `deploy` failed. This is not an if/else: `echo failed` also runs when `build` succeeds and `deploy` specifically fails.
11. A pipe reports the status of its last stage only, and `sort` succeeded. `set -o pipefail` makes the pipe fail if any stage fails.

</details>
