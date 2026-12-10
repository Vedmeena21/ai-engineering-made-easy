# Workflow, agent loop and hybrid on one task

Task: a project pins `inkpress`, an invented package. Is the pinned version at
least 2.10.0? The pin is in `requirements.txt` or in a file it includes with
`-r`. Versions are compared as numbers, so 2.9 is older than 2.10.

The model is a few if-statements. It needs no key or network and uses Python standard modules only. Its
failures are scripted to show where each design can break. They are not
measured rates and say nothing about how often a real model fails.

## Run

```sh
python3 -B compare.py
python3 -B -m unittest
```

## The three designs

- Workflow: code reads the file, the model extracts the pin, code compares, the
  model words the report.
- Agent: the model chooses to read, compare or finish, with a cap of 6 steps.
- Hybrid: the workflow, plus a read-only finder loop (cap 4) that runs only when
  the extracted pin is missing or unreadable.

## Output

The correct answer in every case is "too old".

```text
flat           workflow  inkpress: too old  calls=2
flat           agent     inkpress: too old  calls=3
flat           hybrid    inkpress: too old  calls=2
nested         workflow  inkpress: unknown  calls=2
nested         agent     inkpress: too old  calls=4
nested         hybrid    inkpress: too old  calls=5
careless       workflow  inkpress: too old  calls=2
careless       agent     inkpress: ok       calls=2
careless       hybrid    inkpress: too old  calls=2
stale comment  workflow  inkpress: ok       calls=2
stale comment  agent     inkpress: ok       calls=3
stale comment  hybrid    inkpress: ok       calls=2
Correct answer in every case: too old. Failures are scripted, not measured rates.
```

## What the four cases show

- flat: all three are right. The agent uses one more call.
- nested: the pin is in an included file. The workflow answers "unknown". The
  agent and the hybrid find it, and the hybrid pays for its failed first try.
  They find it only because the fake model has an include rule that was left
  out of the workflow. This is a scripted difference, not evidence that agents
  adapt better.
- careless: the model compares the versions as text. The agent can skip the
  compare tool and answers "ok". The other two always compare in code.
- stale comment: an old comment names 2.12.0. All three answer "ok". The hybrid
  gate does not fire, because it only notices a missing or unreadable pin.

A real version check needs no model: ignore comments, follow includes and
compare in code. The task is small so that the control flow is easy to see.
