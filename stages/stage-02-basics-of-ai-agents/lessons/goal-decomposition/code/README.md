# Goal decomposition: small example

Splits one goal (who pays whom in a shared flat) into subtasks with dependencies, with one branch per currency. The planner is a scripted fake, so no API key or network is needed. Python 3, standard library only.

Run from this folder:

```
python3 -B decompose.py
python3 -B -m unittest
```

The demo shows a plan rejected for a missing dependency, a plan with one big step that fails its check next to a branched one, a re-plan for a missing currency rate, items that are ready at the same time, and a resume from a progress file. The progress file is written to a temporary folder and removed afterwards.
