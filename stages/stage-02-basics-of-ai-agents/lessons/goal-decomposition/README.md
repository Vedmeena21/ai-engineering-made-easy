# Goal decomposition

Assumes you have read [What are AI agents?](../what-are-ai-agents/README.md), which covers the agent loop, tools, step caps and the difference between a workflow and an agent.

## The idea in a paragraph

Some goals are too big for one reply or tool call. Goal decomposition turns such a goal into smaller subtasks that can each be run and checked, and records which ones must wait for others. Each piece is easier than the whole and can be checked. The price is more model calls and the risk of a wrong breakdown.

In the example, three people sharing a flat (Ines, Bram and Tao) paid bills in euros, Swiss francs and pounds. The goal: who pays whom, so that everyone has paid an equal share in euros?

## How it works

### The parts

- Planner: whatever produces the subtasks. It can be a model, you, or fixed code.
- Item: one subtask written as data, with a name, the tool to run and what it waits for.
- Dependency: "B needs the result of A".
- Done condition: a testable statement of what finished means for the goal.
- Plan check: code that inspects the plan before anything runs.
- Progress record: the items and their status, kept in a file outside the conversation that a person can also read.
- Limits: a cap on items, retries, new plans or steps.

Who decides the breakdown? If you write the subtasks in advance, it is a workflow, often built as prompt chaining: each model call works on the output of the one before. If a model chooses the subtasks for the input in front of it, more of the control sits with the model. When one model splits the job, hands the pieces to other model calls and combines what they return, Anthropic calls the pattern orchestrator-workers and still lists it among workflows.

### Dependencies, parallel work and combining

Recorded dependencies show the order to run in, which items could run at the same time and what a failure blocks. Items are independent when neither needs the other, even indirectly. The franc and pound rate lookups are independent, so a failed pound lookup leaves the franc work free to continue, as long as the run itself goes on. When the limit on new plans is reached, everything stops. Dependencies must not form a circle, or nothing in it can start.

Separate results then have to come back together, in a step that depends on all of the pieces. In the flat example a merge step joins the converted bills.

### Where to cut

In this lesson's design, a planner is given the goal and the facts needed to split it, and returns items, each with a tool, arguments and dependencies.

A weak breakdown for the flat is "load the bills, then settle everything". Nearly all the work hides inside the second item. A better one gives each currency its own rate item and conversion item, then merges, computes balances and lists the transfers. A failure then names its currency, and other branches survive.

A rule of thumb: cut where a result can be checked, where pieces can proceed without each other, and where you would want to redo one part alone. A piece is small enough when one worker with the available tools can do it and you can say how to check it. Finer pieces are easier to run but harder to plan. Chip Huyen suggests planning in levels: a rough plan first, then detail for one part at a time.

If one call does the job, do not split it. If the pieces never change, write a workflow. Splitting work does not require several agents. If you do hand a piece to another agent, tell it where its job stops, what it may use, what it is trying to find out and what shape the answer should take (Anthropic, multi-agent research system).

### Plan first, or decide as you go

A 2024 survey of agent planning (Huang et al.) names two orders of work.

**Decomposition-first** writes the whole list before running any of it. A careful version checks the list first, runs it in dependency order and checks the goal at the end.

**Interleaved decomposition** names only the next subtask, runs it, looks at the result and repeats. The first lesson's loop works this way.

A full plan can be inspected before anything happens, but it is written before any observation, so one wrong assumption can make later items wrong. Deciding as you go adapts to findings, but costs a model call per step and can drift from the goal. Neither wins in general. Many setups mix the two: keep a written list, work on one item at a time with a short loop inside it, and revise the list when needed.

Some named variants:

- Least-to-most prompting (Zhou et al., 2022) solves the simplest subproblem first and reuses each answer in the next.
- Plan-and-Solve (Wang et al., 2023) asks for a plan and its execution in one prompt.
- ReWOO (Xu et al., 2023) plans every tool call up front, with placeholders that later results fill in.
- ADaPT (Prasad et al., 2023) splits only when needed: try the task whole, split it if it fails, apply the same rule to each part, and stop at a maximum depth.

### Keeping track

A long job can outgrow the context window, the most text a model can read on one turn. With a progress file, each round reads it, does one ready item, checks it and updates its status.

Anthropic's long-running agent setup has a first agent that lists the features, each marked as not passing, and later sessions that each pick up a single one. This counters overreaching in one session and calling the job done too soon. In that coding-agent setup, Anthropic also saw the model damage a JSON list (a plain text data format) less often than a Markdown one.

### Retry or plan again

A retry repeats the same step, which makes sense when the failure is likely to pass, such as a timeout. A missing exchange rate is no short-lived fault: the same source will give the same answer, so the plan has to change.

This example's own design for planning again is: keep the finished items, tell the planner what failed and why, ask only for the remaining items, check the combined plan like the first one, and count the attempt against a limit.

Retrying, planning again and resuming can each run an action a second time. This lesson's advice for a payment or a sent message: first find out whether the earlier attempt already took effect.

## A small version in code

The code in the `code/` folder needs only Python 3, with no API key. The planner is a scripted fake: three prepared rules each turn a report into a list of items. It shows control flow, not planning skill. Data and rates are invented, and money is in integer cents.

An item has an `id`, `tool`, `needs`, `args` and `status`. Each `TOOLS` entry gives the function, its arguments, the stored results it reads, the name of its output and a check. Part of the table:

```python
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
```

`RECEIPTS` lists the bills. `look_up` returns a rate from a table or raises an error. `MAIN_RATES` has euros and francs, `BACKUP_RATES` has only pounds, and a rate is euro cents per 100 cents of the other currency. `convert` turns the bills in one currency into euro cents.

### The weak plan and the better one

`item` builds one item. The first two rules are the two breakdowns above:

```python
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
```

`settle_all`, the tool behind the weak plan, has no way to convert currencies. The first planner report holds the goal and the currencies found in the bills, which is what `branched_plan` loops over. That rule is a plain loop, so code could write this plan; a model is needed as planner only when code cannot list the pieces.

### Checking the plan

```python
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
```

It rejects a plan with nothing left to run, repeated ids, more than `MAX_ITEMS` (12) items, an unknown tool, wrong argument names, a `currencies` value that is not a list, a dependency on a missing item, an input that no directly needed item produces, or a circle. It does not otherwise check argument values, or whether the plan can reach the goal. The weak plan passes.

### Running ready items and handling failure

`run` keeps its plan, results, re-plan count and any pending report in `state`, and `save` writes that to the progress file. `execute` hands a tool its inputs, checks the result and stores it. `start` is the first report, `finished` lists the ids of done items, `log` prints a line, and `ran` counts items done this time, up to `max_items`.

```python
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
```

After the first failure the second rule, `branched_plan`, replaces the weak step. After the rate failure the third rule, `other_source`, keeps the previous plan and switches only the failed item to `fetch_rate`, a second source. `MAX_REPLANS` is 2, and rejected plans and failed items both count. There is no automatic retry.

### Checking the goal

```python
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
```

`PEOPLE` and `RECEIPTS` are the three names and the original bills. The check converts each bill with the recorded rate, applies the transfers and asks whether the three totals are within one cent of each other. It calls no tool, ignores item statuses and treats the looked-up rates as given.

Inside the plan, a balance is what a person paid minus an equal share: positive means the flat owes them money, negative means they owe it.

### The run

Running `python3 decompose.py` prints this:

```text
Goal: Work out who pays whom, so that everyone has paid an equal share in EUR. 
(the planner here is a scripted fake)

Rejected before running: c: nothing it needs produces rate:CHF 

First run: weak plan, then a branched one; stops after 4 items
ready together: load
  done load
ready together: settle
  failed settle: result failed its check
ready together: rate_CHF, rate_EUR, rate_GBP
  done rate_CHF
  done rate_EUR
  failed rate_GBP: no rate for GBP
ready together: convert_CHF, convert_EUR, rate_GBP
  done convert_CHF
stop: paused

Second run, resumed from the progress file
ready together: convert_EUR, rate_GBP
  done convert_EUR
  done rate_GBP
ready together: convert_GBP
  done convert_GBP
ready together: merge
  done merge
ready together: balances
  done balances
ready together: transfers
  done transfers
goal check: passed
stop: goal_met
re-plans used: 2
  Tao pays Ines 26.91 EUR
  Bram pays Ines 15.46 EUR
```

The `Rejected` line is a conversion with no rate item. In the first run the weak plan passes the plan check, but its one big step fails its own check. The branched plan passes too, but the pound lookup fails. Only that item changes, and the franc conversion goes ahead.

The run pauses after four finished items, and the second run resumes from the file without planning. Both allowed re-plans are used by then, so one more failure would end the run with `replan_limit`. In `test_decompose.py`, a faulty tool passes every item check and the goal check catches it.

## Where it goes wrong

- The plan runs unchecked. A plan that names a tool you do not have, or is far too long, can be rejected before anything runs (Huyen).
- The model says done and nobody checks.
- A check covers too little. The goal check here would pass a wrong exchange rate, because it uses the same rate the plan looked up.
- Finished work later proves wrong. The code never reopens a done item, and a failed goal check ends the run.
- An action with side effects runs twice. A crash between an action and the save repeats the item on resume. These tools change nothing outside the program.
- Without a limit on new plans, a planner that repeats a bad plan never stops.
- Hand-offs are vague. Agents given loose pieces can end up doing the same work twice while other work is left undone (Anthropic, multi-agent research system).

The named methods above date from 2022 and 2023, so their claims about what models can do may be out of date.

## Check yourself

1. What changes when item B depends on item A?
2. In the demo, why can the three rate lookups be ready together?
3. Why is "load, then settle everything" a weak breakdown?
4. What is the difference between decomposition-first and interleaved decomposition, and what is one cost of each?
5. Name two things the plan check in the code rejects, and one thing it does not look at.
6. A rate service times out once. Later, a source has no rate for a currency. Which calls for a retry and which for a new plan?
7. Would the goal check catch a wrong exchange rate? Why?
8. Why can resuming from a progress file be risky for a payment?

<details>
<summary>Answers</summary>

1. B waits for A and is blocked if A fails.
2. None of them needs another's result.
3. Nearly all the work is in one step, so it cannot be checked, run or redone in parts.
4. The first plans everything up front and can go stale. The second plans after each result, costing more calls and risking drift.
5. Any two of: nothing left to run, repeated ids, too many items, unknown tool, wrong argument names, missing dependency, missing input, a circle. It does not look at argument values or whether the plan reaches the goal.
6. Retry the timeout. Plan again for the missing rate.
7. No. It treats the looked-up rate as given.
8. A crash after the payment but before the save leaves the item unfinished in the file, so it runs again.

</details>

## Sources

1. Huang et al., "Understanding the planning of LLM agents: A survey" (2024). https://arxiv.org/abs/2402.02716. Taken: the terms decomposition-first and interleaved decomposition and their trade-off. Licence: arXiv non-exclusive.
2. Zhou et al., "Least-to-Most Prompting Enables Complex Reasoning in Large Language Models" (2022). https://arxiv.org/abs/2205.10625. Taken: the method and its name. Licence: arXiv non-exclusive.
3. Wang et al., "Plan-and-Solve Prompting" (2023). https://arxiv.org/abs/2305.04091. Taken: the name and the plan-then-carry-out prompt. Licence: CC BY 4.0.
4. Xu et al., "ReWOO" (2023). https://arxiv.org/abs/2305.18323. Taken: full plan up front with placeholders. Licence: CC BY 4.0.
5. Prasad et al., "ADaPT: As-Needed Decomposition and Planning with Language Models" (2023). https://arxiv.org/abs/2311.05772. Taken: splitting only after failure, recursively, to a maximum depth. Licence: arXiv non-exclusive.
6. Anthropic, "Building effective agents" (2024). https://www.anthropic.com/research/building-effective-agents. Taken: the prompt chaining and orchestrator-workers patterns. Licence: all rights reserved assumed.
7. Anthropic, "Effective harnesses for long-running agents" (2025). https://www.anthropic.com/research/effective-harnesses-for-long-running-agents. Taken: the feature list and progress file, the two failures and the JSON observation. Licence: unknown; all rights reserved assumed.
8. Anthropic, "How we built our multi-agent research system" (2025). https://www.anthropic.com/research/multi-agent-research-system. Taken: what a delegated subtask needs, and duplicated and missing work. Licence: unknown; all rights reserved assumed.
9. Chip Huyen, "Agents" (2025). https://huyenchip.com/2025/01/07/agents.html. Taken: checking a plan before running it and planning in levels. Licence: copyright of the author.
