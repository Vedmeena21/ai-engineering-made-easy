"""
A tiny scripted fake model, stdlib only, no network calls and no API key.

This does not call a real language model. It is a stand-in that reads a
system prompt and a user message as plain strings, then answers using a
few hand-written keyword rules. The point is to show, in code small
enough to read in full, how a clean system prompt behaves, how a long
prompt assembled from pasted-together blocks confuses the same fake
model, and how labeling the blocks fixes it.
"""

FIXED_TIME = "12:00"  # the fake model's "current time", fixed so output is predictable

FULL_EXPLANATION = (
    "I checked the clock on the scheduling system and it currently reads "
    "this value, which I am reporting back to you now in full detail."
)

SHORT_ANSWER = "Here is a short answer for you."

DEFAULT_ANSWER = "I can help with that, but no specific instruction was set."


def _matches(line, *keywords):
    lowered = line.lower()
    return all(keyword in lowered for keyword in keywords)


def legacy_parse(system_prompt):
    """
    Scan the prompt line by line, top to bottom. Every line that looks
    like an instruction overwrites a single "last instruction" slot, no
    matter what kind of instruction the one before it was. This is the
    bug: instructions of different kinds compete for the same slot, so
    whichever one is physically last in the text wins, even if an
    earlier, more specific instruction said something else.
    """
    last_instruction = None
    for line in system_prompt.splitlines():
        line = line.strip()
        if not line:
            continue
        if _matches(line, "hh:mm"):
            last_instruction = "format_time"
        elif _matches(line, "explain") and _matches(line, "full"):
            last_instruction = "explain_full"
        elif _matches(line, "ten words"):
            last_instruction = "under_ten"
    return last_instruction


def labeled_parse(system_prompt):
    """
    Scan the prompt for labeled, non-overlapping sections ("FORMAT:",
    "LENGTH:", "TONE:", "NOTE:"). Each label gets its own slot, so a
    later section cannot silently erase an earlier section of a
    different kind. Within the same label, the last line still wins,
    but different labels never collide with each other.
    """
    directives = {}
    for line in system_prompt.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        label, _, rest = line.partition(":")
        label = label.strip().upper()
        rest = rest.strip().lower()
        if label == "FORMAT" and "hh:mm" in rest:
            directives["format"] = "time_only"
        elif label == "LENGTH" and "ten words" in rest:
            directives["length"] = "under_ten"
        elif label == "LENGTH" and "full" in rest:
            directives["length"] = "full"
        elif label == "TONE":
            directives["tone"] = rest
        elif label == "NOTE":
            directives["note"] = rest
    return directives


def respond_legacy(system_prompt, user_message):
    """Answer using the single-slot parser. user_message is unused by
    the rules themselves; it is kept as an argument because a real
    system/user split always carries both, even when the fake model's
    rules only look at the system prompt."""
    instruction = legacy_parse(system_prompt)
    if instruction == "format_time":
        return FIXED_TIME
    if instruction == "explain_full":
        return FULL_EXPLANATION
    if instruction == "under_ten":
        return SHORT_ANSWER
    return DEFAULT_ANSWER


def respond_labeled(system_prompt, user_message):
    """Answer using the labeled-section parser. format outranks length,
    since a fixed output format is a harder constraint than a length
    preference; this mirrors treating some rules as closer to hard
    limits than others, instead of giving every line equal weight."""
    directives = labeled_parse(system_prompt)
    if directives.get("format") == "time_only":
        return FIXED_TIME
    if directives.get("length") == "full":
        return FULL_EXPLANATION
    if directives.get("length") == "under_ten":
        return SHORT_ANSWER
    return DEFAULT_ANSWER


CLEAN_PROMPT = "Answer only with the current time, in the format HH:MM, and nothing else."

BROKEN_PROMPT = """\
You are a scheduling assistant. Always explain your reasoning in full before giving an answer.
Be friendly and professional with users at all times.
Only output the current time, in the format HH:MM, with nothing else in the response.
Do not use any emoji.
Keep every answer under ten words.
Never say you are an AI.
"""

FIXED_PROMPT = """\
FORMAT: output only the current time, in the format HH:MM, with nothing else in the response.
LENGTH: keep every answer under ten words.
TONE: be friendly and professional with users at all times.
NOTE: do not use any emoji, and never say you are an AI.
"""


def detect_role(system_prompt):
    """Role is a separate axis from the format/length rules above: it is
    about who the model is supposed to be, not what shape the answer
    takes. Scanned as plain keywords, same style as the parsers above."""
    lowered = system_prompt.lower()
    if "terse technical reviewer" in lowered:
        return "reviewer"
    if "friendly" in lowered and "tutor" in lowered:
        return "tutor"
    return "neutral"


def detect_tone(system_prompt):
    """Tone is a third axis again: how much the answer explains, not who
    is answering or in what format. A role and a tone instruction can be
    mixed freely, which is the point of keeping them as separate slots."""
    lowered = system_prompt.lower()
    if "one sentence" in lowered:
        return "one_sentence"
    if "short explanation" in lowered and "example" in lowered:
        return "explanation_example"
    return "neutral"


# One response template per (role, tone) pair. Each axis changes the
# template independently: swapping only the role, or only the tone,
# changes the output without touching the other axis.
ROLE_TONE_RESPONSES = {
    ("reviewer", "one_sentence"): "Looks correct; no issues found.",
    ("reviewer", "explanation_example"): (
        "The logic is correct because every branch is covered; for "
        "example, an empty input falls through to the default case."
    ),
    ("reviewer", "neutral"): "Correct.",
    ("tutor", "one_sentence"): "Yes, that works!",
    ("tutor", "explanation_example"): (
        "Yes, that works! Think of it like sorting cards one at a time; "
        "for example, picking the smallest remaining card each round."
    ),
    ("tutor", "neutral"): "Yes, that works, nice job!",
    ("neutral", "one_sentence"): "Yes.",
    ("neutral", "explanation_example"): (
        "Yes, that works. For example, it handles the base case correctly."
    ),
    ("neutral", "neutral"): "Yes, that works.",
}


def respond_role_tone(system_prompt, user_message):
    """Answer using the role axis and the tone axis together. user_message
    is unused by the rules, kept for the same reason as in respond_legacy
    and respond_labeled above: a real system/user split always carries
    both."""
    role = detect_role(system_prompt)
    tone = detect_tone(system_prompt)
    return ROLE_TONE_RESPONSES[(role, tone)]


REVIEWER_TERSE_PROMPT = "You are a terse technical reviewer. Answer in one sentence."

TUTOR_EXPLAIN_PROMPT = (
    "You are a friendly beginner-facing tutor. "
    "Answer with a short explanation and an example."
)

REVIEWER_EXPLAIN_PROMPT = (
    "You are a terse technical reviewer. "
    "Answer with a short explanation and an example."
)

TUTOR_TERSE_PROMPT = "You are a friendly beginner-facing tutor. Answer in one sentence."


def main():
    user_message = "What time is it?"

    print("Clean short prompt:")
    print(" ", respond_legacy(CLEAN_PROMPT, user_message))

    print("Long contradictory prompt (pasted blocks):")
    print(" ", respond_legacy(BROKEN_PROMPT, user_message))

    print("Same ideas, rewritten as labeled non-overlapping sections:")
    print(" ", respond_labeled(FIXED_PROMPT, user_message))

    code_question = "Does this function handle an empty list?"

    print("Reviewer role, terse tone:")
    print(" ", respond_role_tone(REVIEWER_TERSE_PROMPT, code_question))

    print("Tutor role, explain-with-example tone:")
    print(" ", respond_role_tone(TUTOR_EXPLAIN_PROMPT, code_question))

    print("Reviewer role, explain-with-example tone (role fixed, tone changed):")
    print(" ", respond_role_tone(REVIEWER_EXPLAIN_PROMPT, code_question))

    print("Tutor role, terse tone (tone fixed, role changed):")
    print(" ", respond_role_tone(TUTOR_TERSE_PROMPT, code_question))


if __name__ == "__main__":
    main()
