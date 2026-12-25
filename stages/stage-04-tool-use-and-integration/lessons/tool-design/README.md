# Tool design and schemas

## The idea in a paragraph

A tool set is an interface read by something that only sees text: names, descriptions, schemas and whatever the tools send back. That reader has two separate jobs. It has to pick the right tool, or decide that none fits, and then it has to fill in the arguments. The two fail for different reasons, so measure them separately. Good design starts from the tasks people need done, not from the endpoints your backend happens to have, and a change is judged by running the same test requests before and after it. For the mechanics of calls and results, see [the tool calling lesson](../../../stage-03-llms-and-apis/lessons/tool-calling/README.md). For schema subsets and strict mode, see [the structured outputs lesson](../../../stage-03-llms-and-apis/lessons/structured-outputs/README.md). This lesson covers which tools should exist and how to tell them apart.

## How it works

### Start with the tasks

Write down real requests the agent must handle, in the words a user would type. Include requests that no tool should answer. This list decides which tools exist and later becomes your test set.

Then draft the smallest set of tools that covers it. One tool per meaningful job is a reasonable default. If two steps always happen in the same order, your code can do both inside one tool, which saves a model turn. Merging has a price: you may need a mode or action argument, some other arguments may only apply to some modes, and permissions get harder to express. Keeping reads and writes in separate tools also tends to be safer.

Some protocols let a tool carry hints such as "read only" or "destructive". A hint enforces nothing, and one from an untrusted server tells you little.

### Names

The name is the first thing that separates one tool from another. A verb plus an object, in a consistent pattern, works well: `find_costumes`, `reserve_costume`, `record_return`. Words like `get`, `handle`, `process` or `data` say almost nothing. When one model is given tools from several services, a shared prefix per service or resource helps group them. Whichever scheme you choose, check it against your test requests. Allowed characters and lengths differ; plain letters, digits and underscores are likely safest.

### Descriptions

Start with the boundary: which requests belong here and which go to a neighbour. Then say what happens when the tool runs, including side effects and limits, and what the reply holds and leaves out. For each test request, try to name the right tool using only the definitions. Where you hesitate, the text is not finished.

Read descriptions as a set, not one at a time. Two can each be accurate and still overlap; redraw the boundary or remove one.

Definitions cost input tokens, so spend words on what decides the choice.

Names and descriptions from a server you do not control are text your model reads, so they can steer it. Read them before you connect the server, and again when they change.

### Parameters

A parameter name should say which thing it means: `costume_code` rather than `id`, `show_date` rather than `when`. Use an enum for a closed list. State formats and units. Flat shapes are generally easier to fill than a free-form nested object. Mark which parameters are required, and give optional ones a sensible default, so that a missing value leads to a question and not a guess.

Prefer identifiers the model can read or has just been shown. If a later call needs a code, an earlier result has to supply it, or the model is left to guess one.

At least one API lets a definition include usage examples, which can show conventions a schema cannot, such as which optional fields go together. Advice is mixed, so test it.

### Results and errors

What a tool returns is part of the interface. Return what informs the next step, not a raw database record. Offer filters or pages for large sets. If you cut a result off, say so and say how to narrow the request.

An error should read like an instruction. Say what was wrong, which value caused it, what would be accepted, and what to do next, such as which tool to call. It likely helps to say whether trying again could work.

The next step you name has to be real. Advice that points to a tool that does not exist, or to a search that returns the refused item again, is worse than none.

Tools that write must also be safe to call twice. A reply can get lost and the call be repeated. If the repeat is answered with "already booked, pick another", a model that obeys will book a second item. Recognise the repeat, by who is asking or by a request id, and answer that it is already done.

### How many tools

There is no fixed limit. More tools cost more context and tend to raise the rate of wrong picks, mostly when the tools look alike.

When a set grows too large, try these in order of effort:

- Delete and merge.
- Expose only the tools relevant to this user or this stage of the task.
- Load definitions on demand by searching over names and descriptions.

On-demand loading adds a step and a new way to fail: the right tool is never retrieved. Test retrieval on its own by asking whether the needed tool was among those returned. A retriever that works well on documents is not guaranteed to work on tool definitions, so measure it on yours. Some APIs can also restrict which tools are allowed on one request while the full list stays in place. That may preserve the prompt cache, the provider's stored copy of the unchanged start of your input. Keeping the list in a stable order helps caching too.

### Testing tool choice

Run each task with the whole tool set present. Record calls, errors and tokens, then score:

- Was the right tool chosen?
- Were the arguments parseable, allowed and correct in meaning? A schema check answers the first two exactly. Meaning needs an expected value or a judge.
- When no tool fits, or a required value is missing, did the model decline or ask?
- When a task needs several calls, were all of them made, with none invented?

Accept every valid route. Include near-miss pairs that probe two similar tools. Group the failures by cause, such as a confused pair or a missing format. Change one thing and rerun everything, because a clearer description for one tool can plausibly pull requests away from another. Keep some tasks held out, unseen while you edit wording. Run cases more than once, since output can vary, and repeat the whole exercise when the model or the tool set changes. Renaming a tool or an argument can also break callers, so treat it as a breaking change.

## A small version in code

The [code folder](code/) holds a costume store for a community theatre, in plain Python with nothing to install. Run `python3 tool_design_demo.py` inside it. There are two drafts of the same tool set. Draft 1 is the kind of thing that appears when tools mirror a database:

```python
DRAFT_1 = [
    tool("get_item", "Get a costume item from the store.", ["id"],
         id={"type": "string"}),
    tool("search", "Search the store for a costume item.", ["q"],
         q={"type": "string"}),
    tool("update", "Update a costume item in the store.", ["id", "data"],
         id={"type": "string"}, data={"type": "string"}),
]
```

Draft 2 is built around jobs, with `find_costumes`, `reserve_costume` and `record_return`. Each definition lists its required parameters. The first of them takes a date so that it can return only free costumes:

```python
    tool("find_costumes",
         "Find costumes by era and size. Use to see what is available. "
         "With a show date, lists only costumes free that day. "
         "Does not book anything.",
         ["era", "size"],
         era={"type": "string", "enum": ERAS, "description": "Period of the costume"},
         size={"type": "integer", "description": "Chest size in inches"},
         show_date={"type": "string", "pattern": r"\d{4}-\d\d-\d\d",
                    "description": "Optional. Show date as YYYY-MM-DD"}),
```

A small lint pass, an automatic check of the definitions, flags vague names, missing parameter descriptions and pairs of descriptions that share many words. It also checks a few parameter names listed by hand: ones that should be enums, and `data`, an untyped catch-all that could hold anything. The overlap check is crude:

```python
        for other in tools[i + 1:]:
            if shared_share(t["description"], other["description"]) >= 0.5:
                findings.append(f"{t['name']} / {other['name']}: descriptions overlap")
```

For the choice test, **the chooser is not a model**. It picks the tool whose name, description and parameter names share the most words with the request, or nothing if no word is shared. A tie goes to the tool listed first. It does not read enum values, so "medieval" in a request earns no point, although the schema lists it:

```python
    best = max(tools, key=score)
    if score(best) < threshold:
        return None, {}
    args = {k: fill_argument(s, request) for k, s in best["params"].items()}
    return best["name"], {k: v for k, v in args.items() if v is not None}
```

The harness takes the chooser as an argument, so you can pass in a function that calls a real model. It runs eleven labelled requests, three of which no tool fits. One, "Reserve VIC-02 for me", has no date: the right behaviour is to ask for it, either by returning `ask_user` or by choosing the booking tool and leaving the date out for the program to request. The two jobs are scored apart:

```python
        name, args = chooser(request, tools)
        # Asking is right when the request lacks a required value.
        asked = name == ASK and job is not None and any(
            missing_required(t, expected, tools) for t in jobs[job])
        tool_ok = name is None if job is None else asked or name in jobs[job]
        # Compared by parameter name: order is ignored, extra values are wrong.
        args_ok = None if expected is None else asked or args == expected
        missing = missing_required(name, args, tools)
```

Arguments are compared by parameter name, so order is ignored and an invented value counts as wrong. Draft 1 gets some leniency (either lookup tool counts for a search), and it still ends like this:

```
tool selection: 4/11   argument values: 0/8
```

Three of those four correct picks are requests where choosing nothing was right. The argument score of 0 is partly by construction: draft 1 declares bare strings, so there is no stated format to aim for, and this stand-in has nothing to extract.

Draft 2 scores higher, but the lint is not silent about it:

```
lint:
  find_costumes / reserve_costume: descriptions overlap
```

Adding the date filter put "show" and "date" into both descriptions, which tipped them over the threshold. The boundary is still stated, so read this as a warning. In the results, the first mark is the tool choice, the second the argument values, and `-` means not scored:

```
  ok ok  find_costumes    Find victorian costumes in size 38
  NO NO  None             What medieval things do you have in a 42?
  ok ok  reserve_costume  Reserve VIC-02 for the show on 2027-03-12
  NO NO  None             Can you hold MED-01 for 2027-04-02?
  ok ok  reserve_costume  Reserve VIC-02 for me  [ask for: show_date]
  ok ok  record_return    VIC-01 came back and it is clean
  ok ok  record_return    Record the return of MED-01, it is damaged
  ok NO  record_return    VIC-02 is back with a torn sleeve  [ask for: condition]
  ok -   None             Refund my two tickets for Saturday
  NO -   find_costumes    What time does the show start?  [ask for: era, size]
  ok -   None             Who is directing the spring play?
tool selection: 8/11   argument values: 5/8
```

Four requests still go wrong. "What medieval things do you have in a 42?" and "hold" share no words with the right tool, so nothing is chosen. A question about when the show starts goes to `find_costumes`: it ties with `reserve_costume` on the word "show" and is listed first. The torn sleeve reaches the right tool, but the request never says "damaged", so the condition is left empty. That right tool with a missing value is why the two scores are separate.

Treat these numbers as a demonstration of the harness, not as evidence about wording. The drafts differ in many ways at once, so the scores cannot say which change helped, and the same author wrote the requests and definitions. This small version also has no multi-call case, held-out set, repeated runs or record of tokens and errors.

The other half is an error that names a next step. `booked_by` comes from the program, not from the model. A repeat by the same holder succeeds, and a clash returns a search that yields only free costumes:

```python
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
```

A scripted retry, again not a model, builds its next calls from the error's `next_arguments`. It then sends the successful booking twice:

```
reserve VIC-01 -> {'ok': False, 'reason': 'VIC-01 is already booked on that date', 'value': '2027-03-12', 'next_step': 'call find_costumes and pick a free one', 'next_tool': 'find_costumes', 'next_arguments': {'era': 'victorian', 'size': 38, 'show_date': '2027-03-12'}}
find_costumes  -> ['VIC-02']
reserve VIC-02 -> {'ok': True, 'costume_code': 'VIC-02', 'show_date': '2027-03-12'}
same call again -> {'ok': True, 'costume_code': 'VIC-02', 'show_date': '2027-03-12', 'already_done': True}
```

## Where it goes wrong

- One tool per backend endpoint, leaving the model to assemble the job.
- A description that never says when to choose something else.
- Assuming a schema-valid call is a correct one.
- Returning everything, then blaming the model for losing the thread.
- Testing only requests that should call a tool.
- Judging a wording change by the one example that prompted it.
- Treating a suggested tool count as a limit.
- Forcing a particular tool inside a test. A forced call measures nothing about choice.

## Check yourself

1. Why score tool selection and argument values separately?

<details>
<summary>Answer</summary>

They fail for different reasons and need different fixes. A wrong pick points to names, descriptions or overlap; a wrong value points to the parameter.

</details>

2. When is it reasonable to merge two tools into one?

<details>
<summary>Answer</summary>

When they always run together or serve one job, and merging does not hide actions with different risk levels behind one call.

</details>

3. What should a description say beyond what the tool does?

<details>
<summary>Answer</summary>

Where its boundary with neighbouring tools lies, what happens when it runs, including side effects and limits, and what the reply holds and leaves out.

</details>

4. A booking fails because the date is taken. What should the error contain?

<details>
<summary>Answer</summary>

The reason, the conflicting value, and a next step the model can actually take with the tools it has.

</details>

5. Why put requests that no tool fits into the test set?

<details>
<summary>Answer</summary>

To check that the model declines or asks, and does not force a call onto the nearest tool.

</details>

6. You rewrite one description and its cases now pass. What next?

<details>
<summary>Answer</summary>

Rerun the whole set, since a neighbouring tool may have lost requests. Then check any held-out cases.

</details>

7. An agent with many tools often picks the wrong one. Name two remedies.

<details>
<summary>Answer</summary>

Merge or remove overlapping tools, and expose only the tools relevant to the user or stage. If you load on demand, test retrieval too.

</details>

8. In the demo, draft 2 has only one lint warning. Why does it still fail requests?

<details>
<summary>Answer</summary>

The lint cannot tell whether real phrasings reach the right tool. Here the chooser matches words, so "hold" misses, "show" misleads and "torn sleeve" leaves the condition empty.

</details>
