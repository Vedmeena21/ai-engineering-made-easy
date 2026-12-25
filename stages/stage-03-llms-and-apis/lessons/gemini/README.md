# Gemini

## The idea in a paragraph

A Gemini call is one self-contained request: a model name, an ordered list of turns, and optional instructions, settings and function declarations. The reply is a structure, not a string: candidates made of typed parts, a reason each stopped, a verdict on your prompt and token counts. So a working program first decides what happened: the request failed, the prompt was refused, the reply was cut off or withheld, the model wants a function run, or there is a finished answer. With the request style used in this lesson, your code owns the conversation history.

## How it works

### Which API this covers

Google's documentation points new projects to the **Interactions API**. This lesson uses **generateContent**, which Google calls legacy and also says remains fully supported. Every turn and part stays in plain view, so it shows what a correct client has to do.

The names differ:

| Point | generateContent | Interactions |
|---|---|---|
| Input | `contents`, made of turns and parts | `input` |
| Reply | `candidates` | `steps` |
| How it ended | `finishReason` and `blockReason` | `status` |
| Function call and result | `functionCall`, `functionResponse` | `function_call`, `function_result` |
| History | you resend it | resend it, or pass `previous_interaction_id` |
| Safety block | in a successful response body | as an error |

Interactions are stored by default for a period. `store=false` opts out, which also rules out server-side chaining and background runs. With `previous_interaction_id`, only the conversation carries over: tools, system instruction and generation settings must be sent again.

### The request and the response

A request is a POST to `generativelanguage.googleapis.com`, on a versioned path ending in `models/{model}:generateContent`: the model is named in the address, not the body. Send the key as an `x-goog-api-key` request header, since a key placed in the URL can end up in logs. The official SDKs pick up `GEMINI_API_KEY` and also `GOOGLE_API_KEY`; with both set, the latter wins. See [authentication](../authentication/README.md).

The body carries `contents` (the conversation), `systemInstruction`, `tools`, `toolConfig`, `generationConfig` and `safetySettings`. The response can carry `candidates`, `promptFeedback`, `usageMetadata`, `modelVersion` and `responseId`. A candidate has `content` (role `model`, plus parts), a `finishReason` and `safetyRatings`. One candidate is the default.

REST uses camelCase and places `systemInstruction` and `safetySettings` beside `generationConfig`, not inside it. The Python SDK gathers most of these into one `config` object with snake_case names such as `max_output_tokens`.

The example code builds its request body like this:

```python
def build_request(contents):
    return {
        "systemInstruction": {"parts": [{"text": "Book repairs for a bicycle shop."}]},
        "contents": contents,
        "tools": [{"functionDeclarations": [{"name": "check_slot", "parameters": {
            "type": "object", "properties": {"day": {"type": "string"}}}}]}],
        "generationConfig": {"maxOutputTokens": 800,
                             "thinkingConfig": {"thinkingLevel": "low"}},
    }
```

A reply to it, with invented values, has this shape:

```json
{
  "candidates": [{
    "content": {"role": "model", "parts": [{"text": "Yes, brakes are serviced."}]},
    "finishReason": "STOP"
  }],
  "usageMetadata": {"promptTokenCount": 31, "thoughtsTokenCount": 40,
                    "candidatesTokenCount": 7, "totalTokenCount": 78}
}
```

### System instruction

`systemInstruction` is a top-level field holding standing rules as text parts. There is no system turn inside `contents`. Send it with every call that should obey it; it counts as input.

### Contents and parts

Each entry in `contents` is one turn with a `role`, `user` or `model`, and a list of `parts`. A single first question can omit the role. A part carries one kind of data: text, inline bytes with a MIME type, a reference to an uploaded file, a function call or a function response. So one turn can hold a photo and a question. Parts can also carry markers: `thought` flags a thought summary, and `thoughtSignature` holds opaque state. Code that reads only `parts[0].text` breaks when a thought, a call or a second text part appears.

**Statelessness.** A follow-up works only because you send the earlier user and model turns again, then the new one. Input size, cost and delay grow with the conversation, and you decide what to drop or summarise. Repeated opening text may be discounted automatically; see [prompt caching](../prompt-caching/README.md). Append each model `content` object as it arrived. Rebuilding it from its text loses signatures and call ids.

**Function calls.** The round trip is the one in [tool calling](../tool-calling/README.md), with these shapes:

1. Send function declarations with the user turn.
2. The reply may contain `functionCall` parts, each with `name`, `args` and `id`. Nothing has run yet.
3. Check the name, validate the arguments and run your function.
4. Append the model's `content` unchanged, then a `user` turn holding `functionResponse` parts with matching `name` and `id` and a `response` object.
5. Send again with the declarations still attached.

No finish reason means "run a function"; you detect a call by its `functionCall` part. Results are matched by `id`, not by finishing order. Keep all calls together, followed by all results; alternating them is rejected. A mode in `toolConfig` lets the model choose whether to call (`AUTO`), forces a call (`ANY`), forbids calls (`NONE`), or lets it choose while holding any call to your schema (`VALIDATED`). None of these runs your function; that stays with your code, or with the SDK if you use its automatic function calling.

**Thought signatures.** A signature is an encrypted string on a part. Since the server keeps nothing, it is how the model's reasoning state travels through your code to the next request. Return it inside the exact part it arrived in, without moving, editing, merging or splitting. With several parallel calls in one reply, only the first carries one. In a chain of calls, where each step waits for the previous result, every step brings its own, and all of them go back. On newer models, omitting a required signature from the current turn causes HTTP 400. The current turn begins at the latest user message that is something other than a function result. `MISSING_THOUGHT_SIGNATURE` is also listed as a finish reason, so handle both forms. On replies without a call, returning it is recommended, not enforced, and older models are looser. Official SDKs handle this when you append the whole content object; with raw REST or rebuilt history it is your job. Returned signatures count as input.

### Generation settings

- `maxOutputTokens`: the ceiling on generated tokens, counted across all hops if a reply is continued.
- `stopSequences`: strings that end generation and are not returned.
- `thinkingConfig`: how much the model reasons, and whether to include thought summaries.
- Schema and MIME type settings for JSON output; see [structured outputs](../structured-outputs/README.md).

Newer models take `thinkingLevel`, a named step; older ones take `thinkingBudget`, a token count. Levels, defaults and whether thinking can be switched off depend on the model, so check its documentation page. Send only one. With `includeThoughts`, summaries arrive as parts flagged `thought`; keep them out of the answer. Billing follows the full reasoning, not the summary. See [reasoning models](../reasoning-models/README.md).

**The output budget is shared.** `maxOutputTokens` covers thinking and the visible answer together. If thinking uses it up, the HTTP call succeeds, `finishReason` is `MAX_TOKENS`, and the text is empty or stops mid-sentence. The thinking is still billed. A half sentence is the more dangerous case, because an "is there any text" check accepts it. For short answers, ask for brevity instead of setting a tiny limit, and size the limit from your own measurements.

**Sampling settings.** Do not rely on `temperature`, `topP` or `topK`. Newer models ignore in-range values without a warning and reject out-of-range ones, and Interactions rejects `top_k`. The model's migration notes say whether this applies to it. Steer with instructions and a schema.

Some models can produce replies longer than one request is able to return. This happens when `maxOutputTokens` is set above that per-request cap: a hop stops with `CONTINUATION` and a `continuation_token`. Resend the request plus that token, leaving the limit unchanged and the partial text out of `contents`, and repeat while the reason stays `CONTINUATION`. Join the parts from every hop, for both the answer and the history. Recent SDKs do this and report summed usage.

### Finish reasons, blocked prompts and HTTP errors

Failure has three separate layers.

| Layer | What happened | Where to look | What to do |
|---|---|---|---|
| HTTP error | The request was not served | status code and `error` object | fix it, or wait and retry |
| Blocked prompt | The input was refused | `promptFeedback.blockReason`, no candidates | change the input |
| Finish reason | A candidate was produced and stopped | `candidates[0].finishReason` | branch on the value |

**HTTP errors.** The body holds `error.code`, `error.message`, `error.status` and sometimes `details`. Do not resend unchanged on 400 (bad request, or an unmet region or billing condition), 402 (prepaid credit gone), 403 (key or project permission) or 404 (missing model or resource). A 429 is a rate or spend limit, applied per project, so extra keys add no capacity; see [rate limiting](../rate-limiting/README.md). Retry 500, 503 and 504 with backoff; a 504 can mean the input is too large for your timeout. The Python SDK raises `APIError`, split into `ClientError` and `ServerError`. Check what your client retries before adding a loop.

**Blocked prompts.** The call raises no HTTP error, but no candidates come back. Indexing `candidates[0]` fails, and the SDK's `.text` is `None`. Reasons include `SAFETY`, `BLOCKLIST`, `PROHIBITED_CONTENT`, `IMAGE_SAFETY` and `OTHER`.

**Finish reasons.** The list is long and grows, so act by group:

- `STOP`: a natural end or a stop sequence.
- `MAX_TOKENS`: cut off, so treat the text as incomplete.
- `CONTINUATION`: not finished yet.
- `SAFETY`, `RECITATION` (output resembles existing text), `BLOCKLIST`, `PROHIBITED_CONTENT`, `SPII` (sensitive personal data) and image variants: withheld or stopped by a filter. Do not use partial text.
- `MALFORMED_FUNCTION_CALL`, `MALFORMED_RESPONSE`, `UNEXPECTED_TOOL_CALL`, `TOO_MANY_TOOL_CALLS`, `MISSING_THOUGHT_SIGNATURE`: broken tool use or output. Fix the request, or retry a limited number of times.
- Anything else, including a value your SDK does not know: log it and treat it as a failure.

**Usage.** `usageMetadata` reports `promptTokenCount` (cached share included; `cachedContentTokenCount` reports that share on its own), `candidatesTokenCount`, `thoughtsTokenCount`, `toolUsePromptTokenCount` and `totalTokenCount`. Billed output is thoughts plus candidates. A missing field counts as zero. To measure input before sending, there is a `countTokens` method.

Streaming uses `:streamGenerateContent`, where each event is a response-shaped object with new parts. Read until `finishReason` appears, and keep signatures that arrive on empty text parts. See [streaming](../streaming/README.md).

### Safety settings

Harassment, hate speech, sexually explicit and dangerous content can each be given a threshold per request: off, block none, or block from high, medium or low probability upward. It judges how likely content is to be unsafe, not how serious the harm would be. The default on current models is off, but some protections cannot be switched off. A block appears as a blocked prompt or a `SAFETY` finish with `safetyRatings`, not as an exception. Looser settings can bring review under the terms of service and do not replace your own checks.

### Choosing a tier by role

Tiers differ in speed, price and depth of reasoning. The models page and the model listing method show what is current. Sort your calls by job (quick bulk labelling, everyday traffic, long multi-step work), run your own cases for each across tiers and thinking levels with a generous output limit, and keep the cheapest that passes. Free access differs by model. On unpaid use your content may be used to improve Google's products, with regional exceptions, so read the terms. Keep the model name in configuration and log `modelVersion`.

### What is particular to this family

Two request APIs with different names and error behaviour, signatures that must travel back inside their original parts, one output limit shared by thinking and answer, and familiar sampling controls that newer models ignore.

## A small version in code

[gemini_sim.py](./code/gemini_sim.py) **simulates** the generateContent service. It does not call Google, needs no network or key, and all its replies are invented. It needs only Python itself and has not been checked against the live service. The model name in it is a placeholder.

The centre is one function:

```python
def read_reply(body):
    """Return (outcome, detail). Decide what happened before using any text."""
    block = body.get("promptFeedback", {}).get("blockReason")
    if block or not body.get("candidates"):
        return "prompt_refused", block
    reason = body["candidates"][0].get("finishReason")
    if reason == "MAX_TOKENS":
        return "cut_off", reason
    if reason in WITHHELD:
        return "withheld", reason
    if reason != "STOP":
        return "unknown", reason  # fail closed: new values can appear
    # A candidate may have no content or no parts, so never index blindly.
    parts = body["candidates"][0].get("content", {}).get("parts", [])
    calls = [p["functionCall"] for p in parts if "functionCall" in p]
    if calls:
        return "run_tool", calls
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return ("answer", text) if text else ("unknown", "STOP with no text")
```

The order matters: a refused prompt has no candidate, and a cut or withheld reply is rejected before its text is read. Other values fall to `unknown`. Here that includes `CONTINUATION` and the broken-tool reasons, which a real client would branch on separately.

Billed output adds two counts:

```python
def billed_output(body):
    """Thinking is billed as output too. Missing counts mean zero."""
    usage = body.get("usageMetadata", {})
    return usage.get("thoughtsTokenCount", 0) + usage.get("candidatesTokenCount", 0)
```

The tool step checks the call first, then returns the model's turn untouched, so its signature goes back with it:

```python
def run_tool(call):
    """Check the name and arguments before running anything."""
    day = call.get("args", {}).get("day")
    if call["name"] != "check_slot" or not isinstance(day, str):
        return {"error": "expected check_slot with a string 'day'"}
    return {"day": day, "free": "10:00"}  # stands in for the real function


def add_tool_results(contents, body, calls):
    """Echo the model turn untouched (thoughtSignature included), then answer."""
    results = [{"functionResponse": {"id": c["id"], "name": c["name"],
                                     "response": run_tool(c)}}
               for c in calls]
    return contents + [body["candidates"][0]["content"], {"role": "user", "parts": results}]
```

The program feeds scripted cases for a bicycle repair shop through this code, allowing one round of tool calls. The token counts and finish reasons are typed into the script to exercise each branch, and `retry_later` is only a label: nothing here retries. From inside the `code` folder, run `python3 gemini_sim.py`. It prints:

```text
SIMULATED service, invented data
plain answer: answer | 'Yes, brakes are serviced.' | billed output tokens: 47
thinking used the budget: cut_off | 'MAX_TOKENS' | billed output tokens: 800
cut sentence: cut_off | 'MAX_TOKENS' | billed output tokens: 794
safety stop: withheld | 'SAFETY' | billed output tokens: 30
unfamiliar reason: unknown | 'SOMETHING_NEW' | billed output tokens: 12
prompt blocked: prompt_refused | 'SAFETY' | billed output tokens: 0
rate limited: retry_later | '429 RESOURCE_EXHAUSTED: slow down' | billed output tokens: 0
tool call: answer | 'Tuesday 10:00 is free.' | billed output tokens: 101
```

The second and third lines are scripted so that thinking accounts for all, or almost all, of the billed output. The last line adds the usage of both requests in the tool round.

## Where it goes wrong

- **Treating HTTP 200 as an answer.** Blocked, filtered and empty replies arrive that way.
- **Reading `candidates[0].content.parts[0].text` directly.** Any level can be missing.
- **Setting a small output limit for short replies.** Thinking can consume it.
- **Assuming the server remembers** earlier turns.
- **Rebuilding model turns from text**, which drops calls and signatures.
- **Retrying a refused prompt or a bad request unchanged.**

## Check yourself

1. What has to be in a follow-up request for the model to understand it?
2. A call returns HTTP 200, no visible text and `MAX_TOKENS`. What happened, and what would you change?
3. How does a refused prompt look different from a filtered reply?
4. How does your code learn that the model wants a function run?
5. What do you append to `contents` after running that function?
6. Two function calls arrive and only the first has a signature. What should you do?
7. Which token counts make up billed output?
8. You switch to Interactions and pass `previous_interaction_id`. What still has to be sent?
