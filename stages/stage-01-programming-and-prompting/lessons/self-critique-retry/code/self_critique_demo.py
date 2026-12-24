"""
Self-critique and retry, stdlib only, no API key.

Shows the identical draft -> critique -> revise mechanism run with
different criteria. Run A uses a real, mechanically-checkable criterion
(the draft is missing a unit) and the loop turns a wrong answer into a
correct one in a single pass. Run B uses a badly-chosen criterion ("prefer
rounder-looking numbers") and a single pass turns an already-correct
answer into a wrong one. Run C uses run_loop() to show the retry part:
a draft with two separate real problems, fixed one at a time over two
rounds, then a clean check confirms nothing is left to fix.
"""

from dataclasses import dataclass
from typing import Callable, List

# A small lookup table standing in for a real model's knowledge. Each
# entry has the first-draft answer the fake model would give, and the
# answer that is actually correct, so the demo can check before/after.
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
    "team_size": {
        "question": "How many people are on the support team?",
        "draft": "pending",  # a placeholder, not a number at all yet
        "correct": "8 people",
    },
}


class FakeModel:
    """Scripted stand-in for an LLM: no network call, no randomness."""

    def draft(self, key: str) -> str:
        return LOOKUP[key]["draft"]


@dataclass
class Criterion:
    name: str
    violated: Callable[[str], bool]
    fix: Callable[[str], str]


def critique(answer: str, criteria: List[Criterion]) -> List[str]:
    """Check the draft against each criterion; return the names that fire."""
    return [c.name for c in criteria if c.violated(answer)]


def revise(answer: str, notes: List[str], criteria: List[Criterion]) -> str:
    """Mechanically apply the fix for every flagged criterion, in order.

    This is a simplified stand-in for what a real model does at this step:
    here it is a fixed lookup by criterion name, with no reasoning over the
    free text of the answer. A real revise step would read the critique
    notes and the answer and rewrite the text itself.
    """
    by_name = {c.name: c for c in criteria}
    result = answer
    for note in notes:
        result = by_name[note].fix(result)
    return result


# --- run A: a genuine, mechanically-checkable criterion ---

def missing_unit(answer: str) -> bool:
    return answer.strip().isdigit()


def add_km_unit(answer: str) -> str:
    return f"{answer.strip()} km"


RUN_A_CRITERIA = [Criterion("missing_unit", missing_unit, add_km_unit)]

# --- run B: a badly-chosen criterion ---

def not_round(answer: str) -> bool:
    digits = answer.strip()
    return digits.isdigit() and int(digits) % 5 != 0


def round_to_nearest_five(answer: str) -> str:
    n = int(answer.strip())
    return str(round(n / 5) * 5)


RUN_B_CRITERIA = [Criterion("prefer_rounder_numbers", not_round, round_to_nearest_five)]

# --- run C: two real problems, fixed one at a time across rounds ---


def is_placeholder(answer: str) -> bool:
    return answer.strip().lower() == "pending"


def fill_in_count(answer: str) -> str:
    # standing in for "look up the real number"; the draft had none yet
    return "8"


def missing_people_unit(answer: str) -> bool:
    return answer.strip().isdigit()


def add_people_unit(answer: str) -> str:
    return f"{answer.strip()} people"


RUN_C_CRITERIA = [
    Criterion("placeholder_value", is_placeholder, fill_in_count),
    Criterion("missing_unit", missing_people_unit, add_people_unit),
]


def run_loop(question: str, draft: str, correct: str, criteria: List[Criterion],
             max_rounds: int) -> dict:
    """Repeat critique -> revise until the loop stops on its own.

    Each round checks the current answer against every criterion. If none
    fire, the loop stops because it converged: there is nothing left to
    fix. If criteria keep firing, the loop keeps revising until it has
    used max_rounds revisions, then stops because the budget is spent,
    whether or not the answer is clean at that point. Returns the final
    answer, how many rounds it actually used, and which of the two
    reasons it stopped for.
    """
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
        # the budget ran out; check once more whether the last revision
        # happened to also leave the answer clean
        if not critique(answer, criteria):
            stop_reason = "converged"
    return {
        "question": question,
        "draft": draft,
        "final": answer,
        "correct": correct,
        "rounds_used": rounds_used,
        "stop_reason": stop_reason,
        "now_correct": answer == correct,
    }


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


def report(label: str, result: dict) -> None:
    print(f"--- {label} ---")
    print(f"question:        {result['question']}")
    print(f"draft answer:    {result['draft']!r}")
    print(f"critique notes:  {result['notes'] or 'no issues found'}")
    print(f"revised answer:  {result['final']!r}")
    print(f"actually correct:{result['correct']!r}")
    if result["was_correct"] and not result["now_correct"]:
        print("outcome: the loop broke a correct answer")
    elif not result["was_correct"] and result["now_correct"]:
        print("outcome: the loop fixed a wrong answer")
    elif result["was_correct"] and result["now_correct"]:
        print("outcome: stayed correct")
    else:
        print("outcome: stayed wrong")
    print()


def report_loop(label: str, result: dict) -> None:
    print(f"--- {label} ---")
    print(f"question:        {result['question']}")
    print(f"draft answer:    {result['draft']!r}")
    print(f"final answer:    {result['final']!r}")
    print(f"actually correct:{result['correct']!r}")
    print(f"rounds used:     {result['rounds_used']}")
    print(f"stopped because: {result['stop_reason']}")
    print(f"outcome:         {'now correct' if result['now_correct'] else 'still wrong'}")
    print()


if __name__ == "__main__":
    report("Run A: a real criterion fixes a wrong answer",
            run_pipeline("warehouse_distance", RUN_A_CRITERIA))
    report("Run B: a bad criterion breaks a correct answer",
            run_pipeline("parts_needed", RUN_B_CRITERIA))
    report_loop(
        "Run C: two real problems, cleaned up over two rounds",
        run_loop(
            LOOKUP["team_size"]["question"],
            LOOKUP["team_size"]["draft"],
            LOOKUP["team_size"]["correct"],
            RUN_C_CRITERIA,
            max_rounds=5,
        ),
    )
