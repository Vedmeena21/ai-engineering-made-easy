# OpenAI (GPT)

## The idea in a paragraph

You use the GPT family by sending a request to a hosted API. In the Responses API, the request names a model and carries some input, and the response object that comes back is a record of one attempt: whether it finished, an ordered list of the things the model produced, and a token bill. Read the whole record instead of assuming it holds one string. Memory between calls does not happen on its own. Each call sees only what is in its context, which you either send again or ask the service to attach.

## How it works

### The request

A small request needs only `model` and `input`. The input can be bare text. If you resend history yourself, it becomes a list of items. Other common fields:

- `instructions`: optional top-level guidance for this one response.
- `max_output_tokens`: an optional ceiling on what the model generates.
- `previous_response_id` or `conversation`: history held by the service. Use one or the other, never both.
- `store`: whether the response is kept for later retrieval and chaining. If you leave it out, it is true.

A request that is rejected, for example for a bad parameter, comes back as an HTTP error with no response object. Which settings and features you get depends on the model and the endpoint. For example, some models reject sampling settings such as temperature while reasoning is on, so check this when you switch models. Keys and retry behaviour are covered in [authentication](../authentication/README.md) and [rate limiting](../rate-limiting/README.md).

### Instructions and roles

Messages in the input carry a role. A `developer` message holds the rules of your application and ranks above `user`, which holds what the end user asks. An `assistant` message is earlier model output replayed as history. A `system` role is also accepted and ranks with `developer`.

The top-level `instructions` field also outranks user input. It behaves like developer guidance but has a shorter lifetime, explained under conversation state. Ranking only steers the model. Do not treat it as a security boundary. Keep permission checks in your own code.

### The response and its output items

Read `id`, `status`, `incomplete_details`, `error`, `output` and `usage`. The `output` field is an ordered list of typed items, and both its length and order depend on what the model did. Branch on the `type` of each item.

- `reasoning`: the model's thinking step. It is not answer text, and it may come before the message, so the first item is often not the reply. See [reasoning models](../reasoning-models/README.md).
- `message`: has the assistant role and a `content` list of parts. An `output_text` part carries text in `text`. A `refusal` part carries an explanation in `refusal`.
- `function_call`: a request for your application to do something, with `name`, `arguments` (a JSON string) and `call_id`. A response can hold one and no message at all. The model cannot continue that task until you run it and send the result back, tied to the same `call_id`. See [tool calling](../tool-calling/README.md).

Skip or log item types you do not recognise instead of crashing. There can also be more than one message. Some assistant messages carry a `phase` label that separates progress notes from the final answer; keep it when you replay them.

A refusal by the model is a different part type, not a status or an error, so code that gathers only `output_text` gets an empty string.

You may see `response.output_text` in SDK code. The SDK assembles it from the text parts, so raw JSON has no such key, and it tells you nothing about refusals or calls.

For JSON-shaped replies, see [structured outputs](../structured-outputs/README.md).

### The output limit and finish status

The `max_output_tokens` cap is one shared allowance. Thinking and some hidden formatting draw on it as well as the words you read, and hidden reasoning is billed as output. A small limit can therefore be spent entirely on thinking. You then get an incomplete response, possibly with no message at all, and you still pay for it. In other cases the message is there but cut off. Treat the limit as a ceiling, not as a way to ask for a short answer.

Read `status` before anything else.

- `completed`: the attempt finished.
- `incomplete`: look at `incomplete_details.reason`. The two to know are `max_output_tokens` and `content_filter`, and your code needs a fallback for any other reason. Running into the context window can report the same `max_output_tokens` reason, and then raising the output limit will not help: shorten what you send.
- `failed`: look at `error`, which has a `code` and a `message`.
- `in_progress`, `queued`, `cancelled`: these matter mainly for background or [streamed](../streaming/README.md) work.

So failure has two layers, a rejected HTTP request and a response that reports incomplete or failed. Check both. Partial text may be fine to show a person with a warning, but anything a program will parse should normally be discarded.

### Usage

`usage` reports `input_tokens`, `output_tokens` and `total_tokens`, the last being the sum of the first two. Cached input and reasoning tokens appear in detail fields, and they are subsets of the totals, not extras. Do not add reasoning on top of output. Record it for incomplete responses too, and allow for null while a response is unfinished. Cached input is explained in [prompt caching](../prompt-caching/README.md).

### Conversation state

The model call itself is stateless. There are three ways to give a turn its past.

1. **Resend history.** Keep a list and send all of it each turn. Append every output item, not only the text, so reasoning and calls survive. This works with `store` set to false.
2. **Chain with `previous_response_id`.** Each call carries just the latest turn plus the earlier response's `id`. You save on upload, not on money: the model reads the earlier turns again and they count as input each time, some possibly at a cached rate. Do not count on chaining from a response that was not stored.
3. **Use a stored conversation.** You create a conversation object once and name it in `conversation` on later calls. The service supplies what it already holds, and after a finished reply it files your new turn and the model's items there. The ID works across sessions.

Top-level `instructions` are not inherited by a chained turn. A `developer` message in `input` stays in the chain, so put standing rules there and one-off guidance in `instructions`.

Storage is also a privacy decision. Stored responses are kept for a limited period and can be deleted sooner; once one is gone you cannot chain from it. Items attached to a stored conversation do not expire, including those of responses made within it. Setting `store` to false keeps nothing for retrieval, which is not a promise about other logging.

The context window covers input, output and reasoning together. By default an input that is too large is rejected, so trim old turns or compact them. Compaction means replacing earlier history with a much shorter stand-in that keeps what later turns need.

### Choosing a tier

Tiers trade capability against price and speed, and versions change often. Begin with the mistake that would hurt you most.

1. Write a few inputs likely to provoke that mistake, plus some everyday ones.
2. Give each a pass rule you can apply without debate.
3. Start on the cheapest tier and run them all.
4. Move up a tier only when a rule fails and a better prompt does not fix it.
5. Note what each passing case cost, with retries counted, and how long it took.

Run the same cases again before you switch versions. A cheaper token may not mean a cheaper finished task. Where a dated snapshot of a model is offered, pinning it keeps behaviour steadier than a name that can move to a newer version.

### What is particular to this family

The family's main API is Responses: typed output items, reasoning that shares the output budget, and history the service can hold for you. Many of the same models are also reachable through the older Chat Completions endpoint, sometimes with fewer features, such as limits on tool calling. Responses is recommended for new work. Field names differ.

| Idea | Chat Completions | Responses |
|---|---|---|
| Messages sent | `messages` | `input`, plus optional `instructions` |
| Result | `choices[0].message` | `output` item list |
| Why it stopped | `finish_reason` | `status` and `incomplete_details.reason` |
| Refusal | field on the message | content part |
| JSON schema setting | `response_format` | `text.format` |
| Output limit | `max_completion_tokens` | `max_output_tokens` |
| Token counts | `prompt_tokens`, `completion_tokens` | `input_tokens`, `output_tokens` |
| State | resend only | resend, chain or conversation |

## A small version in code

The file `gpt_demo.py` needs only Python, with no key or network. It **simulates** the service of a bicycle repair help desk: token counts are word counts, replies are scripted and the model name is made up, so it shows nothing about model quality. Stored conversations are not modelled.

`service = FakeResponses()` creates the fake, and `service.create(request)` stands in for an HTTP `POST` to `/v1/responses` with the request dictionary as the JSON body. Two helpers build that dictionary.

```python
def message(role, text):
    return {"type": "message", "role": role, "content": text}
```

```python
def build_request(input_items, **options):
    """Options left as None are not sent, so the service default applies."""
    request = {"model": MODEL, "input": input_items}
    request.update({k: v for k, v in options.items() if v is not None})
    return request
```

The script first prints one request and its response, with several response fields left out.

```text
--- request ---
{
  "model": "repair-desk-model",
  "input": [{"type": "message", "role": "user", "content": "My chain keeps slipping."}],
  "instructions": "Reply briefly.",
  "max_output_tokens": 100
}
--- response (trimmed) ---
{
  "id": "resp_1",
  "status": "completed",
  "incomplete_details": null,
  "error": null,
  "output": [
    {"type": "reasoning", "id": "rs_1", "summary": []},
    {
      "type": "message",
      "id": "msg_1",
      "role": "assistant",
      "status": "completed",
      "content": [
        {
          "type": "output_text",
          "text": "Bring it to the shop and a mechanic will take a look.",
          "annotations": []
        }
      ]
    }
  ],
  "usage": {
    "input_tokens": 6,
    "output_tokens": 32,
    "output_tokens_details": {"reasoning_tokens": 20},
    "total_tokens": 38
  }
}
```

The fake service rejects a bad state choice, builds the context from the earlier chain plus the new input, and saves it only when `store` is true.

```python
    def create(self, request):
        previous = request.get("previous_response_id")
        if previous and request.get("conversation"):
            raise RequestError("use previous_response_id or conversation, not both")
        if previous and previous not in self.stored:
            raise RequestError("previous_response_not_found")
        given = request["input"]
        if isinstance(given, str):
            given = [message("user", given)]
        items = self.stored.get(previous, []) + list(given)
        response = self._generate(request, items)
        if response["store"]:  # instructions are deliberately not saved
            self.stored[response["id"]] = items + response["output"]
        return response
```

While generating, it always emits a reasoning item first and charges for it. When the limit is smaller than reasoning plus reply, the status turns incomplete and the reply, text or refusal, is cut, sometimes to nothing.

```python
        limit = request.get("max_output_tokens")
        spent = REASONING_TOKENS + len(words)
        status, details = "completed", None
        output = [{"type": "reasoning", "id": "rs_%d" % self.count, "summary": []}]
        if limit is not None and limit < spent:
            status, details = "incomplete", {"reason": "max_output_tokens"}
            spent, words = limit, words[:max(limit - REASONING_TOKENS, 0)]
            part = dict(part)  # a cut-off refusal is trimmed the same way as text
            part["text" if "text" in part else "refusal"] = " ".join(words)
        if words:
            output.append({"type": "message", "id": "msg_%d" % self.count,
                           "role": "assistant", "status": status, "content": [part]})
```

On the client side, the reader walks items by type and message parts by type.

```python
def read_reply(response):
    """Walk output by item type, and messages by part type."""
    reply = {"status": response["status"], "text": "", "refusal": "", "calls": []}
    for item in response["output"]:
        kind = item["type"]
        if kind == "function_call":
            reply["calls"].append((item["call_id"], item["name"], item["arguments"]))
        elif kind == "message":
            for part in item["content"]:
                if part["type"] == "output_text":
                    reply["text"] += part["text"]
                elif part["type"] == "refusal":
                    reply["refusal"] += part["refusal"]
    return reply  # reasoning and unknown item types are skipped
```

The next function checks the status first. Refusals and calls are looked at before plain text.

```python
def describe(response):
    """Check status first, then look at what came back."""
    reply, status = read_reply(response), response["status"]
    if status == "failed":
        return "failed: %s" % (response["error"] or {}).get("code", "unknown")
    if status == "incomplete":
        reason = (response["incomplete_details"] or {}).get("reason", "unknown")
        return "incomplete (%s), partial text: %r" % (reason, reply["text"])
    if status != "completed":
        return "not finished: %s" % status
    if reply["refusal"]:
        return "refused: %s" % reply["refusal"]
    if reply["calls"]:
        return "wants calls: %s" % ", ".join(name for _, name, _ in reply["calls"])
    return "answer: %s" % reply["text"]
```

For resending, the history keeps every output item and then adds the next user turn.

```python
def extend_history(history, response, next_text):
    """Resending: keep EVERY output item, then add the new user turn."""
    return history + response["output"] + [message("user", next_text)]
```

The main script then asks about a bike's name three ways: with no state, with resent history and with a previous ID.

```python
    rules = message("developer", "You are the help desk of a bicycle repair shop.")
    history = [rules, message("user", "My bike is called Biscuit. It needs brakes.")]
    first = service.create(build_request(history, instructions="Reply briefly."))
    ask = "What is my bike called?"
    resent = build_request(extend_history(history, first, ask))
    chained = build_request(ask, previous_response_id=first["id"])
    for label, request in (("no state", build_request(ask)),
                           ("resend history", resent), ("previous id", chained)):
        r = service.create(request)
        assert ("Biscuit" in read_reply(r)["text"]) == (label != "no state")
        print("%-15s input_tokens=%-3d %s" % (label, r["usage"]["input_tokens"], describe(r)))
```

Run `python3 gpt_demo.py` in the `code` folder. After the two shapes, it prints this:

```text
--- normal turn ---
item types: ['reasoning', 'message']
answer: Bring it to the shop and a mechanic will take a look.
tokens: 4 in, 32 out
--- tiny output limit ---
item types: ['reasoning']
incomplete (max_output_tokens), partial text: ''
output tokens billed: 16
--- refusal ---
refused: I cannot help open a lock you do not own.
--- memory between turns ---
no state        input_tokens=5   answer: You have not told me its name.
resend history  input_tokens=35  answer: Your bike is called Biscuit.
previous id     input_tokens=35  answer: Your bike is called Biscuit.
--- store false, then chain ---
request rejected: previous_response_not_found
--- instructions on a chained turn ---
turn 1 instructions: 'Reply briefly.'
turn 2 instructions: None
developer message still in chain: True
```

The first item is reasoning, not the answer. The tiny limit bills tokens and returns no message. Without state the name is forgotten; resending and chaining recall it. Their equal input counts, and the `previous_response_not_found` rejection, are written into the fake to follow the documented billing rule and error name; the run does not demonstrate either.

The tests are in `test_gpt_demo.py`. Run `python3 -m unittest` in the same folder; there are 14 tests.

## Where it goes wrong

1. **First item read as the answer.** Symptom: a crash or empty text. Fix: walk `output` by type.
2. **Status ignored.** Symptom: a cut-off answer passes as whole. Fix: check `status` first.
3. **Tiny output limit.** Symptom: tokens billed, nothing to show. Fix: leave room for reasoning.
4. **Refusal parts skipped.** Symptom: a silent blank. Fix: read `refusal` parts too.
5. **Chaining assumed cheap.** Symptom: input usage keeps climbing. Fix: watch usage and shorten history.
6. **Instructions assumed to persist.** Symptom: behaviour changes on turn two. Fix: send them again.
7. **Only answer text replayed.** Symptom: calls and reasoning go missing. Fix: append every item.
8. **`store` left at its default.** Symptom: sensitive data is retained. Fix: decide it on purpose.
9. **Field names mixed between endpoints.** Symptom: rejected requests or missing fields. Fix: follow one column of the table.
10. **Model name copied from elsewhere.** Symptom: poor fit or wasted spend. Fix: run your own cases.

## Check yourself

1. Why is reading `output[0]` unsafe?

   Answer: It may be a reasoning item or a function call. The number and order of items vary.

2. A response is incomplete, has no message, and usage shows output tokens. What happened?

   Answer: Most likely the output limit was spent on reasoning before any visible text. Check `incomplete_details.reason`, and remember that a full context window can report the same reason.

3. Where does a refusal appear?

   Answer: As a `refusal` part inside a message.

4. Does chaining by ID lower the input bill?

   Answer: No. Earlier tokens in the chain are billed again as input.

5. Are top-level instructions inherited by a chained turn?

   Answer: No. Send them again.

6. When resending history, what do you append?

   Answer: Every output item from the response, not only the text, followed by the new user turn.

7. What happens if you omit `store`?

   Answer: The response is stored.

8. How do you pick a tier?

   Answer: Write cases around the failure you can least afford, give each a pass rule, start on the cheapest tier and move up only when a case fails.
