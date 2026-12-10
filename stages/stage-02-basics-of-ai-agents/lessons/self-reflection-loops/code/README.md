# Self-reflection loop: a meeting slot

Three invented calendars, one task: find a one-hour slot between 09:00 and 17:00.
A generator proposes, a judge accepts or lists problems, and the problems go back
to the generator. The loop stops on a pass, a repeated attempt, the round limit or
an error in the generator or judge. Attempts made before an error are kept.

Standard library only. The models are scripted, so no key is needed. The scripted
proposer picks its next time from the busy blocks named in the problem list. In the
self-judge run, one model and one conversation both propose and review, and the
task shown to it includes the calendars. Only the exact reply `PASS` passes.

```
python3 -B reflect.py
python3 -B -m unittest -v
```

The demo has five runs:

| Run | Result |
| --- | --- |
| Self-judge | accepts 14:00, which is wrong (Noor is busy from 14:30) |
| Code check | rejects 14:00, accepts 11:30 in round 2 |
| Same slot repeated | stops with no progress, no slot |
| A different bad slot each time | stops at the round limit, no slot |
| Weak code check | looks only at the start minute and also accepts 14:00 |

Busy blocks are half-open, so a meeting may start at 11:30 when a block ends at
11:30. The status `passed` means only that the chosen judge accepted the slot. A
pass has an empty problem list and carries no evidence.

The wrong self-judgement is written into the script. The demo shows how the two
setups behave when a judge is wrong. It says nothing about how often a real model
is wrong.
