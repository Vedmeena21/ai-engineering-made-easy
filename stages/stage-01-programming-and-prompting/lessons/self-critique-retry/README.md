# Self-critique & retry loops

## The idea in a paragraph

A model's first answer is a guess, not a verdict. Self-critique and retry uses one more round of model work to catch problems in that guess before it reaches anyone. The task is sent once, producing a draft. The draft is then sent back, with a stated set of criteria, and the model is asked to name what is wrong or missing. A third pass takes the draft plus that critique and produces a revised answer meant to fix the listed problems, and the loop can repeat this critique-then-revise step as many times as a stopping rule allows. This lesson covers only that single draft, reviewed once or a few times inside one turn or a short chain of calls, with no memory beyond the current draft and its critique and no multiple trials of a longer task; that wider pattern, and what changes when the feedback comes from a tool instead of the model's own opinion, is left for later material. It is also not the same as asking a model the same question several times and voting on the most common answer, since voting never has the model judge one specific draft; it just repeats the question and counts.

Writing a good answer and judging one draw on different skills, and a model's ability to spot a problem already on the page can be sharper than its ability to produce flawless text on the first try. Splitting the work into draft, critique and revise gives the model two narrower jobs, and a place to inspect the reasoning in between.

That benefit is not guaranteed. The same loop that catches a missing unit can just as easily talk a model out of an answer that was already right, especially when nothing outside the model is checking the critique. The rest of this lesson works through the parts of the loop, when it tends to help and hurt, and a small example that produces both outcomes from the same mechanism.

## How it works

The loop has three steps that repeat as needed, plus two supporting ideas.

**Draft.** The model answers the task plainly, with no instruction to be careful or self-check. Critiquing an answer that does not exist yet is planning, not critique.

**Critique.** The model is given the task, the draft and a list of criteria, and asked only to say what is wrong, not to fix anything yet. Keeping this separate matters: a written critique can be read or discarded before it touches the next draft, and a bad final answer can be traced to a bad critique rather than a bad rewrite of a good one.

**Revise.** The model takes the draft and its own critique and produces a new draft meant to close the gaps named. A critique by itself changes nothing; this step acts on it.

Two more things decide whether the loop behaves well:

- **Criteria.** A stated checklist the critique step checks against: a format rule, a length limit, a fact checkable against the prompt. "Find anything wrong" with no criteria tends to produce vague critiques; a checkable one ("the answer must name a unit") gives a yes-or-no question instead of an open judgment call.
- **Stopping rule.** Something that decides when the loop is done: a fixed round count, the critique reporting no further issues, or a call budget. Without one the loop runs forever or stops arbitrarily, and later rounds tend to help less than the first. The code example below runs this rule for real, not just in description: it reports which of the two exits ended the loop.

One more distinction shapes almost everything about whether the loop is trustworthy: where the criticism comes from. If the only judge is the same model working from nothing but the prompt, that is feedback-free, or intrinsic, self-correction, and it is at its weakest when the critique happens inside the very conversation that produced the draft: shared context tends to pull a reply toward continuing and defending what came before rather than treating it as something to look at cold. Independence against that pull is a matter of degree: a fresh context window removes the earlier turns pulling toward agreement, a different model also removes shared training and prompting habits, and neither goes as far as a check that does not depend on any model's judgment at all. If the critique can lean on something outside the model's own opinion entirely, such as running the code or checking a count against the input, that is externally fed correction, and it is probably the biggest factor in whether the loop reliably helps, since a model checking its own work with nothing but the prompt has no more ground truth at the critique step than it had at the draft step.

Draft, critique and revise can each be a separate call, or all three can happen inside one continued conversation; separate calls make it easier to insert an external check instead of trusting the model's unaided opinion.

Put together: send the task, get a draft; send the task, draft and criteria back, get a critique that names problems or says there are none; send the task, draft and critique back, get a revised draft; check the stopping rule, and if not met with budget remaining, critique the new draft again, otherwise return it.

### When it tends to help

Self-critique earns its keep most clearly on things checkable almost mechanically: does this parse as valid JSON, does the output include every requested field, does a generated function pass the given tests. The critique step then has something concrete to point at, closer to proofreading against a fixed rule than open-ended judgment, and the loop does better the more that step can draw on something other than the model's own untrained opinion. A tool result, a unit test, or a human reviewer gives the critique step information the draft step did not have; without that, the critique step is the same model, with the same blind spots, looking at its own output a second time.

Noticing something is off and being able to say clearly what and why are not the same skill, either. A model can behave as though it holds relevant knowledge without surfacing it cleanly in a critique, which caps how useful the critique can be even with good criteria.

### When it tends to hurt

The sharpest warning applies to reasoning tasks reviewed with no outside feedback. When the only judge is the model's own opinion and the task is multi-step reasoning rather than a format check, asking the model to double-check its answer can replace a correct answer with a wrong one about as often as it fixes a wrong one, leaving the net effect on accuracy close to flat or slightly negative. More than one independent study has found this, so it is not a quirk of one model generation.

A narrower problem is prompt bias: simply being asked "are you sure?" can change an answer that was already correct, purely because it was prompted to reconsider. This is specific to feedback-free correction, and can also pull a model toward the kind of human-like second-guessing a person might show reviewing their own earlier work.

There is also a named tendency worth planning around: a model that keeps checking its own work past the point where another pass helps, burning calls on redundant verification instead of stopping once the answer is settled. A stopping rule guards against this.

Finally, a framing effect worth knowing: a model can be noticeably better at catching an error framed as belonging to someone else than at catching the identical error framed as its own prior output, even though nothing about the content of the mistake changes. The likely explanation sits in how models are trained rather than in a hard ceiling on reasoning: there are far fewer training examples of a model catching its own mistake than of catching someone else's. This is a newer explanation, not yet confirmed by a second independent study.

The common thread: a model judging its own output with nothing but the prompt is unreliable in proportion to how much the task depends on a hard reasoning step, rather than something checkable mechanically.

## A small version in code

The example below uses the Python standard library only, with no API key. A `FakeModel` class stands in for a real model with a scripted lookup table, so the same draft-critique-revise mechanism can run twice: once with a genuine criterion, once with a badly chosen one.

```python
LOOKUP = {
    "warehouse_distance": {
        "question": "How far is it from the depot to the warehouse?",
        "draft": "12",       # digits only, no unit attached
        "correct": "12 km",
    },
    "parts_needed": {
        "question": "How many bolts are needed for the order?",
        "draft": "23",       # an exact count, already correct
        "correct": "23",
    },
}


class FakeModel:
    """Scripted stand-in for an LLM: no network call, no randomness."""

    def draft(self, key: str) -> str:
        return LOOKUP[key]["draft"]
```

A `Criterion` pairs a check with the fix applied when it fires:

```python
@dataclass
class Criterion:
    name: str
    violated: Callable[[str], bool]
    fix: Callable[[str], str]


def critique(answer: str, criteria: List[Criterion]) -> List[str]:
    """Check the draft against each criterion; return the names that fire."""
    return [c.name for c in criteria if c.violated(answer)]


def revise(answer: str, notes: List[str], criteria: List[Criterion]) -> str:
    """Mechanically apply the fix for every flagged criterion, in order."""
    by_name = {c.name: c for c in criteria}
    result = answer
    for note in notes:
        result = by_name[note].fix(result)
    return result
```

Run A's criterion is genuine and mechanically checkable: an answer made of digits only is missing a unit.

```python
def missing_unit(answer: str) -> bool:
    return answer.strip().isdigit()


def add_km_unit(answer: str) -> str:
    return f"{answer.strip()} km"


RUN_A_CRITERIA = [Criterion("missing_unit", missing_unit, add_km_unit)]
```

Run B's criterion sounds plausible but is not about correctness: it prefers multiples of five, and its fix rounds regardless of whether the original was already right.

```python
def not_round(answer: str) -> bool:
    digits = answer.strip()
    return digits.isdigit() and int(digits) % 5 != 0


def round_to_nearest_five(answer: str) -> str:
    n = int(answer.strip())
    return str(round(n / 5) * 5)


RUN_B_CRITERIA = [Criterion("prefer_rounder_numbers", not_round, round_to_nearest_five)]
```

Both runs share one pipeline:

```python
def run_pipeline(key: str, criteria: List[Criterion]) -> dict:
    model = FakeModel()
    draft_answer = model.draft(key)
    notes = critique(draft_answer, criteria)
    final_answer = revise(draft_answer, notes, criteria)
    correct = LOOKUP[key]["correct"]
    return {
        "question": LOOKUP[key]["question"],
        "draft": draft_answer,
        "notes": notes,
        "final": final_answer,
        "correct": correct,
        "was_correct": draft_answer == correct,
        "now_correct": final_answer == correct,
    }
```

Running `python3 self_critique_demo.py` prints this:

```text
--- Run A: a real criterion fixes a wrong answer ---
question:        How far is it from the depot to the warehouse?
draft answer:    '12'
critique notes:  ['missing_unit']
revised answer:  '12 km'
actually correct:'12 km'
outcome: the loop fixed a wrong answer

--- Run B: a bad criterion breaks a correct answer ---
question:        How many bolts are needed for the order?
draft answer:    '23'
critique notes:  ['prefer_rounder_numbers']
revised answer:  '25'
actually correct:'23'
outcome: the loop broke a correct answer
```

In run A, the draft "12" has no unit, the criterion correctly flags that, and the fix attaches "km," turning a wrong answer into the correct one. In run B the draft "23" is already correct, but the criterion flags it anyway for not being a multiple of five, and the fix rounds it to "25," turning a correct answer into a wrong one. The pipeline code is identical; the only difference is which criterion it was handed. The critique-and-revise mechanism has no way to tell a criterion that catches a real flaw from one that is just a preference dressed up as a rule. It applies whatever it is given.

Run A and run B each do one pass: draft, critique, revise, done. The retry part of the pattern, where critique and revise repeat until a stopping rule says to stop, needs an actual loop:

```python
def run_loop(question, draft, correct, criteria, max_rounds):
    """Repeat critique -> revise until the loop stops on its own."""
    answer = draft
    rounds_used = 0
    stop_reason = "budget spent"
    for round_num in range(1, max_rounds + 1):
        notes = critique(answer, criteria)
        if not notes:
            stop_reason = "converged"
            break
        answer = revise(answer, notes, criteria)
        rounds_used = round_num
    else:
        if not critique(answer, criteria):
            stop_reason = "converged"
    return {"final": answer, "rounds_used": rounds_used, "stop_reason": stop_reason}
```

Each round checks every criterion again before revising. If none fire, the loop stops because it converged: there is nothing left to flag. If criteria keep firing, it keeps revising until `max_rounds` is used up, then stops because the budget is spent, whatever state the answer is in at that point.

Run C gives this loop a draft with two separate real problems. The draft answer "pending" is a placeholder, not a number at all, and once a number is filled in it will still be missing a unit:

```text
--- Run C: two real problems, cleaned up over two rounds ---
question:        How many people are on the support team?
draft answer:    'pending'
final answer:    '8 people'
actually correct:'8 people'
rounds used:     2
stopped because: converged
outcome:         now correct
```

Round one's critique finds only the placeholder and fills it in with a number; the result still has no unit. Round two's critique finds the missing unit and adds it. A third check of the criteria finds nothing left to flag, so `run_loop` stops because it converged, not because `max_rounds` (set to 5 here) ran out: `rounds_used` reports 2. A draft that still failed a criterion after every round allowed would instead come back with `stopped because: budget spent`, whatever answer it had reached by then. Both runs use the same `revise` function as run A and run B: a fixed lookup from criterion name to fix, not a model reading the critique notes and the answer's own wording and rewriting it.

## Where it goes wrong

- Treating a critique pass as free accuracy with no downside. On tasks depending on nontrivial reasoning, a feedback-free critique pass can turn a correct answer wrong about as often as it fixes an actual mistake.
- Confusing this with a longer-running agent that reflects across many separate attempts and carries notes forward between them. This loop has no memory beyond the current draft and its critique.
- Confusing this with sampling several independent answers and voting. Voting never looks back at a specific draft; self-critique always starts from one draft and tries to improve that same draft.
- Trusting a critique because it sounds fluent and specific. The "are you sure" framing alone can talk a model out of an answer that did not need changing.
- Looping critique-then-revise with no stopping rule, risking calls spent on rounds that add nothing or actively make the answer worse.
- Assuming a model will always catch an error it is capable of catching, regardless of how the prompt frames whose error it is.
- Building the critique step around badly chosen criteria, as in run B above. A criterion that is not actually about correctness is applied exactly as faithfully as one that is.
- Skipping an available external check in favor of the model's own opinion, when running the code or checking a count is almost always sounder than asking the model to grade itself on the prompt alone.

## Check yourself

1. What are the three steps of the single-turn self-critique pattern, in order, and what does each one produce?
2. How is this pattern different from a longer agent task that reflects across several separate attempts and carries notes between them?
3. How does this pattern differ from sampling several answers and voting on the most common one?
4. Name one kind of task where self-critique tends to help reliably, and explain why.
5. Name one documented way a feedback-free self-critique loop can make an answer worse.
6. What is a stopping rule for, and what tends to go wrong in a loop without one?
7. Run A and run B in the worked example share the exact same pipeline code. What one thing differs, and how does that explain the opposite outcomes?
8. Why might a model fail to produce a useful critique of its own draft even when it is, in some sense, capable of recognizing the problem?

<details>
<summary>Answers</summary>

1. Draft: the model answers the task plainly. Critique: given the task, draft and criteria, it lists what is wrong or missing. Revise: it takes the draft and critique and produces a new draft addressing those issues.
2. This pattern reviews one draft once, or a few times, with no carried memory. A longer agent task that reflects across attempts keeps notes from earlier trials for later, separate attempts.
3. Voting samples several independent answers and picks the most common one; it never looks back at one specific draft. Self-critique always starts from a single draft and tries to improve that draft.
4. Tasks with mechanically checkable criteria, such as whether output parses as valid JSON. The critique step has something concrete to point at rather than re-deriving the whole answer.
5. On reasoning tasks reviewed with no outside feedback, double-checking an answer can replace a correct one with a wrong one about as often as it fixes an actual mistake.
6. It decides when the loop ends: a fixed round count, a call budget, or the critique reporting no issues. Without one, the loop can run indefinitely, and later rounds tend to help less anyway.
7. The only difference is the criterion given: run A's (missing a unit) is a genuine flaw, run B's (preferring multiples of five) is a cosmetic preference. Revise mechanically applies whatever is flagged, so a good criterion fixes and a bad one breaks, from identical code.
8. Noticing something is off and stating clearly what and why are not the same skill. A model can hold relevant knowledge without it surfacing cleanly in the critique.

</details>
