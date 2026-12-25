# Tool calling

## The idea in a paragraph

A language model cannot run code, open a file, or query a database. All it can do is produce text. Tool calling is the arrangement that lets it ask for those things anyway. Your program tells the model which functions exist, each with a name, a description, and a description of its arguments. When the model decides it needs one, it replies with a structured request instead of plain prose: this function, with these arguments. Your program reads the request, decides whether to run it, runs it, and sends the outcome back as a new message. The model then continues, and may ask again. For the tools you define, the model never executes anything. It writes a request that looks like a call, and your own code does the work. Provider-run built-in tools are a separate case, covered below.

## How it works

### What a tool definition contains

A tool definition has three parts the model can see.

- A name. This is the handle the model writes when it wants the tool, and the handle your program uses to find the function. Keep it short, unambiguous, and unique.
- A description. This is the only thing the model knows about what the tool is for and when to use it, so it works like a prompt, and improving it often matters a lot. Say what the tool does, what each argument looks like, what comes back, and when it should not be used.
- An input schema. This describes the arguments: which fields exist, their types, which are required, and which values are allowed.

Prefer shapes that cannot express nonsense. A timetable tool with two flags, `only_future` and `include_past`, allows both to be true at once. One field named `range` with the values `past`, `future`, and `all` allows no contradiction.

Here is one provider's shape for a definition, then for a call and its result. It is an example, not a standard.

```json
{"name": "get_invoice", "description": "Fetch one invoice by number. Use for billing questions only.",
 "input_schema": {"type": "object", "properties": {"number": {"type": "string"}}, "required": ["number"]}}

{"type": "tool_use", "id": "toolu_01", "name": "get_invoice", "input": {"number": "INV-204"}}
{"tool_use_id": "toolu_01", "content": "INV-204: 480.00 EUR, unpaid", "type": "tool_result"}
```

Other providers name things differently. Examples, none universal: the schema may be called `input_schema` or `parameters`; the call may carry its arguments as a JSON string or as an object; results may be blocks inside a user message, separate output items matched on an id, or messages with a dedicated tool role; the call id field has a different name in each; and some result formats have an error flag while others carry errors only in text.

Design choices matter as much as spelling. Every definition is sent as input on every request, so a long list costs tokens each time, and providers differ on how many tools they handle well at once. Narrow tools with clear boundaries tend to work better than overlapping ones, which force the model to guess. Fill in what your program already knows in code. If your session holds the customer's account number, a booking tool should not ask the model to supply it.

### The round trip

The whole mechanism is a loop.

1. Send the user's message together with the list of tool definitions.
2. The model replies. Either it answers in text, and you are done, or it includes one or more tool calls, each with a tool name, arguments, and an identifier. Some APIs also set a stop signal to tell you this happened.
3. For each call, your program looks up the tool, checks the arguments, runs the function, and captures the output or the error.
4. Append the model's reply exactly as it arrived, then the results, each tagged with the identifier of the call it answers.
5. Send the conversation again with the same tool list, and go back to step 2.
6. Stop when a reply contains no tool calls, or when a limit your program owns is reached.

Decide whether to run anything by looking at the calls themselves rather than the stop signal alone. A call whose arguments do not parse, for any reason, is an error, not a request, and is not run.

Keep the model's reply unchanged in the history, because some providers attach extra state to it that must be passed back. Keep the request and its results next to each other in the right order, since some APIs reject a history where they are separated. State handling varies too: some APIs remember the conversation on the server, others need the full history every time. Tools the provider runs itself return their results inside the same reply, and you send nothing back for those.

Most APIs also let you steer whether a call happens at all, with modes along the lines of auto (the model decides), required (some call must happen), named (one specific tool), and none (no calls). The names differ.

### Several calls in one reply

A single reply can contain more than one call. Capable current models do this when a task needs independent lookups, and most providers have a setting to encourage or disable it, with names and defaults that differ.

Always match results to calls by identifier, not by position or by tool name, because the same tool can be called twice in one reply with different arguments. Return exactly one result per call, together in the next message. If you skip a call, still return a result that says it was not run. A missing result is either an API error or a gap that confuses the model.

How you run the calls is your decision. Independent reads can run at the same time. Writes, shared state, and calls that depend on one another should run one at a time. If you run things concurrently, cap how many run at once and put a timeout on each. A call whose input is another call's output is not a parallel case; it appears as several turns of the loop.

### Validating before you run anything

Treat the model's arguments the way you would treat a form submitted by a stranger. This holds even for a well-behaved model, because it may have read a web page or another tool's output containing text that tries to steer it, and that text can end up in the arguments. For the same reason, text returned by tools is untrusted too.

A reasonable checklist:

1. Is the tool name one you defined? If not, refuse, and never look the name up anywhere broader than your own registry.
2. Can you read the arguments? Invalid JSON should become an error result, not a crash.
3. Are required arguments present, types right, values in the allowed list?
4. Are values within bounds: numeric ranges, string lengths, allowed folders, records that belong to the person asking?
5. If the tool changes something in the world, should a person or a policy approve it first?
6. Run it with a timeout and the least privilege that works.

Passing the schema check is not the same as being allowed. A call can match the schema and still be one that should not run: another user's record, a destructive action, a spending limit. Permission checks belong in your code. Many providers offer a strict mode that makes output follow the schema more reliably. That reduces the need for validation without removing it, and it does not touch authorization. Schema design and the validate-and-retry pattern are covered in the structured-output lesson.

### Returning errors to the model

A failed call still needs a result, or the conversation breaks. Where the API has an error flag on results, set it, and say in text what went wrong.

The model reads the error and can fix the arguments, pick another tool, or explain to the user. Naming the bad field and the allowed range gives it something to act on. A one-word "failed" gives it nothing, while a raw trace buries the useful part and exposes internals. Both a malformed request and a tool that ran but failed go back as results.

Three protections belong here. Limit retries, since a model can repeat the same bad call many times. Keep secrets out of error text: the model's context may be shown to users, logged, or reused, so a connection string that lands in an error message has escaped. Return a short, safe message and write the detail to a private log. And watch context growth: a large result is sent again on every later round, so truncate it or summarise it, and tell the model how to ask for more. If a model keeps misusing a tool, a better description is often the first fix.

Open-weight models may need their calls parsed out of text by your program. The protocol that lets many programs share one catalog of tools is covered in the MCP lesson.

## A small version in code

The demo below runs with only the Python standard library and no network. The model is scripted: it is just a function that returns pre-written replies, one per round. That makes the run repeatable, but no real model decided anything: whatever the "model" does was written in advance. The message shapes in the demo (`tool_calls`, `tool_results`, `is_error`, `id`) are invented for this lesson and follow no particular provider.

It implements argument validation, error results, private logging, and a round cap. It has no approval step, no timeouts, no ownership checks, and no concurrency. The hand-written validator handles flat arguments only, not nested objects or arrays.

Two tools are defined. One converts lengths and has a strict schema. The other always fails with a message that contains a fake password.

```python
def convert_length(value, from_unit, to_unit):
    result = value * LENGTH_UNITS[from_unit] / LENGTH_UNITS[to_unit]
    return f"{value} {from_unit} = {round(result, 4)} {to_unit}"


def lookup_rate(currency):
    # Simulates a backend failure whose raw message holds a secret.
    raise ConnectionError("connect to db.internal:5432 failed, password=hunter2")
```

The registry pairs each function with a description and an input schema.

```python
REGISTRY = {
    "convert_length": {
        "description": "Convert a length between units. Use for distances only, not temperature.",
        "input_schema": {
            "properties": {
                "value": {"type": "number", "minimum": 0, "maximum": 1e9},
                "from_unit": {"type": "string", "enum": sorted(LENGTH_UNITS)},
                "to_unit": {"type": "string", "enum": sorted(LENGTH_UNITS)},
            },
            "required": ["value", "from_unit", "to_unit"],
        },
        "run": convert_length,
    },
    # ... the lookup_rate entry is in the code file
}
```

The function that handles one call returns a pair of content and an error flag. For well-formed call objects it does not raise; a call whose name is not a plain string would still crash the lookup, which is a gap a real system must close.

```python
def execute_call(call, registry, private_log):
    tool = registry.get(call.get("name"))
    if tool is None:
        known = ", ".join(sorted(registry))
        return f"unknown tool '{call.get('name')}'. Available tools: {known}", True
    args = call.get("arguments", {})
    if isinstance(args, str):  # some APIs send arguments as JSON text
        try:
            args = json.loads(args)
        except ValueError:
            return "arguments were not valid JSON", True
    if not isinstance(args, dict):
        return "arguments must be a JSON object", True
    problems = validate(args, tool["input_schema"])
    if problems:
        return "invalid arguments: " + "; ".join(problems), True
    try:
        return str(tool["run"](**args)), False
    except Exception as exc:
        private_log.append(f"{call['name']} raised {exc!r}")  # detail stays in a private log
        return f"tool '{call['name']}' failed to run. Try again later or use another tool.", True
```

The `validate` function is a small hand-written checker in the same file, not a general schema library. Its problems become the error text. When the tool raises, the detail goes to a private log and the model only receives a short, safe message.

The loop itself is small.

```python
def run_conversation(model, registry, user_text, max_rounds=5, private_log=None):
    private_log = [] if private_log is None else private_log
    messages = [{"role": "user", "content": user_text}]
    for _ in range(max_rounds):
        reply = model(messages)
        messages.append({"role": "assistant", **reply})  # keep the reply as received
        calls = reply.get("tool_calls", [])
        if not calls:
            return messages, reply.get("text", "")
        results = []
        for call in calls:
            content, is_error = execute_call(call, registry, private_log)
            results.append({"tool_call_id": call["id"], "content": content, "is_error": is_error})
        messages.append({"role": "tool_results", "results": results})  # one result per id
    return messages, f"Stopped after {max_rounds} rounds without a final answer."
```

Every call gets exactly one result tagged with its id, all in a single message, and the `for` bound is the program-owned limit.

The scripted model and a helper for building calls:

```python
def scripted_model(replies):
    queue = iter(replies)

    def model(messages):
        return next(queue, {"text": "(script ended)"})

    return model


def call(call_id, name, **arguments):
    return {"id": call_id, "name": name, "arguments": arguments}
```

In the first scenario the scripted model asks for an unsupported unit, receives an error that names the allowed values, and corrects itself on the second try.

```
=== 1. one call, then an answer, with a bad unit corrected on retry
USER      Convert some lengths.
MODEL     call c1: convert_length({"value": 3, "from_unit": "furlongs", "to_unit": "m"})
RESULT    c1 [ERROR] invalid arguments: 'from_unit' must be one of ['cm', 'ft', 'km', 'm', 'mi'], got 'furlongs'
MODEL     call c2: convert_length({"value": 3, "from_unit": "mi", "to_unit": "km"})
RESULT    c2 [ok] 3 mi = 4.828 km
MODEL     3 miles is about 4.828 km.
FINAL     3 miles is about 4.828 km.
```

The third scenario asks for a tool that does not exist and for a tool that crashes, in one reply. Results are matched by id, x and y.

```
=== 3. unknown tool and a tool that raises
USER      Convert some lengths.
MODEL     call x: drop_tables({})
MODEL     call y: lookup_rate({"currency": "EUR"})
RESULT    x [ERROR] unknown tool 'drop_tables'. Available tools: convert_length, lookup_rate
RESULT    y [ERROR] tool 'lookup_rate' failed to run. Try again later or use another tool.
MODEL     I could not look that up right now.
FINAL     I could not look that up right now.

PRIVATE LOG (never sent to the model): ["lookup_rate raised ConnectionError('connect to db.internal:5432 failed, password=hunter2')"]
```

The password appears only in the private log, never in a result the model sees.

The fourth scenario is a stress case, not a typical run. The script repeats the same invalid call every round, and the demo uses a cap of 4 rounds. It shows why the cap exists.

```
=== 4. a runaway model hits the round cap
USER      Convert some lengths.
MODEL     call r0: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r0 [ERROR] invalid arguments: 'value' must be at least 0
MODEL     call r1: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r1 [ERROR] invalid arguments: 'value' must be at least 0
MODEL     call r2: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r2 [ERROR] invalid arguments: 'value' must be at least 0
MODEL     call r3: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r3 [ERROR] invalid arguments: 'value' must be at least 0
FINAL     Stopped after 4 rounds without a final answer.
```

Real models rarely behave like this, but your program cannot count on that. A cap on rounds, ideally with a limit on repeated failures and an overall time limit, makes the loop bounded.

## Where it goes wrong

- Believing the model runs your functions. It emits a request, and your code decides what happens.
- Running a call whose arguments are incomplete or do not parse. That is an error, not a request.
- Running whatever name and arguments arrive, or treating a schema-valid call as a permitted one.
- Forgetting a result when several calls arrive together, or matching results by position or tool name instead of id.
- Dropping or rewriting the model's own request in the history.
- No loop cap, and endless retries of the same failing call.
- Leaking secrets through error text, or returning errors so vague the model cannot fix anything.
- Letting large results pile up in the context.
- Assuming parallel calls are always independent or always safe to run together.
- Assuming one provider's field names, defaults, or limits apply everywhere.
- Forgetting that tool output is untrusted text, which can contain instructions aimed at the model.

## Check yourself

1. Who runs a function you defined, the model or your program?

<details>
<summary>Answer</summary>

Your program. The model only emits a request that names a tool and gives arguments.

</details>

2. Why does every call carry an identifier?

<details>
<summary>Answer</summary>

So each result can be matched to its call, even when the same tool is called twice in one reply.

</details>

3. When does the loop end?

<details>
<summary>Answer</summary>

When the model replies with no tool calls, or when your program reaches a limit it set, such as a maximum number of rounds or a time budget.

</details>

4. The model asks for a tool called `drop_tables` that you never defined. What do you do?

<details>
<summary>Answer</summary>

Run nothing. Return an error result that names the tools that do exist.

</details>

5. The arguments pass the schema check. Is it safe to run the call?

<details>
<summary>Answer</summary>

Not necessarily. A schema only describes shape. You still need to check permission, ownership, and bounds in your own code.

</details>

6. A tool crashes with a message that contains a connection string. What does the model get back?

<details>
<summary>Answer</summary>

A short error result, marked as an error where supported, saying what failed and what to try. The connection string stays in a private log.

</details>

7. A reply contains three calls and the second one fails. What do you send back?

<details>
<summary>Answer</summary>

Three results, one per id, in one message: normal results for the first and third, and an error result for the second.

</details>

8. Design question: your booking tool takes `customer_id` as an argument. Is that a good shape?

<details>
<summary>Answer</summary>

Usually not. Your program already knows who the customer is, so fill the value in code. Asking the model invites wrong or manipulated values.

</details>

9. Debug question: after a two-call reply, the model answers as if the second lookup returned the first one's data. What do you check?

<details>
<summary>Answer</summary>

Whether results were matched by position instead of id, and whether any call id is missing from the results message.

</details>
