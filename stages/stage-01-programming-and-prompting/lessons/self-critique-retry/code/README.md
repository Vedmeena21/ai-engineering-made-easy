# Self-critique and retry: a small version in code

Stdlib only, no API key. `self_critique_demo.py` scripts a tiny fake model
and runs the same draft -> critique -> revise mechanism with different
criteria, to show both halves of the idea: that the loop does not know a
real flaw from a cosmetic one, and that it can repeat itself until it runs
out of things to fix or runs out of budget.

- `draft(question)` looks up a canned first answer in a small table.
- `critique(answer, criteria)` checks the draft against a list of
  criteria and returns the names of the ones that fire.
- `revise(answer, notes, criteria)` mechanically applies the fix for
  every criterion that fired, with no judgment of its own. This is a
  simplified stand-in for what a real model does here: a fixed lookup by
  criterion name, not the model reading the critique notes and the
  answer's free text and rewriting it.
- `run_loop(question, draft, correct, criteria, max_rounds)` repeats
  critique -> revise. It stops for one of two reasons: converged (a
  round's critique found nothing left to flag) or budget spent (it used
  up max_rounds revisions first). It returns the final answer, how many
  rounds it actually used, and which reason it stopped for.

Run A's criterion is genuine and mechanically checkable: the draft answer
is missing a unit ("12" instead of "12 km"). The critique correctly flags
it, the revise step adds the unit, and a single pass turns a wrong answer
into a correct one.

Run B's criterion is badly chosen: "prefer rounder-looking numbers." The
draft answer ("23") was already correct, but the criterion flags it for
not being a multiple of five, and a single pass rounds it to "25" --
turning a correct answer into a wrong one.

Run A and Run B each do exactly one draft -> critique -> revise pass, to
keep the comparison clean. Run C uses `run_loop` to show the retry part:
the draft ("pending") has two separate real problems, a placeholder value
and then, once that is filled in, a missing unit. The first round fixes
the placeholder, the second round fixes the missing unit, and a third
check finds nothing left to flag -- the loop stops because it converged,
after two rounds, not because it ran out of budget.

Same underlying functions throughout; what changes is the criteria, and
for Run C, that the loop is allowed to repeat instead of running once.

## Run it

```
python3 -B self_critique_demo.py
python3 -B -m unittest
```
