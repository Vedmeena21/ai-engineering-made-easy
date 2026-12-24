"""
A deterministic, rule-based stand-in for a language model.

No API key, no network call, no real model: toy_model() is a plain Python
function that follows fixed parsing rules. It exists to show, mechanically,
why prompt wording changes output -- the same function, fed different
prompt text, parses and answers differently, the way a real model's
output shifts with the conditioning text it's given.

Task the toy model performs: a prompt embeds a list of integers after an
"Input:" marker. The job is to say whether the count of negative numbers
in that list is ODD or EVEN. The task itself is not the point; the point
is that the SAME function changes its own string-parsing behavior based
on features of the prompt text:

- vague instructions vs. clear instructions about the input format
- zero-shot (no worked examples) vs. few-shot (worked examples embedded
  in the prompt) that demonstrate the parsing pattern needed
- asking for the final verdict only vs. asking the model to show its
  steps before answering
"""

import re

CLEAR_HINTS = re.compile(
    r"extract (all|every) integers?|exactly one word|regardless of (punctuation|separators?)",
    re.IGNORECASE,
)
STEPS_HINTS = re.compile(
    r"show (your|the) steps|step by step|list each number",
    re.IGNORECASE,
)
EXAMPLE_LINE = re.compile(r"example\s*:\s*(.+?)->\s*(ODD|EVEN)", re.IGNORECASE)
INPUT_LINE = re.compile(r"input\s*:\s*(.+)", re.IGNORECASE)


def _naive_numbers(text):
    """Brittle parser: only understands plain comma-separated integers.
    Stands in for a model with no pattern to imitate and no explicit
    format instruction, falling back to the crudest default reading."""
    out = []
    for token in text.split(","):
        token = token.strip()
        try:
            out.append(int(token))
        except ValueError:
            pass  # anything that isn't a clean comma-separated int is dropped
    return out


def _robust_numbers(text):
    """Reliable parser: pulls every integer out of the text regardless of
    which punctuation separates them. Stands in for what a clear prompt,
    or a pattern copied from few-shot examples, lets the model do."""
    return [int(n) for n in re.findall(r"-?\d+", text)]


def _parity(numbers):
    negatives = [n for n in numbers if n < 0]
    return negatives, ("ODD" if len(negatives) % 2 else "EVEN")


def _examples_teach_robust_pattern(examples):
    """Check whether reproducing the examples' own stated answers requires
    the robust parser. If the naive parser gets an example wrong but the
    robust parser gets it right, the examples themselves are evidence that
    the robust pattern is the one worth copying -- the way in-context
    examples let a real model pick up a shape without being told it
    outright."""
    for numbers_text, label in examples:
        _, naive_parity = _parity(_naive_numbers(numbers_text))
        _, robust_parity = _parity(_robust_numbers(numbers_text))
        if label.upper() == robust_parity and label.upper() != naive_parity:
            return True
    return False


def toy_model(prompt):
    """Deterministic rule-based stand-in for a language model. Reads
    features of the prompt text -- clarity of the format instructions,
    presence of worked examples, a request to show steps -- and changes
    its own parsing and output behavior accordingly. No real language
    understanding happens here; every decision is a fixed string rule."""
    examples = EXAMPLE_LINE.findall(prompt)
    input_match = INPUT_LINE.search(prompt)
    input_text = input_match.group(1).strip() if input_match else prompt

    is_clear = bool(CLEAR_HINTS.search(prompt))
    wants_steps = bool(STEPS_HINTS.search(prompt))
    few_shot_helps = bool(examples) and _examples_teach_robust_pattern(examples)

    if is_clear or few_shot_helps:
        numbers = _robust_numbers(input_text)
    else:
        numbers = _naive_numbers(input_text)

    negatives, parity = _parity(numbers)

    if not wants_steps:
        return parity

    steps = []
    for i, n in enumerate(numbers, 1):
        sign = "negative" if n < 0 else "non-negative"
        steps.append(f"{i}: {n} is {sign}")
    steps.append(f"negative count = {len(negatives)} -> {parity}")
    return "\n".join(steps)


if __name__ == "__main__":
    vague_zero_shot = "Check the numbers below and tell me the answer.\nInput: -1, 2; -3 4"
    clear_zero_shot = (
        "Count the negative numbers below. Extract every integer, regardless of "
        "punctuation. Answer with exactly one word: ODD or EVEN.\n"
        "Input: -1, 2; -3 4"
    )
    vague_few_shot = (
        "Check the numbers below and tell me the answer.\n"
        "Example: 1; -2, 3 -> ODD\n"
        "Example: -5, -6; 7 -> EVEN\n"
        "Input: -1, 2; -3 4"
    )
    clear_with_steps = (
        "Count the negative numbers below. Extract every integer, regardless of "
        "punctuation. Show your steps, then give the final verdict.\n"
        "Input: -1, 2; -3 4"
    )

    print("vague, zero-shot  ->", repr(toy_model(vague_zero_shot)))
    print("clear, zero-shot  ->", repr(toy_model(clear_zero_shot)))
    print("vague, few-shot   ->", repr(toy_model(vague_few_shot)))
    print("clear, show steps ->")
    print(toy_model(clear_with_steps))
