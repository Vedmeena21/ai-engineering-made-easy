# Reasoning models

## The idea in a paragraph

A reasoning model is a language model trained to write working text before it commits to an answer. That text is made of ordinary tokens, generated one after another like any other output, so it costs money, takes time and uses up room. The model can try an approach, check it and change course, but this adds no new facts: the model still has only the prompt, any tool results and what it picked up in training. Through an API this means a response has parts besides the answer, the bill and output limit cover them, and a setting usually controls how much of this work you buy.

## How it works

### Where the behaviour comes from

Asking an ordinary model to show its steps before answering is called chain-of-thought prompting. Reasoning models have that habit trained in. A common ingredient is reinforcement learning on problems whose results can be checked automatically, such as an exact value or a set of tests: the model makes attempts, and the successful ones are reinforced. Longer attempts that check themselves tend to do well on hard problems, so the working text grows.

At request time, more computation is spent on each question, most often as one longer generation. Other routes are to sample several answers and pick one by vote or with a checker (cost grows with the number of samples), or to revise an answer repeatedly. Revision helps much more when something outside the model, such as a test or a tool, says what is wrong. Without that signal, it can turn a right answer into a wrong one.

In an invented case, to find a meeting time the thinking might try 10:00, notice one person is busy, then try 14:00. The answer is just the time.

The line between reasoning and ordinary models is blurry. Many APIs let one model do both, with the thinking turned up, down or sometimes off.

### What comes back

| Part | What it is | What it is for |
|---|---|---|
| Thinking tokens | working text generated for this request | room to explore and check |
| Answer tokens | the text meant for the user | what your program consumes |
| Summary | a shorter readable account, if offered and requested | debugging and progress display |
| Opaque state | an unreadable form of the reasoning | lets a later request continue from it |
| Stop status | why generation ended | tells you whether the answer is whole |
| Usage counts | tokens in and out | what you paid for |

Raw thinking is often not returned. Depending on the API you may get nothing readable, a summary, or the full text. Hiding or summarising changes what you see, not what was generated or billed. A summary is also second-hand, not the reasoning itself.

So the first item in a response is not necessarily the answer. Select items by their type, check the status, and only then read the text. With tools, the model may think, ask for a tool, receive the result, think again and then answer. Each request in that loop has its own output limit, and the costs of all of them add up.

### Effort and the output limit

**Effort** is a coarse depth setting, often a few named levels. It is a tendency, not a promise of a token count, and it can influence the whole response, including how tools are used. Level names, allowed values and defaults differ between providers and models, so a setting copied from one model may mean something else on another. Some older interfaces take a token budget for thinking instead.

The **output limit** is a hard cap on everything generated, thinking and answer together. If it is reached during thinking, the answer is empty. If it is reached during the answer, the answer is partial. Either way you pay, and the HTTP call itself still succeeds. The reliable signal is the stop status, whose name varies.

Use effort to steer depth and the limit to protect spend. A very small limit is not a way to ask for shorter thinking. It cuts the work off.

The context window, which covers input plus generation, is a separate ceiling.

### Cost and waiting

Thinking is billed at the output rate whether or not it is shown. Usage reporting differs, though. In some APIs the output count already includes thinking, with a sub-count giving the share. In others, thinking tokens are reported separately and have to be added. Mix these up and cost is counted twice or missed.

Latency rises with thinking, and the first visible answer token can arrive long after the request. Stream long requests or run them in the background so a client timeout does not discard paid work. When streaming, reasoning events arrive apart from answer events, so an interface needs a waiting state.

### Tools and history

After a tool request, the model often needs its earlier reasoning. A safe default is to append the whole assistant response to the history, every item unchanged and in order, then add the tool result. Do not drop items that have no visible text, since they may carry the state. Some APIs keep the state on the server and take an identifier instead. Rules about what must be resent differ, so follow the current documentation. Reasoning carried into a later turn can also be billed as input and take up context.

### Prompting

State the goal, the constraints, what counts as done and the output format. There is usually no need to script each intermediate step, or to add a line telling the model to reason in stages. Change depth with the effort setting. Advice on worked examples in the prompt varies, so test with and without them. Sampling settings such as temperature (how random the word choice is) are often restricted, ignored or rejected while a model thinks. Do not send them out of habit. Some APIs also turn thinking off, or return an error, if you force a particular tool or prefill the start of the answer, so check before combining them.

## A small version in code

The [code/](code/) folder has one script, `reasoning_demo.py`, and its tests. It runs offline with only Python. **Everything in it is simulated.** A local fake produces every response. The thinking needed per level, the prices, the true chance of a right answer at each level and the equal difficulty of every task are all invented and built in. The output shows client logic, not real model performance.

    cd code
    python3 reasoning_demo.py
    python3 -m unittest -v test_reasoning_demo

### One record from two response shapes

The fake can reply in two made-up shapes: one counts thinking inside the output count, the other reports it separately. A parser turns both into one record, so the rest of the program does not care which arrived. The snippets below also use helpers from the script: `cost` prices a record in invented units, `make_model` and `make_tasks` build the fake model and its arithmetic tasks, and `THINKING_NEEDED` lists the three levels.

```python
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
```

The status depends on whether there is answer text and whether the output was cut. The subtraction stops thinking being charged twice. A missing field or an unknown stop value raises an error rather than being guessed. A finished reply with no answer text, such as a tool request, gets its own status, `no_text`. Both shapes give the same result:

```text
1. Same work, two response shapes
  inside   {'status': 'answered', 'answer': '1234', 'input': 100, 'thinking': 600, 'visible': 40}  cost=3300
  separate {'status': 'answered', 'answer': '1234', 'input': 100, 'thinking': 600, 'visible': 40}  cost=3300
```

### Retrying a cut-off call

Repeating a cut-off call with identical settings tends to fail the same way. The wrapper retries only replies that were cut off. It doubles the limit, stops at a ceiling and adds up every attempt, including the useless ones.

```python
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
```

Here the fake request needs 600 thinking and 40 answer tokens:

```text
2. Retry (the request needs 600 thinking + 40 answer tokens)
  start=1000 ceiling=4000 limits=[1000] cost=3300 answered
  start= 200 ceiling=4000 limits=[200, 400, 800] cost=6500 answered
  start= 620 ceiling=4000 limits=[620, 1240] cost=6500 answered
  start= 100 ceiling=400 limits=[100, 200, 400] cost=3800 FAILED at ceiling (empty)
```

Starting at 200 costs nearly twice as much as starting at 1000, since the failed attempts are billed. Starting at 620 gets part of an answer, then pays for the thinking again. The last line stops at its ceiling instead of looping.

### Picking a level by measurement

To choose an effort level, build an eval set (tasks whose answers can be checked), run each level on it, then take the cheapest that meets your bar. A cut-off answer counts as a fail, whatever text it holds.

```python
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
```

The picker sees only measured results, never the rates built into the fake.

```text
3. Pick the cheapest level with pass rate >= 0.85
  low    pass=0.73 mean_cost=1283 cut_off=0
  medium pass=0.91 mean_cost=3356 cut_off=0
  high   pass=0.95 mean_cost=9420 cut_off=0
  picked: medium
  medium on 100 separate holdout tasks: pass=0.81
  high with limit=1500: pass=0.12 cut_off=88 (cut off = fail)
```

`low` misses the bar and `high` costs much more, so `medium` wins. It is then measured on separate holdout tasks, because a score on the tasks used to make a choice can flatter that choice. Here it scores 0.81, under the 0.85 bar, although its built-in true rate is 0.88: even 100 tasks leave room for chance. Under a tight limit, `high` has most answers cut off and scores very badly.

### How much to trust a small eval set

The script repeats the whole selection over many seeds (independent random runs), once with 10 tasks and once with 200. The scorer, unlike the picker, knows the true rates and counts how often the chosen level is really below the bar.

```python
def selection_study(n, bar, seeds, hidden=HIDDEN_PASS):
    counts = {"low": 0, "medium": 0, "high": 0, None: 0}
    for seed in range(seeds):
        model = make_model(random.Random(f"model-{seed}"), hidden)
        choice, _ = pick(model, make_tasks(random.Random(f"tasks-{seed}"), n), bar)
        counts[choice] += 1
    below = sum(k for level, k in counts.items() if level and hidden[level] < bar)
    return counts, below / seeds
```

```text
4. Repeat the pick over 500 seeds (bar 0.85)
  built in true pass rates: {'low': 0.7, 'medium': 0.88, 'high': 0.95}
   10 tasks: picked low=70 medium=275 high=148 none=7; below the bar in 14.0%
  200 tasks: picked low=0 medium=455 high=45 none=0; below the bar in 0.0%
```

With 10 tasks, the pick was truly below the bar in 14.0% of runs. With 200, that did not happen in these runs, which does not mean it cannot. The larger set still chose the far dearer `high` 45 times. "None" means no level reached the bar on that small set. The exact frequencies depend on the invented rates and bar, but a handful of examples can point confidently at the wrong level.

## Where it goes wrong

**Reading the wrong item.** Code that takes the first item as the answer may get reasoning, an empty block or a tool request. Code that prints an empty string without checking the status hides a cut-off call.

**Saving money with a small limit.** In the demo's retry cases that costs more, because failed attempts are paid for. Lower the effort to spend less, and leave the limit enough room.

**Defaulting to the highest effort.** Lookup, short extraction, simple classification and formatting rarely need it. Extra thinking adds cost and delay, and on easy tasks a model may keep exploring after it has found the answer, sometimes making the result worse. Good candidates for more effort are multi-step maths and code, debugging, planning, tool-using agents and decisions that weigh many conditions. One option is to send easy traffic to a low level and escalate when a check fails.

**Treating visible reasoning as proof.** The text a model shows need not reflect what drove its answer. It can use a hint from the prompt without mentioning it, or give a justification that was not the real cause. Use it for debugging, not as an audit record.

**Trusting a long trace.** A self-checking trace can still end confidently wrong. Verify with code, tests or sources.

**Expecting thinking to fix every hard problem.** Performance can fall as problems grow longer and more complex, and more effort does not always recover it. How far this goes is still debated.

**Not retesting after a change.** The same level name on a different or newer model need not mean the same amount of thinking or the same quality. Run your eval set again, several times per task if results are noisy, and record pass rate, tokens, latency and cut-offs. Changing thinking settings between turns can also lose the discount for a reused prompt prefix (the prompt cache) on some APIs.

## Check yourself

1. An HTTP call succeeds but the answer text is empty. What is a likely cause, and where do you look?

<details>
<summary>Answer</summary>

Thinking used up the output limit before the answer began. Check the stop status.
</details>

2. You see a two-line summary but are billed for far more output. Why?

<details>
<summary>Answer</summary>

The full thinking is generated and billed. The summary only changes what you see.
</details>

3. Which control changes depth, and which caps spend?

<details>
<summary>Answer</summary>

Effort steers depth. The output limit is the hard cap on thinking plus answer.
</details>

4. In the demo, why does starting with a limit of 200 cost more than starting with 1000?

<details>
<summary>Answer</summary>

Two cut-off attempts are paid for before the third succeeds.
</details>

5. A model asks for a tool. What do you add to the history?

<details>
<summary>Answer</summary>

The whole assistant response, unchanged and in order, then the tool result, unless the API keeps that state for you.
</details>

6. One API includes thinking in its output count. What goes wrong if you add the thinking sub-count to it?

<details>
<summary>Answer</summary>

Thinking is counted twice, so the cost estimate is too high.
</details>

7. How do you choose an effort level, and why use more than a handful of tasks?

<details>
<summary>Answer</summary>

Take the cheapest level that meets your quality bar on your own checkable tasks, counting cut-offs as fails. A small set can easily pick a level that is really below the bar.
</details>

8. Can the shown reasoning prove why an answer was given?

<details>
<summary>Answer</summary>

No. It may omit or misstate what mattered.
</details>
