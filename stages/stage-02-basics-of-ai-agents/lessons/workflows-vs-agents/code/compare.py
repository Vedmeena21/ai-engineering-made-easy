"""Is the pinned version of 'inkpress' (an invented package) at least 2.10.0?

Three designs answer the same question: workflow, agent loop, hybrid.
The model is a scripted fake: no key, no network, Python standard modules only.
Its mistakes are written in on purpose. They are not measured failure rates.
"""
import re

NEED = "2.10.0"
# Package names ignore case. The look-behind rejects names such as other-inkpress.
# It also matches inside comments, a deliberate flaw (see the stale comment case).
PIN = re.compile(r"(?<![\w.-])inkpress[ \t]*==[ \t]*([^\s#;]+)", re.IGNORECASE)


def numbers(version):
    """'2.9.1' -> (2, 9, 1). Anything that is not dotted digits -> None."""
    if re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,9})*", version):
        return tuple(int(part) for part in version.split("."))
    return None


def compare(found, need=NEED):
    """Numeric comparison: 'ok', 'too old', or 'unknown' for unreadable text."""
    have, want = numbers(found), numbers(need)
    if have is None or want is None:
        return "unknown"
    width = max(len(have), len(want))  # so that 2.10 equals 2.10.0
    have, want = (v + (0,) * (width - len(v)) for v in (have, want))
    return "ok" if have >= want else "too old"


def careless_compare(pinned_version, needed_version):
    """The scripted mistake: compares text, so "2.9.1" sorts after "2.10.0"."""
    if pinned_version >= needed_version:
        return "ok"
    return "too old"


class FakeModel:
    """A few if-statements in place of a model. Counts its calls."""

    def __init__(self, careless=False):
        self.careless = careless  # compare as text instead of using the tool
        self.calls = 0

    def __call__(self, job, history):
        self.calls += 1
        pin = PIN.search("\n".join(history))  # first match wins
        if job == "extract":
            return pin.group(1) if pin else "unknown"
        if job == "report":
            return "inkpress: " + history[-1]

        # job is "agent" or "finder": choose the next action
        if not history:
            return "read requirements.txt"
        if pin is None:
            # The agent finds included files only because of this rule, left out of the workflow: a scripted difference, not evidence of adaptability.
            include = re.search(r"(?m)^-r[ \t]+(\S+)", history[-1])
            return "read " + include.group(1) if include else "finish unknown"
        if job == "finder":
            return "finish " + pin.group(1)
        if history[-1] in ("ok", "too old", "unknown"):
            return "finish " + history[-1]
        if self.careless:  # skips the compare tool
            return "finish " + careless_compare(pin.group(1), NEED)
        return "compare " + pin.group(1)


def read(files, name):
    return files.get(name, "no such file")


def loop(model, files, job, cap):
    """The model picks each step. Code owns the two tools and the step cap."""
    history = []
    for _ in range(cap):
        verb, _, arg = model(job, history).partition(" ")
        if verb == "finish":
            return arg or "unknown"
        if verb == "read":
            history.append(read(files, arg))
        elif verb == "compare":
            history.append(compare(arg))
        else:
            history.append("no such action")
    return "unknown"


def extract(model, files):
    return model("extract", [read(files, "requirements.txt")])


def workflow(model, files):
    """Fixed path: read, extract, compare in code, report."""
    return model("report", [compare(extract(model, files))])


def agent(model, files):
    """The model decides what to read, whether to compare and when to stop."""
    return "inkpress: " + loop(model, files, "agent", cap=6)


def hybrid(model, files):
    """Fixed path, with a read-only finder loop when extraction is unusable."""
    found = extract(model, files)
    if compare(found) == "unknown":  # the gate: it cannot spot a wrong version
        found = loop(model, files, "finder", cap=4)
    return model("report", [compare(found)])


OLD = "inkpress==2.9.1\n"
INCLUDE = "-r pins/base.txt\n"
# name: (files, careless model). The right answer is "too old" in every case.
CASES = {
    "flat": ({"requirements.txt": OLD}, False),
    "nested": ({"requirements.txt": INCLUDE, "pins/base.txt": OLD}, False),
    "careless": ({"requirements.txt": OLD}, True),
    "stale comment": ({"requirements.txt": "# was inkpress==2.12.0\n" + INCLUDE,
                       "pins/base.txt": OLD}, False),
}


def main():
    for case, (files, careless) in CASES.items():
        for design in (workflow, agent, hybrid):
            model = FakeModel(careless)
            answer = design(model, files)
            print(f"{case:14} {design.__name__:9} {answer:18} calls={model.calls}")
    print("Correct answer in every case: too old. Failures are scripted, "
          "not measured rates.")


if __name__ == "__main__":
    main()
