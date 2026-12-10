# Written for this repo. Ideas from: Anthropic Building effective agents and effective harnesses, Huyen Agents.
"""Goal decomposition with a FAKE planner (no API key, no network).

The planner replays prepared rules. It shows the control flow only, not how
well a real model plans. Money is in integer cents; all data is invented.
"""
import json
import os
import tempfile

GOAL = "Work out who pays whom, so that everyone has paid an equal share in EUR."
PEOPLE = ["Ines", "Bram", "Tao"]
RECEIPTS = [  # (id, payer, cents, currency)
    ("r1", "Ines", 9000, "EUR"), ("r2", "Bram", 3100, "EUR"), ("r3", "Tao", 4200, "CHF"),
    ("r4", "Bram", 2455, "EUR"), ("r5", "Ines", 1999, "GBP")]
MAIN_RATES = {"EUR": 100, "CHF": 105}  # EUR cents per 100 cents; GBP is missing
BACKUP_RATES = {"GBP": 117}
MAX_ITEMS, MAX_REPLANS = 12, 2

def look_up(table, currency):
    if currency not in table:
        raise ValueError(f"no rate for {currency}")
    return table[currency]

def convert(receipts, rate, currency):
    return [(rid, payer, (cents * rate + 50) // 100)
            for rid, payer, cents, code in receipts if code == currency]

def balances(rows):
    each, spare = divmod(sum(cents for _, _, cents in rows), len(PEOPLE))
    return {p: sum(c for _, payer, c in rows if payer == p) - each - (i < spare)
            for i, p in enumerate(PEOPLE)}

def transfers(owed):
    owed, moves = dict(owed), []  # copy: tools never change their inputs
    while any(owed.values()):
        payer, payee = min(owed, key=owed.get), max(owed, key=owed.get)
        amount = min(-owed[payer], owed[payee])
        owed[payer], owed[payee] = owed[payer] + amount, owed[payee] - amount
        moves.append((payer, payee, amount))
    return moves

# name: (function, argument names, inputs, output, check(result, *inputs))
# A tool is handed only its declared inputs and stores only its declared output.
TOOLS = {
    "load_receipts": (lambda: list(RECEIPTS), [], lambda a: [], lambda a: "receipts",
                      lambda out: bool(out)),
    "get_rate": (lambda currency: look_up(MAIN_RATES, currency), ["currency"],
                 lambda a: [], lambda a: f"rate:{a['currency']}", lambda out: out > 0),
    "fetch_rate": (lambda currency: look_up(BACKUP_RATES, currency), ["currency"],
                   lambda a: [], lambda a: f"rate:{a['currency']}", lambda out: out > 0),
    "convert": (convert, ["currency"], lambda a: ["receipts", f"rate:{a['currency']}"],
                lambda a: f"converted:{a['currency']}", lambda out, receipts, rate: bool(out)),
    "merge": (lambda *parts, currencies: sum(parts, []), ["currencies"],
              lambda a: [f"converted:{c}" for c in a["currencies"]],
              lambda a: "merged", lambda out, *parts: len(out) == sum(map(len, parts))),
    "balances": (balances, [], lambda a: ["merged"], lambda a: "balances",
                 lambda out, rows: sum(out.values()) == 0),
    "transfers": (transfers, [], lambda a: ["balances"], lambda a: "transfers",
                  lambda out, owed: all(m[2] > 0 for m in out)),
    # Too big on purpose: one step that has no way to convert currencies.
    "settle_all": (lambda receipts: transfers(balances([r[:3] for r in receipts if r[3] == "EUR"])),
                   [], lambda a: ["receipts"], lambda a: "transfers",
                   lambda out, receipts: all(r[3] == "EUR" for r in receipts)),
}

def item(item_id, tool, needs=(), **args):
    return {"id": item_id, "tool": tool, "needs": list(needs), "args": args, "status": "pending"}

def check_plan(items):
    """Return None if the plan can run, otherwise the reason it cannot."""
    by_id = {i["id"]: i for i in items}
    if not any(i["status"] == "pending" for i in items):
        return "empty plan"
    if len(by_id) != len(items) or len(items) > MAX_ITEMS:
        return "duplicate ids or too many items"
    for i in items:
        if i["tool"] not in TOOLS:
            return f"{i['id']}: unknown tool {i['tool']}"
        if set(i["args"]) != set(TOOLS[i["tool"]][1]):
            return f"{i['id']}: missing or unexpected arguments"
        if not isinstance(i["args"].get("currencies", []), list):
            return f"{i['id']}: currencies must be a list"
    for i in items:
        if any(n not in by_id for n in i["needs"]):
            return f"{i['id']}: depends on a missing item"
        produced = {TOOLS[by_id[n]["tool"]][3](by_id[n]["args"]) for n in i["needs"]}
        for wanted in TOOLS[i["tool"]][2](i["args"]):
            if wanted not in produced:
                return f"{i['id']}: nothing it needs produces {wanted}"
    ordered = set()
    for _ in items:
        ordered |= {i["id"] for i in items if ordered.issuperset(i["needs"])}
    return None if len(ordered) == len(items) else "dependency cycle"

def goal_problem(data):
    """Judge the transfers against the original receipts, without calling any tool."""
    paid = dict.fromkeys(PEOPLE, 0)
    for _, payer, cents, currency in RECEIPTS:
        if f"rate:{currency}" not in data and currency != "EUR":
            return f"no rate recorded for {currency}"
        paid[payer] += (cents * data.get(f"rate:{currency}", 100) + 50) // 100
    for sender, receiver, amount in data.get("transfers", []):
        paid[sender] += amount
        paid[receiver] -= amount
    return None if max(paid.values()) - min(paid.values()) <= 1 else f"unequal shares: {paid}"

def execute(todo, data):
    """Run one subtask and check its output. Raises if either goes wrong."""
    func, _, inputs, output, passes = TOOLS[todo["tool"]]
    given = [data[key] for key in inputs(todo["args"])]
    result = func(*given, **todo["args"])
    if not passes(result, *given):
        raise ValueError("result failed its check")
    data[output(todo["args"])] = result

def save(path, state):
    with open(path + ".tmp", "w") as f:  # write fully, then swap in
        json.dump(state, f)
    os.replace(path + ".tmp", path)

def run(planner, path, max_items=None, log=print):
    """Plan, check, execute in dependency order. Returns why the run stopped."""
    start = {"goal": GOAL, "currencies": sorted({r[3] for r in RECEIPTS})}
    state, ran = {"plan": [], "data": {}, "replans": 0, "report": start}, 0
    if os.path.exists(path):  # resume: saved plan, results and re-plan count
        with open(path) as f:
            state = json.load(f)
    while True:
        done = [i for i in state["plan"] if i["status"] == "done"]
        finished = [i["id"] for i in done]
        if state["report"]:  # a plan is wanted
            if state["replans"] > MAX_REPLANS:
                return "replan_limit"
            plan = done + planner.plan(state["report"])  # finished work is kept
            reason = check_plan(plan)
            if reason:
                log(f"plan rejected: {reason}")
                state["replans"] += 1
                state["report"] = {**state["report"], "rejected": reason}
            else:
                state["plan"], state["report"] = plan, None
            save(path, state)
            continue
        if len(done) == len(state["plan"]):
            problem = goal_problem(state["data"])
            log(f"goal check: {problem or 'passed'}")
            return "goal_failed" if problem else "goal_met"
        # Ready items do not need each other, so they could run in parallel.
        # Here they run one by one; their results meet in the item needing all.
        ready = [i for i in state["plan"]
                 if i["status"] == "pending" and set(finished).issuperset(i["needs"])]
        log("ready together: " + ", ".join(i["id"] for i in ready))
        for todo in ready:
            if ran == max_items:
                return "paused"
            try:
                # A crash before save() means this item runs again on resume, side
                # effects included. That is safe here because every tool is pure.
                execute(todo, state["data"])
            except Exception as error:
                log(f"  failed {todo['id']}: {error}")
                state["replans"] += 1  # saved now, so a restart cannot refill it
                state["report"] = {**start, "error": str(error), "failed": todo,
                                   "previous_plan": state["plan"], "done": finished}
                save(path, state)
                break
            todo["status"], ran = "done", ran + 1
            finished.append(todo["id"])
            save(path, state)
            log(f"  done {todo['id']}")

class ScriptedPlanner:
    """Fake planner: each prepared rule turns a report into a list of subtasks."""

    def __init__(self, rules):
        self.rules, self.reports = list(rules), []

    def plan(self, report):
        self.reports.append(report)
        return self.rules.pop(0)(report)

def weak_plan(report):  # one big, vague step does nearly everything
    return [item("load", "load_receipts"), item("settle", "settle_all", ["load"])]

def branched_plan(report):  # one branch per currency found in the input
    codes, plan = report["currencies"], []
    for c in codes:
        plan += [item(f"rate_{c}", "get_rate", currency=c),
                 item(f"convert_{c}", "convert", ["load", f"rate_{c}"], currency=c)]
    return plan + [item("merge", "merge", [f"convert_{c}" for c in codes], currencies=codes),
                   item("balances", "balances", ["merge"]),
                   item("transfers", "transfers", ["balances"])]

def other_source(report):  # keep the previous plan, change only the failed item
    return [dict(i, tool="fetch_rate") if i["id"] == report["failed"]["id"] else i
            for i in report["previous_plan"] if i["id"] not in report["done"]]

RULES = [weak_plan, branched_plan, other_source]

def main():
    print("Goal:", GOAL, "\n(the planner here is a scripted fake)\n")
    unlinked = [item("load", "load_receipts"), item("c", "convert", ["load"], currency="CHF")]
    print("Rejected before running:", check_plan(unlinked), "\n")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "progress.json")
        print("First run: weak plan, then a branched one; stops after 4 items")
        print("stop:", run(ScriptedPlanner(RULES), path, max_items=4))
        print("\nSecond run, resumed from the progress file")
        print("stop:", run(ScriptedPlanner([]), path))
        with open(path) as f:
            state = json.load(f)
        print("re-plans used:", state["replans"])
        for sender, receiver, cents in state["data"]["transfers"]:
            print(f"  {sender} pays {receiver} {cents / 100:.2f} EUR")

if __name__ == "__main__":
    main()
