"""SIMULATED DEMO: every response and number comes from a local fake model.
Nothing here says anything about real models. Stdlib only, offline, no API key.
"""
import random

BANNER = ("SIMULATED: every response and number below is invented by a local fake model.\n"
          "It says nothing about real models.")

# Built into the fake. The level picker is never given any of these.
THINKING_NEEDED = {"low": 200, "medium": 600, "high": 1800}  # tokens, before jitter
HIDDEN_PASS = {"low": 0.70, "medium": 0.88, "high": 0.95}    # true chance of a right answer
ANSWER_TOKENS, INPUT_TOKENS = 40, 100
PRICE_IN, PRICE_OUT = 1, 5                                   # made-up units per token

# 1. Two made-up response shapes, one record

def respond(shape, thinking, text, limit):
    """Build a response. The limit covers thinking first, then the answer."""
    used_thinking = min(thinking, limit)
    visible = min(ANSWER_TOKENS, limit - used_thinking)
    cut = used_thinking + visible < thinking + ANSWER_TOKENS
    shown = text[:len(text) * visible // ANSWER_TOKENS]
    if shape == "inside":  # output_tokens already includes thinking
        return {"stop": "length" if cut else "end",
                "items": [{"type": "thinking"}, {"type": "answer", "text": shown}],
                "usage": {"input_tokens": INPUT_TOKENS, "thinking_tokens": used_thinking,
                          "output_tokens": used_thinking + visible}}
    return {"state": "incomplete" if cut else "completed",  # "separate": two counts
            "steps": [{"kind": "thought"}, {"kind": "text", "value": shown}],
            "tokens": {"in": INPUT_TOKENS, "thought": used_thinking, "out": visible}}

def normalise(raw):
    """Return one record for either shape. Raise ValueError on anything unexpected."""
    try:
        if "usage" in raw:
            cut = {"length": True, "end": False}[raw["stop"]]
            answer = "".join(i["text"] for i in raw["items"] if i["type"] == "answer")
            use = raw["usage"]
            tin, thinking = use["input_tokens"], use["thinking_tokens"]
            visible = use["output_tokens"] - thinking  # do not add thinking twice
        else:
            cut = {"incomplete": True, "completed": False}[raw["state"]]
            answer = "".join(s["value"] for s in raw["steps"] if s["kind"] == "text")
            use = raw["tokens"]
            tin, thinking, visible = use["in"], use["thought"], use["out"]
        if min(tin, thinking, visible) < 0:
            raise ValueError("negative token count")
    except (KeyError, TypeError) as err:
        raise ValueError(f"malformed response: {err!r}") from err
    if cut:
        status = "partial" if answer else "empty"
    else:
        status = "answered" if answer else "no_text"  # finished, e.g. a tool request
    return {"status": status, "answer": answer, "input": tin,
            "thinking": thinking, "visible": visible}

def cost(record):
    return PRICE_IN * record["input"] + PRICE_OUT * (record["thinking"] + record["visible"])

# 2. Retry with a larger limit, up to a ceiling

def call_with_retry(call, limit, ceiling):
    """call(limit) returns a raw response. Every attempt is paid for."""
    if not 0 < limit <= ceiling:
        raise ValueError("need 0 < limit <= ceiling")
    spent, limits = 0, []
    while True:
        record = normalise(call(limit))
        spent += cost(record)
        limits.append(limit)
        if record["status"] not in ("empty", "partial") or limit == ceiling:
            return record, spent, limits
        limit = min(limit * 2, ceiling)

# 3. Pick a level from measured results only

def make_model(rng, hidden):
    """The fake model. The hidden rates stay inside this closure."""
    def model(task, level, limit):
        a, b, c = task
        thinking = int(THINKING_NEEDED[level] * rng.uniform(0.7, 1.3))
        right = rng.random() < hidden[level]
        return respond("inside", thinking, str(a * b + c + (0 if right else 1)), limit)
    return model

def make_tasks(rng, n):
    return [(rng.randint(10, 99), rng.randint(10, 99), rng.randint(10, 99)) for _ in range(n)]

def check(task, record):
    """Truncated answers fail, whatever text they hold. No stored labels."""
    a, b, c = task
    return record["status"] == "answered" and record["answer"] == str(a * b + c)

def evaluate(model, tasks, level, limit=4000):
    records = [normalise(model(task, level, limit)) for task in tasks]
    passed = sum(check(t, r) for t, r in zip(tasks, records))
    return {"rate": passed / len(tasks),
            "cost": sum(map(cost, records)) / len(tasks),
            "cut": sum(r["status"] != "answered" for r in records)}

def pick(model, tasks, bar):
    """Return (cheapest level meeting the bar or None, the results it used)."""
    results = {level: evaluate(model, tasks, level) for level in THINKING_NEEDED}
    good = [level for level, r in results.items() if r["rate"] >= bar]
    choice = min(good, key=lambda level: results[level]["cost"], default=None)
    return choice, results

# 4. Small versus large eval sets, many seeds (the scorer, not the picker, sees the truth)

def selection_study(n, bar, seeds, hidden=HIDDEN_PASS):
    counts = {"low": 0, "medium": 0, "high": 0, None: 0}
    for seed in range(seeds):
        model = make_model(random.Random(f"model-{seed}"), hidden)
        choice, _ = pick(model, make_tasks(random.Random(f"tasks-{seed}"), n), bar)
        counts[choice] += 1
    below = sum(k for level, k in counts.items() if level and hidden[level] < bar)
    return counts, below / seeds

def main():
    print(BANNER)

    print("\n1. Same work, two response shapes")
    for shape in ("inside", "separate"):
        record = normalise(respond(shape, 600, "1234", 1000))
        print(f"  {shape:8} {record}  cost={cost(record)}")

    print("\n2. Retry (the request needs 600 thinking + 40 answer tokens)")
    for start, ceiling in ((1000, 4000), (200, 4000), (620, 4000), (100, 400)):
        record, spent, limits = call_with_retry(
            lambda limit: respond("separate", 600, "1234", limit), start, ceiling)
        outcome = record["status"] if record["status"] == "answered" else (
            f"FAILED at ceiling ({record['status']})")
        print(f"  start={start:4} ceiling={ceiling} limits={limits} cost={spent} {outcome}")

    bar = 0.85
    print(f"\n3. Pick the cheapest level with pass rate >= {bar}")
    model = make_model(random.Random(1), HIDDEN_PASS)
    selection = make_tasks(random.Random(2), 100)
    chosen, results = pick(model, selection, bar)
    for level, r in results.items():
        print(f"  {level:6} pass={r['rate']:.2f} mean_cost={r['cost']:.0f} cut_off={r['cut']}")
    print(f"  picked: {chosen}")
    if chosen:
        holdout = evaluate(model, make_tasks(random.Random(3), 100), chosen)
        print(f"  {chosen} on 100 separate holdout tasks: pass={holdout['rate']:.2f}")
    tight = evaluate(model, selection, "high", limit=1500)
    print(f"  high with limit=1500: pass={tight['rate']:.2f} cut_off={tight['cut']} (cut off = fail)")

    print(f"\n4. Repeat the pick over 500 seeds (bar {bar})")
    print(f"  built in true pass rates: {HIDDEN_PASS}")
    for n in (10, 200):
        counts, below = selection_study(n, bar, 500)
        print(f"  {n:3} tasks: picked low={counts['low']} medium={counts['medium']} "
              f"high={counts['high']} none={counts[None]}; below the bar in {below:.1%}")

if __name__ == "__main__":
    main()
