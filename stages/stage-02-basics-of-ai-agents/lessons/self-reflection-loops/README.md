# Self-reflection loops

Assumes you have read [What are AI agents?](../what-are-ai-agents/README.md), which covers the agent loop, observations, step caps and the repeat guard, and [Goal decomposition](../goal-decomposition/README.md), which covers plan checks, goal checks, limits on new plans and actions that run twice.

## The idea in a paragraph

A self-reflection loop makes an attempt, has something judge it, turns the judgement into a note about what to change, and tries again until a stop rule fires. Beyond the agent loop, which reacts to each action's result, this adds a step whose only job is to judge a candidate answer or a finished attempt. "Self" is used loosely, so ask who is judging: a model, code or a person. Trust in a pass depends on it.

## How it works

### The parts

- Generator: makes the attempt, and on later rounds also reads the last one and the feedback.
- Checker (also called the judge, evaluator, critic or verifier): decides pass or fail, ideally with a reason, because the generator saying "done" is only a claim.
- Feedback: helps when it names where the problem is and what would fix it. "Try harder" gives little to work with.
- Revision: another generator call that still sees the task, so it does not drift.
- Stop rule: ends the loop on a pass, a round limit, no change or a spent budget.
- Memory (optional): short notes from failed attempts, carried into the next one.

Some names you will meet:

- **Self-Refine**: one model writes, critiques and rewrites.
- **Reflexion**: lessons from failed attempts are kept as text for the next attempt, usually only the last one to three. They go into the context, the text the model can see on a turn; its weights do not change.
- **CRITIC**: the critique is built from the results of external tools.
- **Evaluator-optimizer**: one model call generates and another evaluates, in a loop.
- **Intrinsic self-correction**: revising with no outside information at all.

### One round at a time

1. Fix the criteria before the loop starts.
2. Generate an attempt and check it against them.
3. If it passes, return it with the evidence for the pass, when the judge gives any.
4. If not, write down what failed and apply the stop rules.
5. Generate again with the task, the previous attempt and the failure note.

If a stop rule ends the loop without a pass, report the task as unresolved, and label any attempt you hand back as unverified.

An error from the generator or the judge is neither a pass nor feedback, so stop and report it.

The loop helps most when checking is much easier than producing the answer.

### Where the feedback comes from

**From outside the model.** Running code, tests, a compiler or type checker, a calculator, a rule written in code, a search result, a success signal from the environment or a person. These bring information the model did not have, but check only what they were written to check. A model can also misread a correct tool result.

**Tests the model writes itself** sit in between. Running them is mechanical, but the model chose which cases to test. Self-written tests can sometimes pass while the actual solution is still wrong; this tends to happen more often on some benchmarks than others.

**From a model.** Asking the same model in the same conversation is cheapest and least independent, and it tends to approve its own work. A fresh context (a new conversation without the earlier messages) that sees only the output and the criteria, or a different model, removes some of that pull. It is still a model judging. A separate model evaluator often requires careful prompt tuning to avoid being too lenient: it can notice genuine faults and still approve the work after deciding it was minor.

A model judge does better with explicit criteria and with a way to act on the output, such as clicking through a running app, instead of only reading it. Judging is also easier when an answer splits into parts, each easier to check than the whole.

Before trusting a model judge, test it (this is advice from this lesson). Run it on attempts you already know to be good or bad, and count the false passes and the false rejects.

The opposite fault exists too. Ask for criticism and you will tend to get it, whether or not the work needs it. Acting on every point bloats the result (Claude Code documentation). Let the judge say "pass", and say which findings count.

### What is agreed and what is disputed

Reliable outside feedback tends to give safer gains than unchecked self-judgement, which can both miss errors and damage right answers.

There is disagreement on whether review with no outside signal helps. Self-review alone sometimes shows a gain, particularly on tasks where answers can be verified (like mathematical problems), but on complex reasoning the gain is often small or absent, and some of the gains that are reported can be traced to a weak first prompt or access to correct answers that would not exist in real use.

Task, model and prompt all affect whether a second look helps. A likely explanation: a second look helps when it can see what is actually wrong. Newer models also check some work inside their reasoning itself, which may reduce the value of a separate evaluation loop. This kind of loop inside long agent runs with current strong models has not been extensively tested in controlled setups, so the question remains open.

### Cost and stopping

With a model judge, the cost grows with each round: more calls than a direct answer, and in long builds the bill can be much larger. Evaluation loops have higher per-round costs than other approaches like independent tries with a vote or code check. An evaluator is typically worth the cost only when a task is more than a single model can do reliably alone.

Always set a round limit. Gains tend to shrink after the first rounds, but creative tasks can sometimes run many rounds to convergence. There is no universal number; it depends on the task and the feedback quality. Also stop when the same answer or tool result comes back twice (the code here compares answers only), and when time, tokens or money run out. Check what your framework does by default: some frameworks run loops indefinitely by default, so an explicit limit is important.

## A small version in code

The code in the `code/` folder needs only Python 3, with no API key. The task: find a one-hour slot between 09:00 and 17:00 when Asha, Ben and Noor are all free. Asha is busy 09:00-10:00 and 13:00-14:00, Ben 10:00-11:30, and Noor 09:30-10:30 and 14:30-15:30. A busy block includes its start and excludes its end, so 11:30 is free for Ben.

The models are scripted fakes. `scripted_model` proposes the first slot on a fixed list that avoids every busy block named in the problems it has been shown. When asked to review, it always says PASS. A named clash therefore causes a revision, but the proposer is still scripted.

### The code check

`BUSY` holds the calendars, and `read_slot` turns a pair of `"HH:MM"` strings into minutes, or returns `None`.

```python
def clashes(is_clash):
    """Name every busy block for which is_clash(from, to) is true."""
    return [f"{name} busy {a}-{b}" for name, blocks in BUSY.items()
            for a, b in blocks if is_clash(minutes(a), minutes(b))]


def check(slot):
    """Full code check. Returns every problem found; an empty list is a pass."""
    times = read_slot(slot)
    if times is None:
        return ['slot must be a pair of "HH:MM" times']
    start, end = times
    problems = []
    if start < minutes(DAY[0]) or end > minutes(DAY[1]):
        problems.append("outside office hours 09:00-17:00")
    if end - start != 60:
        problems.append("meeting must last one hour")
    # Two half-open ranges overlap only if each starts before the other ends.
    return problems + clashes(lambda a, b: start < b and a < end)
```

The list of reasons is the feedback.

### The self-judge

```python
def one_conversation(model):
    """Return (generate, judge) sharing one model and one conversation."""
    chat = []

    def ask(**message):
        chat.append(message)
        reply = model(chat)
        chat.append({"ask": "reply", "reply": reply})
        return reply

    def generate(task, previous, feedback):
        return ask(ask="propose", task=task, previous=previous, problems=feedback)

    def judge(slot):
        # Only the exact word PASS passes; surrounding whitespace is ignored.
        reply = ask(ask="review", task=TASK, slot=slot)
        if isinstance(reply, str) and reply.strip() == "PASS":
            return []
        return [str(reply)]

    return generate, judge
```

One model proposes and then reviews in the same conversation. The task it is shown includes the calendars, and only the exact reply `PASS` counts, ignoring surrounding spaces. Its approval of 14:00 is false.

### The loop

`loop(generate, judge, max_rounds=3)` takes either judge and returns a status, a slot, the number of rounds, the history and any error. This is its body:

```python
    history = []

    def result(status, slot=None, error=None):
        return {"status": status, "slot": slot, "rounds": len(history),
                "history": history, "error": error}

    if type(max_rounds) is not int or max_rounds < 1:
        return result("bad_limit")
    previous, previous_key, feedback = None, None, []
    for _ in range(max_rounds):
        try:
            slot = generate(TASK, previous, feedback)
        except Exception as failure:
            return result("error", error=f"generator: {failure!r}")
        try:
            verdict = judge(slot)
        except Exception as failure:
            history.append((slot, ["not judged"]))
            return result("error", error=f"judge: {failure!r}")
        # Anything other than a list is no verdict, and must not count as a pass.
        feedback = verdict if isinstance(verdict, list) else ["no usable verdict"]
        # Compare times, not containers: a list and a tuple can be the same slot.
        key = read_slot(slot) or repr(slot)
        repeated = key == previous_key
        history.append((slot, feedback))
        if not feedback:
            return result("passed", slot)
        if repeated:
            return result("no_progress")
        previous, previous_key = slot, key
    return result("round_limit")
```

A slot is returned only with the status `passed`, which means no more than "this judge accepted it". A pass is an empty list and carries no evidence. If the generator or judge raises an error, the status is `error` and the earlier attempts stay in `history`; an attempt the judge failed on is marked "not judged".

The no-change rule compares an attempt with the one just before it, so alternating between two bad slots runs on to the round limit. The loop hands the generator only the last attempt and its feedback, which is not a Reflexion-style memory of lessons. It has no time or money budget.

### The run

Running `python3 reflect.py` prints this:

```text
== self-judge (same model, same conversation)
  round 1: 14:00-15:00 -> accepted
  status: passed, slot: 14:00-15:00, rounds: 1
  full re-check: Noor busy 14:30-15:30

== code check
  round 1: 14:00-15:00 -> Noor busy 14:30-15:30
  round 2: 11:30-12:30 -> accepted
  status: passed, slot: 11:30-12:30, rounds: 2
  full re-check: ok

== stubborn generator
  round 1: 14:00-15:00 -> Noor busy 14:30-15:30
  round 2: 14:00-15:00 -> Noor busy 14:30-15:30
  status: no_progress, slot: none, rounds: 2

== always a new bad slot
  round 1: 09:00-10:00 -> Asha busy 09:00-10:00; Noor busy 09:30-10:30
  round 2: 10:00-11:00 -> Ben busy 10:00-11:30; Noor busy 09:30-10:30
  round 3: 13:00-14:00 -> Asha busy 13:00-14:00
  status: round_limit, slot: none, rounds: 3

== weak code check
  round 1: 14:00-15:00 -> accepted
  status: passed, slot: 14:00-15:00, rounds: 1
  full re-check: Noor busy 14:30-15:30
```

The last run matters as much as the first two: `weak_check` is code too, but it only asks whether the first minute is free, so it passes the same wrong slot.

The wrong self-judgement is scripted. The demo is not evidence about how often a real model is wrong.

## Where it goes wrong

- There are no fixed criteria, so the judge moves the target each round.
- The feedback is vague or wrong. Vague feedback often misses where errors are or suggests unsuitable fixes.
- The loop hits its limit and returns the last attempt as if it had passed.
- A model's approval, or a weak check, is treated as proof.
- The loop is compared with a poor first prompt, or with one call when it used several.
- A redo repeats an action with side effects (changes outside the program), such as sending a message twice.

Two pieces of advice from this lesson. Do not let the generator edit or weaken the check that judges it. Skip the loop when there are no clear criteria, when no feedback would change the answer, when you cannot afford the delay or when one good prompt already passes. Signs of a good fit: a person's comments would clearly improve the output, and a model can produce such comments.

## Check yourself

1. What are the jobs of the generator and the checker?
2. Name two kinds of outside feedback and one thing they can still miss.
3. Why can a model judging its own answer pass a wrong one?
4. In the demo, why does the self-judged run end with a wrong slot, and what changes with the code check?
5. Give two stop rules besides a pass. What should the loop report when they fire?
6. A study shows large gains from a loop that used the correct answers to decide when to stop. Why be careful?
7. What do the sources agree on, and what is still disputed?
8. Before adding a loop, what should you compare it with?

<details>
<summary>Answers</summary>

1. The generator makes an attempt. The checker decides whether it meets the criteria and says why not.
2. For example tests and a constraint rule in code. Both miss whatever they were not written to check.
3. It is not an independent check, gets no outside information and tends to approve its own work.
4. The scripted model reviews its own 14:00 and says PASS despite Noor's block. The code check names the clash, so the model proposes 11:30, which passes.
5. A round limit and no change (or a spent budget). It should report that the task is unresolved, not that it succeeded.
6. Real use usually has no answer key, and the key stops the loop at a right answer.
7. Agreed: reliable outside feedback is the safer route to gains. Disputed: whether self-review alone helps, which depends on the task, model and test design.
8. A better first prompt, and other uses of the same number of calls.

</details>

