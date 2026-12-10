"""A self-reflection loop on a small task: pick a meeting slot for three people.

Standard library only. The "models" are scripted fakes, so no key is needed.
"""
import re

DAY = ("09:00", "17:00")
# Busy blocks are half-open [start, end): ending at 11:30 leaves 11:30 free.
BUSY = {
    "Asha": [("09:00", "10:00"), ("13:00", "14:00")],
    "Ben": [("10:00", "11:30")],
    "Noor": [("09:30", "10:30"), ("14:30", "15:30")],
}
# The task text carries the calendars, so a model judge is shown all the facts.
TASK = "Find a one-hour slot between 09:00 and 17:00 when all three are free. " + "; ".join(
    f"{name} busy " + ", ".join(f"{a}-{b}" for a, b in blocks)
    for name, blocks in BUSY.items())
# Order in which the scripted model tries slots.
PREFERENCES = [("14:00", "15:00"), ("11:30", "12:30"), ("15:30", "16:30")]


def minutes(text):
    """Turn "HH:MM" into minutes after midnight, or None for anything else."""
    if not isinstance(text, str):
        return None
    match = re.fullmatch(r"([01][0-9]|2[0-3]):([0-5][0-9])", text)
    return int(match[1]) * 60 + int(match[2]) if match else None


def read_slot(slot):
    """Return (start, end) in minutes, or None if the slot is malformed."""
    if not isinstance(slot, (tuple, list)) or len(slot) != 2:
        return None
    start, end = minutes(slot[0]), minutes(slot[1])
    return None if start is None or end is None else (start, end)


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


def weak_check(slot):
    """Too weak on purpose: only asks whether the first minute is free."""
    times = read_slot(slot)
    if times is None:
        return ['slot must be a pair of "HH:MM" times']
    return clashes(lambda a, b: a <= times[0] < b)


class Replay:
    """Fixed script: replays its replies, then repeats the last one."""

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, *shown):
        self.calls.append(shown)
        return self.replies[min(len(self.calls), len(self.replies)) - 1]


def scripted_model(chat):
    """A fake model, still fully scripted, that both proposes and reviews.

    To propose, it reads the "<name> busy HH:MM-HH:MM" problems in the
    conversation and takes its first preference that avoids those blocks. It
    does not read the calendars. To review, it always says PASS.
    """
    if chat[-1]["ask"] == "review":
        return "PASS"
    named = [(minutes(a), minutes(b)) for message in chat
             for problem in message.get("problems", [])
             for a, b in re.findall(r"\w+ busy (\d\d:\d\d)-(\d\d:\d\d)", problem)]
    for slot in PREFERENCES:
        start, end = read_slot(slot)
        if not any(start < busy_to and busy_from < end for busy_from, busy_to in named):
            return slot
    return PREFERENCES[-1]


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


def loop(generate, judge, max_rounds=3):
    """Generate, judge, feed the problems back, until a stop rule fires.

    status: "passed", "no_progress", "round_limit", "error" or "bad_limit".
    slot is None unless this judge passed it; a pass lists no evidence.
    history keeps every attempt with its problem list.
    """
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


def demo():
    stubborn = Replay([("14:00", "15:00")])
    changing = Replay([("09:00", "10:00"), ("10:00", "11:00"), ("13:00", "14:00")])
    # Every call to one_conversation starts a fresh conversation.
    generate, self_judge = one_conversation(scripted_model)
    proposer = lambda: one_conversation(scripted_model)[0]
    runs = [
        ("self-judge (same model, same conversation)", generate, self_judge),
        ("code check", proposer(), check),
        ("stubborn generator", stubborn, check),
        ("always a new bad slot", changing, check),
        ("weak code check", proposer(), weak_check),
    ]
    for label, propose, judge in runs:
        out = loop(propose, judge)
        print(f"\n== {label}")
        for number, (slot, problems) in enumerate(out["history"], 1):
            print(f"  round {number}: {slot[0]}-{slot[1]} -> "
                  f"{'; '.join(problems) or 'accepted'}")
        chosen = "-".join(out["slot"]) if out["slot"] else "none"
        print(f"  status: {out['status']}, slot: {chosen}, rounds: {out['rounds']}")
        if out["slot"]:
            print(f"  full re-check: {'; '.join(check(out['slot'])) or 'ok'}")


if __name__ == "__main__":
    demo()
