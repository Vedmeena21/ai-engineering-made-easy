# Claude

## The idea in a paragraph

Using a Claude model through the Messages API comes down to one kind of call. You send a model name, a ceiling on output and the conversation so far, and you get back one assistant message made of typed blocks, plus a field that says why generation stopped. By default the server remembers nothing between calls, so your program owns the history. A sound client therefore does three things: it builds the history correctly, it reads the reply by block type, and it checks the stop reason before trusting the text. Model choice is a separate, testable decision.

## How it works

### The request shape

A call is a `POST` to `/v1/messages` on `api.anthropic.com`, with a JSON body and three headers:

- a credential header, covered in [authentication](../authentication/README.md);
- `anthropic-version`, a dated string that fixes the request and response contract;
- `content-type: application/json`.

The official SDKs set these. The version header lets the service change without silently breaking older clients. Within one version, existing parameters and fields are kept, but new optional inputs, new output fields and new values in existing lists may appear. Tolerate unfamiliar values.

Three body fields are required: `model`, `max_tokens` and `messages`. A minimal body looks like this, with a placeholder where the model name goes:

```json
{
  "model": "your-chosen-model",
  "max_tokens": 1024,
  "system": "Answer in two sentences at most.",
  "messages": [
    {"role": "user", "content": "What does a 404 status mean?"}
  ]
}
```

### The system prompt

Standing instructions, such as tone, role and rules that hold for the whole conversation, go in the top-level `system` field. It takes a string or a list of text blocks. It is not the first item of `messages`.

Some models also accept a message with the `system` role partway through the list, for an instruction that starts later without rewriting the top field. Others reject it, so check the documentation for your model. The top-level field remains the normal place.

### Messages, content blocks and statelessness

Each message has a `role`, `user` or `assistant`, and a `content`. When sending, `content` is either a list of blocks or a bare string that stands for one text block. A response always gives a list.

The ones you are most likely to meet are `text`, `thinking`, `redacted_thinking` and `tool_use`, alongside the calls and results of tools that run on the server. Pick blocks by their `type`. The first block is not necessarily the answer: thinking blocks come before the text, a tool turn mixes types, and `content` can even be empty.

Each call stands alone. For the second turn you send the first question, the first reply and the new question, all together. Input size and cost therefore grow as a conversation grows, and trimming it is your job. [Prompt caching](../prompt-caching/README.md) lowers the cost of a repeated prefix.

Turns are meant to alternate, and consecutive messages from the same role are merged into one turn. When you add a reply to history, append its whole `content` unchanged. Keeping only the text throws away blocks that a later request may require.

### What comes back

A successful reply is one JSON object. Trimmed to the parts you act on, with made-up values, it looks like this:

```json
{
  "role": "assistant",
  "content": [
    {"type": "text", "text": "It means the page was not found."}
  ],
  "stop_reason": "end_turn",
  "usage": {"input_tokens": 27, "output_tokens": 11}
}
```

`usage` reports the tokens the call consumed. Record it: it shows how input grows over a conversation and gives you figures to compare between models.

### Max tokens

`max_tokens` caps what one call may generate. It is not a target length. When the ceiling is reached, output is cut, possibly mid-sentence or mid-way through a tool call.

Thinking counts against the same ceiling, even when the thinking text is not shown to you. A value that was comfortable for a model that answers directly can, on a model that thinks first, run out before any answer text appears. Each model also has its own maximum, and some SDKs refuse very large values unless you use [streaming](../streaming/README.md).

You can also pass `stop_sequences`, a list of strings that end generation. The response names the one that matched.

### Stop reasons and what to do

First check the HTTP status. A failed request has no reply to read. A successful response has a `stop_reason`, and the useful question is what your client should do next.

#### Keep the loop going

With `tool_use`, the model is waiting for your code. Run every requested call and return the results in a user message, marking a failed one as an error. See [tool calling](../tool-calling/README.md).

With `pause_turn`, a loop of tools running on the server has paused. Append the content unchanged and call again with the same tools and no new user message. If the reply carries a container id, send it too, so the work resumes in the same workspace. Cap the number of repeats, and keep any text from before the pause.

#### Use what arrived

`end_turn` is a normal finish. An empty `content` can still occur, typically after tool results; check how you built the messages, and if needed add a new user message asking the model to continue. `stop_sequence` means one of your strings was produced, and the response says which.

#### Treat it as cut off

`max_tokens` means the output limit was hit. You can retry with a higher ceiling, or keep the partial reply in history and ask for the rest in a new user message. Never run a tool call that was cut off.

`model_context_window_exceeded` means input and output together filled the context window. A higher `max_tokens` does not help, so shorten or summarise the history.

#### Do not use it

With `refusal`, the safety system declined. It is not an answer, and resending it blindly is pointless. Read `stop_details`, allowing for a missing or unfamiliar category, then tell the user or follow a documented fallback to another Claude model.

With `schema_enforcement_failed`, the output did not match your schema. Discard it and run none of its tool calls; see [structured outputs](../structured-outputs/README.md).

The list can grow, so give your code a default branch that treats an unknown reason as unusable.

### Errors are a different thing

A stop reason says why a successful reply ended, and a refusal is one of those. An error means the request failed, and its body holds an `error` object with a `type` and a `message`.

Read the status before deciding to retry. A 400, 404 or 413 calls for changing the request, and 401, 402 or 403 for fixing the credential or account. A 429 belongs to [rate limiting](../rate-limiting/README.md), and server-side failures can be retried a limited number of times. Follow the `x-should-retry` header when present, remember that the SDKs already retry some failures, and log the request id.

### Choosing a tier by role

Model names change, so think in roles.

- **Most capable:** long, hard, multi-step work where a wrong answer is expensive. It tends to be the slowest and costliest.
- **Balanced:** the usual starting point for production work.
- **Fast:** high volume, short and well-defined tasks, tight latency.

Decide with your own cases. Collect real inputs, including awkward ones, each with a rule for passing. Run every candidate on them with the same prompts, compare quality, latency and token use, and take the cheapest that passes. You can start cheap and move up when cases fail, or start strong and step down once they pass.

Keep the model name in configuration, because models are retired.

### What is particular to this family

These rules change, so read the migration notes before changing the model string.

**Thinking blocks.** Some models think before answering, and some always do. The thinking arrives as blocks ahead of the text. The visible part may be a summary or empty, while an encrypted `signature` carries the full reasoning. A `redacted_thinking` block holds only encrypted data. Inside a tool loop that is still running, send the assistant content back exactly as received, empty and redacted blocks included. Once a turn is finished and outside any tool loop, leaving its thinking out is allowed, but not from between turns whose thinking you keep. Some models still bind each block to what came before it, so changing an earlier turn, the instructions or the tool list can cause an error or lose the block. Only appending remains the safe habit.

**Effort.** `output_config.effort` sets how many tokens the model tends to spend across thinking, text and tool calls, with levels from low to max. Support, levels and defaults differ by model. It trades depth against cost and latency, but it is not a hard limit; `max_tokens` is. Set it on purpose and test levels on your cases.

**No prefill.** Some older models let you end `messages` with a half-written assistant turn that the reply would pick up from. Many newer models reject this with a 400. To control how a reply starts or is formatted, say so in the system prompt, or use structured outputs.

**Sampling settings.** `temperature`, `top_p` and `top_k` are not dependable dials here. Depending on the `anthropic-version` value and the model, sending them can be a 400, in some cases even at default values. Leave them out and steer with the prompt.

**Forcing a tool.** Letting the model choose (`auto`) or forbidding tools (`none`) is safe. Forcing a tool is rejected by some models, and where it is accepted it skips thinking. Ask for the tool in the prompt and make its schema strict instead.

## A small version in code

The file `code/claude_messages_demo.py` uses only standard Python modules. It needs no network and no key. **It simulates the service:** a `FakeService` class replays scripted replies, the model name is a placeholder, no headers are sent, and its checks cover only a few mistakes in simplified form.

Run it and its tests like this:

```sh
cd code
python3 claude_messages_demo.py
python3 -m unittest -v
```

Building a request keeps `system` at the top level, copies the whole history and passes a container id along when there is one.

```python
def build_request(history, system, max_tokens, container=None):
    # system is a top-level field, not an entry in messages
    request = {"model": MODEL, "max_tokens": max_tokens, "system": system,
               "messages": copy.deepcopy(history)}
    if container:  # same server-side workspace as the earlier reply
        request["container"] = container
    return request
```

Reading a reply selects blocks by type and maps the stop reason to an action. Appending stores the content untouched.

```python
def blocks(reply, kind):
    return [b for b in reply["content"] if b["type"] == kind]


def visible_text(reply):
    # pick by type: the first block may be thinking, and content may be empty
    return "".join(b["text"] for b in blocks(reply, "text"))


ACTIONS = {
    "end_turn": "done", "stop_sequence": "done", "tool_use": "run_tools",
    "pause_turn": "resend", "max_tokens": "retry_bigger", "refusal": "stop_and_tell",
    "model_context_window_exceeded": "shorten", "schema_enforcement_failed": "discard",
}


def next_step(reply):
    """Return (action, visible_text). Unknown stop reasons are not safe to use."""
    action = ACTIONS.get(reply.get("stop_reason"), "discard")
    if reply.get("stop_reason") == "end_turn" and not reply["content"]:
        action = "ask_to_continue"
    return action, visible_text(reply)


def append_assistant(history, reply):
    # the whole content, unchanged: thinking blocks included
    history.append({"role": "assistant", "content": reply["content"]})
```

The loop acts on that answer.

```python
def converse(service, history, system, tools, max_tokens=200, max_calls=5):
    """Call until something other than a tool run, pause or cut-off happens."""
    container, so_far = None, ""
    for _ in range(max_calls):  # cap, so a repeating pause cannot loop forever
        status, reply = service.send(
            build_request(history, system, max_tokens, container))
        if status != 200:  # an error is not a reply
            return "error", reply["error"]["message"]
        action, text = next_step(reply)
        print("  stop_reason=%s -> %s  usage=%s"
              % (reply["stop_reason"], action, reply.get("usage")))
        container = (reply.get("container") or {}).get("id", container)
        if action == "retry_bigger":  # cut-off reply is dropped, tools never run
            if max_tokens >= MODEL_MAX_TOKENS:
                return "incomplete", so_far + text
            max_tokens = min(max_tokens * 2, MODEL_MAX_TOKENS)
            continue
        so_far += text  # keeps text written before a pause or a tool call
        if action in ("done", "run_tools", "resend"):
            append_assistant(history, reply)
        if action == "run_tools":
            history.append({"role": "user", "content": [
                run_tool(tools, call) for call in blocks(reply, "tool_use")]})
        elif action != "resend":
            if action in ("stop_and_tell", "discard"):
                del history[turn_start(history):]  # drop the whole exchange
            return action, so_far
    return "gave_up", so_far
```

On `retry_bigger`, the demo drops the cut-off reply and doubles the ceiling up to a made-up model maximum. That is its own choice; keeping the partial reply and asking for the rest is the other one. If the maximum is still not enough, the result is `incomplete`.

A refused or discarded reply takes its whole exchange with it: the question and any tool turns are deleted from history, so the next question does not resend them. The returned text is there for inspection, so check the action before showing it. `run_tool`, also in the file, turns a failing tool into an error result.

This is the real output for a scripted bus timetable chat, from the second question on:

```text
user: And the one after?
  stop_reason=max_tokens -> retry_bigger  usage={'input_tokens': 50, 'output_tokens': 20}
  stop_reason=end_turn -> done  usage={'input_tokens': 50, 'output_tokens': 20}
  result: ('done', 'The one after that is at 14:40.')
  messages sent in last request: 5
user: And the third?
  stop_reason=some_new_reason -> discard  usage={'input_tokens': 50, 'output_tokens': 20}
  result: ('discard', 'Maybe 15:10')
  messages sent in last request: 7
thinking dropped, inside the tool loop: "assistant turn in the active tool loop was changed"
thinking dropped, finished turn: accepted
```

The message count grows from 5 to 7 because every request carries the earlier turns. The made-up reason `some_new_reason` was discarded even though text came with it. The last two lines remove the same thinking block from the first tool turn: the simulated service refuses this while the tool loop is active and accepts it once the turn is finished.

## Where it goes wrong

1. Assuming block zero holds the answer, when it may be thinking or may not exist.
2. Saving only the reply text into history, which breaks tool loops on models that think.
3. Sending only the newest question and expecting the server to remember the rest.
4. Showing a cut-off reply as complete.
5. Giving a thinking model a tiny ceiling.
6. Treating a refusal as an HTTP error, or as an ordinary answer.
7. Retrying a 400 unchanged.
8. Copying older samples that set `temperature` or prefill the assistant turn.
9. Picking a model from a ranking table instead of your own cases.

## Check yourself

1. Which three body fields does every request need?

   Answer: `model`, `max_tokens` and `messages`.

2. Where do instructions for the whole conversation normally go?

   Answer: In the top-level `system` field.

3. How does the model know what was said in the first turn when you send the second?

   Answer: You send the earlier turns again as part of `messages`.

4. A reply stops with `max_tokens`. What do you have, and what can you do?

   Answer: An incomplete reply. Retry with a higher ceiling or ask for the rest in a new user message, and never run a cut-off tool call.

5. What do you send after `pause_turn`?

   Answer: The same history plus the unchanged assistant content, with the same tools and no new user message, and the container id if the reply had one.

6. Is a refusal an HTTP error?

   Answer: No. It is a successful response whose stop reason is `refusal`.

7. Your code reads `content[0]["text"]` and fails after a model change. What is a likely cause?

   Answer: The first block is now a thinking block, or the content is empty. Select blocks by type.

8. How do you choose between two tiers for a task?

   Answer: Run both on your own cases and take the cheaper one if it passes.

Last checked: December 2026.
