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

- **Self-Refine** (Madaan et al., 2023): one model writes, critiques and rewrites.
- **Reflexion** (Shinn et al., 2023): lessons from failed attempts are kept as text for the next attempt, usually only the last one to three. They go into the context, the text the model can see on a turn; its weights do not change.
- **CRITIC** (Gou et al., 2023): the critique is built from the results of external tools.
- **Evaluator-optimizer** (Anthropic, 2024): one model call generates and another evaluates, in a loop.
- **Intrinsic self-correction** (Huang et al., 2023): revising with no outside information at all.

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

**From outside the model.** Running code, tests, a compiler or type checker, a calculator, a rule written in code, a search result, a success signal from the environment or a person. These bring information the model did not have, but check only what they were written to check. A model can also misread a correct tool result (CRITIC).

**Tests the model writes itself** sit in between. Running them is mechanical, but the model chose which cases to test. Reflexion reports a case where this hurt (2023): on MBPP, a set of small Python programming problems, the loop ended at 77% against 80% for a single try. 16.3% of the solutions that passed the self-written tests were still wrong, compared with 1.4% on another benchmark, HumanEval.

**From a model.** Asking the same model in the same conversation is cheapest and least independent, and it tends to approve its own work. A fresh context (a new conversation without the earlier messages) that sees only the output and the criteria, or a different model, removes some of that pull. It is still a model judging. Anthropic reports (2026) that a separate evaluator still leaned lenient until its prompt had been tuned several times: it could notice a genuine fault and still approve the work, having decided it was minor.

A model judge does better with explicit criteria and with a way to act on the output, such as clicking through a running app, instead of only reading it (Anthropic). Judging is also easier when an answer splits into parts, each easier to check than the whole (Kamoi et al., 2024).

Before trusting a model judge, test it (this is advice from this lesson). Run it on attempts you already know to be good or bad, and count the false passes and the false rejects.

The opposite fault exists too. Ask for criticism and you will tend to get it, whether or not the work needs it. Acting on every point bloats the result (Claude Code documentation). Let the judge say "pass", and say which findings count.

### Results from studies

All of these results belong to the models of their date.

Self-Refine (2023) reported that feedback from the model itself improved most of its seven tasks over up to four rounds, with several of them scored by preference (which output a rater liked more, not whether it was right). On grade-school maths it was flat for three models: 64.1% to 64.1%, 74.8% to 75.0% and 92.9% to 93.1%. In 94% of cases ChatGPT's feedback on that task was that "everything looks good", so errors usually went unnoticed. CRITIC (2023) found that critique with tools usually beat the same setup without them.

Huang et al. (2023) removed the correct answers from the loop and saw reasoning accuracy fall. GPT-4 on a grade-school maths set scored 95.5% at first, 91.5% after one round of self-correction and 89.0% after two. When the answer key chose the stopping point, the score was 97.5%. GPT-4-Turbo dropped less and partly recovered (91.5%, 88.0%, 90.0%). The paper's explanation for the losses is that models cannot properly judge their own reasoning, so some right answers get changed. The same paper found that some earlier gains came from a weak first prompt: writing the requirement into that prompt beat the loop.

That 97.5% is only an upper limit: the answer key stops the loop at a right answer, and in real use you usually have no key.

Self-Correction Bench (Tsui, first version 2025, third 2026) planted identical mistakes in two places. Across 14 open-source models that are not reasoning models (models trained to work through steps before answering), the model often fixed it in the user's message but not in its own earlier reply, an average relative shortfall of 64.5%. The errors were injected, so this is not a real-use failure rate. Reasoning models showed a small or negative gap, and for the other models, adding the word "Wait" after the error shrank the gap a lot. This is one author's study.

### What is agreed and what is disputed

The sources agree that reliable outside feedback is the safer way to get gains, and that unchecked self-judgement can both miss errors and damage right answers.

They disagree on whether review with no outside signal helps. Self-Refine (2023) and a preprint by Stav et al. (June 2026, not peer reviewed) report gains; the second ran one round on five current models, with large, consistent gains on Boolean satisfiability problems, whose answers can be checked against each condition, and some losses elsewhere. Huang et al. (2023) and the survey by Kamoi et al. (2024) find no such gains shown for reasoning under fair tests, and note that some come from weak first prompts or answer keys. A likely explanation, which is a reading and not a finding, is that the studies differ in tasks, models and prompts, and that a second look helps when it can see what is wrong.

Newer models also check some work inside their own reasoning (Stanford CS329Z, 2026), which may reduce the value of a separate loop. The sources used here do not test this kind of loop inside long agent runs with today's strongest models in a controlled way, so treat that as open.

### Cost and stopping

With a model judge, Huang et al. count one call for a direct answer, three for one round and five for two. Compare that with several independent tries and a vote or code check. In long builds the bill can be much larger. In one Anthropic experiment (2026), a single agent took 20 minutes and $9, while a planner, generator and evaluator together took 6 hours and $200. The better result cannot be credited to the evaluator alone. The same team found the evaluator worth paying for only when a task was more than the model could do reliably alone.

Always set a round limit. Gains tend to shrink after the first rounds (CRITIC, Self-Refine), but a long creative build at Anthropic ran 5 to 15 rounds, so there is no universal number. Also stop when the same answer or tool result comes back twice (the code here compares answers only), and when time, tokens or money run out. Check what your framework does by default: in Google ADK's Python `LoopAgent`, the maximum number of iterations is `None`, so the loop runs until a sub-agent signals exit.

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
- The feedback is vague or wrong. Among Self-Refine's failures on maths and code, 33% located the error wrongly and 61% suggested an unsuitable fix, against 6% where the rewrite went wrong.
- The loop hits its limit and returns the last attempt as if it had passed.
- A model's approval, or a weak check, is treated as proof.
- The loop is compared with a poor first prompt, or with one call when it used several.
- A redo repeats an action with side effects (changes outside the program), such as sending a message twice.

Two pieces of advice from this lesson. Do not let the generator edit or weaken the check that judges it. Skip the loop when there are no clear criteria, when no feedback would change the answer, when you cannot afford the delay or when one good prompt already passes. Anthropic's signs of a good fit: a person's comments would clearly improve the output, and a model can produce such comments.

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

## Sources

1. Madaan et al., "Self-Refine: Iterative Refinement with Self-Feedback" (2023). https://arxiv.org/abs/2303.17651. Taken: the name and loop, the maths results, the failure breakdown and shrinking returns. Licence: CC BY 4.0.
2. Shinn et al., "Reflexion: Language Agents with Verbal Reinforcement Learning" (2023). https://arxiv.org/abs/2303.11366. Taken: the name, text lessons kept across attempts and the self-written test result. Licence: CC BY 4.0.
3. Gou et al., "CRITIC: Large Language Models Can Self-Correct with Tool-Interactive Critiquing" (2023). https://arxiv.org/abs/2305.11738. Taken: critique from external tools, the comparison without tools, tool misreading, early gains and stopping on no change. Licence: arXiv non-exclusive.
4. Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet" (2023). https://arxiv.org/abs/2310.01798. Taken: the term intrinsic self-correction, the GPT-4 and GPT-4-Turbo figures, call counts and the weak-prompt finding. Licence: CC BY 4.0.
5. Kamoi et al., "When Can LLMs Actually Correct Their Own Mistakes?" (2024). https://arxiv.org/abs/2406.01297. Taken: conclusions on when self-correction works, unfair test settings and answers that split into parts. Licence: CC BY 4.0.
6. Tsui, "Self-Correction Bench" (2025, revised 2026). https://arxiv.org/abs/2507.02778. Taken: the injected-error experiment and its figures. Licence: CC BY 4.0.
7. Stav et al., "When Does Intrinsic Self-Correction Help?" (2026, preprint). https://arxiv.org/abs/2606.23196. Taken: task-dependent gains and losses. Licence: CC BY 4.0.
8. Anthropic, "Building effective agents" (2024). https://www.anthropic.com/research/building-effective-agents. Taken: the evaluator-optimizer name and the two signs of fit. Licence: all rights reserved assumed.
9. Anthropic, "Harness design for long-running application development" (2026). https://www.anthropic.com/research/harness-design-long-running-apps. Taken: lenient grading, acting on the output, the cost comparison, when an evaluator pays off, round counts and uneven progress. Licence: all rights reserved assumed.
10. Anthropic, Claude Code best practices (undated, live page). https://code.claude.com/docs/en/best-practices. Taken: fresh-context review and over-reporting by reviewers. Licence: all rights reserved assumed.
11. Google, Agent Development Kit, loop agents (undated). https://adk.dev/agents/workflow-agents/loop-agents/. Taken: the default iteration limit. The page marks these workflow templates as superseded. Licence: Apache-2.0.
12. Yang, Ryan and Yang, Stanford CS329Z, lecture 6 (2026). https://web.stanford.edu/class/cs329z/slides/lecture06.pdf. Taken: self-reflection moving into model reasoning. Licence: none stated; all rights reserved assumed.
