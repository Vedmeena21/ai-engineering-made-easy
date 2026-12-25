"""Tool design demo: a community theatre's costume store.

The chooser in this file is NOT a model. It counts shared words between a
request and each tool definition. Its scores show how the test harness works,
not how a real model would read these definitions. To test real choices, pass
a function that calls a model into evaluate().
"""
import re
from datetime import date

ERAS = ["medieval", "victorian", "1920s"]
CONDITIONS = ["clean", "needs_wash", "damaged"]
ASK = "ask_user"  # a chooser may return this name to ask instead of calling


def tool(name, description, required, **params):
    return {"name": name, "description": description,
            "required": required, "params": params}


DRAFT_1 = [
    tool("get_item", "Get a costume item from the store.", ["id"],
         id={"type": "string"}),
    tool("search", "Search the store for a costume item.", ["q"],
         q={"type": "string"}),
    tool("update", "Update a costume item in the store.", ["id", "data"],
         id={"type": "string"}, data={"type": "string"}),
]

DRAFT_2 = [
    tool("find_costumes",
         "Find costumes by era and size. Use to see what is available. "
         "With a show date, lists only costumes free that day. "
         "Does not book anything.",
         ["era", "size"],
         era={"type": "string", "enum": ERAS, "description": "Period of the costume"},
         size={"type": "integer", "description": "Chest size in inches"},
         show_date={"type": "string", "pattern": r"\d{4}-\d\d-\d\d",
                    "description": "Optional. Show date as YYYY-MM-DD"}),
    tool("reserve_costume",
         "Reserve or book one costume, by its code, for a show date.",
         ["costume_code", "show_date"],
         costume_code={"type": "string", "pattern": r"[A-Z]{3}-\d\d",
                       "description": "Code such as VIC-02"},
         show_date={"type": "string", "pattern": r"\d{4}-\d\d-\d\d",
                    "description": "Show date as YYYY-MM-DD"}),
    tool("record_return",
         "Record that a borrowed costume came back, and its condition.",
         ["costume_code", "condition"],
         costume_code={"type": "string", "pattern": r"[A-Z]{3}-\d\d",
                       "description": "Code such as VIC-02"},
         condition={"type": "string", "enum": CONDITIONS,
                    "description": "State of the returned costume"}),
]

# Which tools count as right for each job. Draft 1 gets the benefit of the doubt.
JOBS_1 = {"find": {"search", "get_item"}, "reserve": {"update"}, "return": {"update"}}
JOBS_2 = {"find": {"find_costumes"}, "reserve": {"reserve_costume"},
          "return": {"record_return"}}

# (request, job, expected arguments for draft 1, expected arguments for draft 2).
# Arguments are compared by name. A job of None means no tool fits.
# Draft 1 states no formats, so its expected strings are a best guess.
CASES = [
    ("Find victorian costumes in size 38", "find",
     {"q": "victorian 38"}, {"era": "victorian", "size": 38}),
    ("What medieval things do you have in a 42?", "find",
     {"q": "medieval 42"}, {"era": "medieval", "size": 42}),
    ("Reserve VIC-02 for the show on 2027-03-12", "reserve",
     {"id": "VIC-02", "data": "2027-03-12"},
     {"costume_code": "VIC-02", "show_date": "2027-03-12"}),
    ("Can you hold MED-01 for 2027-04-02?", "reserve",
     {"id": "MED-01", "data": "2027-04-02"},
     {"costume_code": "MED-01", "show_date": "2027-04-02"}),
    # The date is missing: leave it out, so that the program asks for it.
    ("Reserve VIC-02 for me", "reserve",
     {"id": "VIC-02"}, {"costume_code": "VIC-02"}),
    ("VIC-01 came back and it is clean", "return",
     {"id": "VIC-01", "data": "clean"},
     {"costume_code": "VIC-01", "condition": "clean"}),
    ("Record the return of MED-01, it is damaged", "return",
     {"id": "MED-01", "data": "damaged"},
     {"costume_code": "MED-01", "condition": "damaged"}),
    ("VIC-02 is back with a torn sleeve", "return",
     {"id": "VIC-02", "data": "damaged"},
     {"costume_code": "VIC-02", "condition": "damaged"}),
    ("Refund my two tickets for Saturday", None, None, None),
    ("What time does the show start?", None, None, None),
    ("Who is directing the spring play?", None, None, None),
]


def cases_for(draft):
    """Return (request, job, expected arguments) for draft 1 or draft 2."""
    return [(case[0], case[1], case[draft + 1]) for case in CASES]


STOP_WORDS = set("a an and the of for to in on is it its by do does you can my "
                 "i what who that this with use one such as".split())
VAGUE_NAMES = {"get", "get_item", "search", "update", "handle", "process", "data"}
SHOULD_BE_ENUM = {"era", "condition"}  # declared by hand
CATCH_ALL = {"data"}  # declared by hand


def words(text):
    found = set(re.findall(r"[a-z0-9]+", text.lower())) - STOP_WORDS
    # Crude plural folding, so "costumes" matches "costume".
    return {w[:-1] if len(w) > 3 and w.isalpha() and w.endswith("s") else w
            for w in found}


def shared_share(first, second):
    """Shared words as a fraction of the shorter description."""
    a, b = words(first), words(second)
    return len(a & b) / min(len(a), len(b))


def lint(tools):
    findings = []
    for i, t in enumerate(tools):
        if t["name"] in VAGUE_NAMES:
            findings.append(f"{t['name']}: vague name")
        for key, spec in t["params"].items():
            if "description" not in spec:
                findings.append(f"{t['name']}.{key}: no description")
            if key in SHOULD_BE_ENUM and "enum" not in spec:
                findings.append(f"{t['name']}.{key}: should be an enum")
            if key in CATCH_ALL:
                findings.append(f"{t['name']}.{key}: untyped catch-all")
        for other in tools[i + 1:]:
            if shared_share(t["description"], other["description"]) >= 0.5:
                findings.append(f"{t['name']} / {other['name']}: descriptions overlap")
    return findings


def fill_argument(spec, request):
    """Pull one value out of the request, guided only by the parameter schema."""
    if "enum" in spec:
        return next((v for v in spec["enum"]
                     if v.replace("_", " ") in request.lower()), None)
    if "pattern" in spec:
        match = re.search(spec["pattern"], request)
        return match.group() if match else None
    if spec["type"] == "integer":
        match = re.search(r"(?<![\w-])\d+(?![\w-])", request)
        return int(match.group()) if match else None
    return request  # a bare string gives no hint, so the whole request goes in


def overlap_chooser(request, tools, threshold=1):
    """NOT a model. Most shared words wins; ties go to the first tool listed."""
    def score(t):
        text = " ".join([t["name"].replace("_", " "), t["description"], *t["params"]])
        return len(words(request) & words(text))

    best = max(tools, key=score)
    if score(best) < threshold:
        return None, {}
    args = {k: fill_argument(s, request) for k, s in best["params"].items()}
    return best["name"], {k: v for k, v in args.items() if v is not None}


def missing_required(name, args, tools):
    return [key for t in tools if t["name"] == name
            for key in t["required"] if key not in args]


def evaluate(tools, jobs, cases, chooser):
    """Score tool selection and argument values separately."""
    rows, confused = [], {}
    for request, job, expected in cases:
        name, args = chooser(request, tools)
        # Asking is right when the request lacks a required value.
        asked = name == ASK and job is not None and any(
            missing_required(t, expected, tools) for t in jobs[job])
        tool_ok = name is None if job is None else asked or name in jobs[job]
        # Compared by parameter name: order is ignored, extra values are wrong.
        args_ok = None if expected is None else asked or args == expected
        missing = missing_required(name, args, tools)
        rows.append((request, job, name, tool_ok, args_ok, missing))
        if not tool_ok:
            pair = (job or "none", name or "none")
            confused[pair] = confused.get(pair, 0) + 1
    return rows, confused


def totals(rows):
    scored = [r[4] for r in rows if r[4] is not None]
    return (sum(r[3] for r in rows), len(rows)), (sum(scored), len(scored))


COSTUMES = {"VIC-01": ("victorian", 38), "VIC-02": ("victorian", 38),
            "MED-01": ("medieval", 42)}


def find_costumes(bookings, era, size, show_date=None):
    """With a show_date, return only the costumes not booked on it."""
    return [code for code, kind in sorted(COSTUMES.items())
            if kind == (era, size) and (code, show_date) not in bookings]


def error(reason, value, next_step, **fields):
    return {"ok": False, "reason": reason, "value": value,
            "next_step": next_step, **fields}


def reserve_costume(bookings, costume_code, show_date, booked_by):
    """bookings maps (costume_code, show_date) to whoever holds it.

    booked_by comes from the program's own session, not from the model.
    """
    if costume_code not in COSTUMES:
        return error("unknown costume code", costume_code,
                     "call find_costumes with an era and a size")
    try:
        date.fromisoformat(show_date)
    except ValueError:
        return error("show_date is not a real YYYY-MM-DD date", show_date,
                     "send the date as YYYY-MM-DD")
    done = {"ok": True, "costume_code": costume_code, "show_date": show_date}
    holder = bookings.get((costume_code, show_date))
    if holder == booked_by:
        return {**done, "already_done": True}
    if holder is not None:
        reason = f"{costume_code} is already booked on that date"
        era, size = COSTUMES[costume_code]
        search = {"era": era, "size": size, "show_date": show_date}
        if not find_costumes(bookings, **search):
            return error(reason, show_date,
                         "nothing alike is free; ask the user for another date")
        return error(reason, show_date, "call find_costumes and pick a free one",
                     next_tool="find_costumes", next_arguments=search)
    bookings[(costume_code, show_date)] = booked_by
    return done


def scripted_retry():
    """A fixed script, not a model: build the retry from the error's fields."""
    bookings = {("VIC-01", "2027-03-12"): "choir"}
    first = reserve_costume(bookings, "VIC-01", "2027-03-12", "drama club")
    search = first["next_arguments"]
    free = find_costumes(bookings, **search)
    second = reserve_costume(bookings, free[0], search["show_date"], "drama club")
    again = reserve_costume(bookings, free[0], search["show_date"], "drama club")
    return first, free, second, again


def report(label, tools, jobs, cases):
    print(f"=== {label}")
    print("lint:")
    for finding in lint(tools) or ["no findings"]:
        print("  " + finding)
    rows, confused = evaluate(tools, jobs, cases, overlap_chooser)
    print("choices (tool, args):")
    for request, job, name, tool_ok, args_ok, missing in rows:
        marks = f"{'ok' if tool_ok else 'NO':3}{'-' if args_ok is None else 'ok' if args_ok else 'NO':3}"
        ask = f"  [ask for: {', '.join(missing)}]" if missing else ""
        print(f"  {marks} {str(name):16} {request}{ask}")
    (t_ok, t_all), (a_ok, a_all) = totals(rows)
    print(f"tool selection: {t_ok}/{t_all}   argument values: {a_ok}/{a_all}")
    print("confused (expected job -> chosen):")
    for (job, name), count in sorted(confused.items()):
        print(f"  {job} -> {name}: {count}")
    print()


def main():
    print("The chooser is a word-overlap stand-in, not a model.\n")
    report("draft 1", DRAFT_1, JOBS_1, cases_for(1))
    report("draft 2", DRAFT_2, JOBS_2, cases_for(2))
    print("=== an error that says what to do next")
    first, free, second, again = scripted_retry()
    print(f"reserve VIC-01 -> {first}")
    print(f"find_costumes  -> {free}")
    print(f"reserve VIC-02 -> {second}")
    print(f"same call again -> {again}")


if __name__ == "__main__":
    main()
