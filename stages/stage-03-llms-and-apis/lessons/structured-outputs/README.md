# Structured outputs in model APIs

## The idea in a paragraph

Many model services let you send a schema along with your request, as a setting of its own, apart from the messages. A schema is a description of the data you want back: which keys, which types, which values. The service first decides whether it can accept that schema. Then, in a mode that uses the schema, it limits what the model can write. Finally it tells you why the reply ended. The promise has conditions: it covers only supported parts of the schema, in a reply that finished normally. You check the rest.

## How it works

For how constrained generation and retry loops work, see the [structured output lesson](../../../stage-01-programming-and-prompting/lessons/structured-output/README.md). This lesson is about the API feature around them: what you send, what comes back, and what you still check.

### In the request versus in the prompt

You can ask for a shape in the prompt. The model reads that text and may or may not follow it. You can also put the schema in a request setting. In a schema-bound mode, the service then enforces the parts of the schema it supports, in a finished reply.

The two work together. Field names and descriptions still guide what the model writes into each field. Providers differ on whether the model is even shown the schema. So it is a safe habit to say what each field means, either in the prompt or in the field descriptions.

A request usually carries the model, the messages, an output format and a length limit. The output format names a type of output and holds the schema when there is one. It may also hold a strict flag, which is a true or false switch asking the service to apply the supported parts of the schema strictly. Here is the request that the simulated service in this lesson takes. A real service takes a list of messages and uses its own field names:

```json
{
  "prompt": "Hold two copies of Tide Tables at north.",
  "format": {
    "type": "json_schema",
    "strict": true,
    "schema": {
      "type": "object",
      "properties": {"copies": {"type": "integer"}},
      "required": ["copies"],
      "additionalProperties": false
    }
  },
  "max_chars": 200
}
```

The simulation answers it with this response:

```json
{"stop": "end_turn", "text": "{\"copies\": 2}", "refusal": null, "cache": "miss"}
```

The reply in `text` is a string that you still have to parse. The `cache` entry is covered under delay and caching. Field names differ between providers, so read the reference for the one you call.

### Three modes that look alike

**Schema-bound strict mode** enforces the supported parts of your schema on a reply that finishes normally.

**JSON mode** asks for any valid JSON. A finished reply should parse, but nothing promises your keys or your types. Some providers also want the prompt to ask for JSON.

**Non-strict tool calling** is best effort. A tool is a function you describe to the model, with a schema for its arguments. A tool call is a reply in which the model asks your program to run that function and supplies the arguments. Without strictness, the arguments may not match the schema.

Strictness for tool arguments and the output format of a normal reply are separate settings. Turning on one does not turn on the other. The default for tool strictness differs between providers and even between endpoints. Set it on purpose, and check what the response reports, where it reports it.

### Only part of the schema language is supported

Schemas here are written in JSON Schema, a standard format for describing JSON data. Providers accept only a subset of it. An unsupported keyword can meet one of two fates:

- The request is rejected with an error.
- The request goes through, but the rule is not applied. Some providers say so in their documentation. Others drop the keyword with no notice at all.

The second is the risky one. A request that succeeds does not prove that every rule in your schema is being applied. Limits on numbers, string length and list size are common places where providers differ. So are schemas that refer to themselves and ways of combining several schemas. Some helper code also removes unsupported rules before sending, so the schema you wrote may not be the one enforced.

Object rules need care. In plain JSON Schema, a key is optional unless it appears in `required`, and extra keys are allowed by default. Strict modes often change this. They may demand `additionalProperties: false`, which means no keys beyond the listed ones. Some also demand that every property be listed as required. Whether extra keys are blocked therefore depends on the mode and on the schema settings. JSON mode allows them.

One pattern that usually works across strict modes has three steps: require every key, forbid extra keys, and let an optional value also be null. A null value is not the same as a missing key. The key is still there, and its value says there is nothing to report. For a fixed list of allowed values, providers differ on how to add null, so check that case. It also helps avoid made-up values when the input has nothing for a field.

Providers also limit how large or deeply nested a schema can be. Keep schemas small and flat where you can. Read values by key name, because the order of keys in the reply can differ from your request.

### Schema versions

Your schema is an agreement between the service and your code. When you add, rename or remove a field, change both sides together. Generate one from the other if you can, and store a version number with each saved record. Records saved under an older schema may lack new fields, so the code that reads them must handle that.

### Why the reply ended

A response carries a signal that says why generation stopped. It may be called a stop reason, a finish reason or a status, and some providers add a separate refusal field. Read it before you parse anything.

| Outcome | What it means | What to do |
|---|---|---|
| Finished normally | The model completed its reply | Parse, then check |
| Length limit | The reply was cut off | Do not parse; raise the limit |
| Context window full | The conversation left no room | Treat as cut off; shorten the input |
| Refusal | The model declined | Do not parse or blindly retry; show it or pass it to a person |
| Content filter | The service stopped or removed content | Do not parse |

A request can also fail before any reply exists, for example because the schema was rejected or the service was busy. Fix the schema in the first case, and wait and retry in the second.

A refusal can arrive as a successful HTTP response, and its text need not match the schema. A cut reply can be short or even empty, especially where hidden reasoning counts against the output limit. A cut reply can occasionally still parse, so parsing does not prove the reply is complete. Treat only the one good outcome as finished, so that new reasons are handled safely.

### Delay and caching

Before it can use your schema, the service has to turn it into a set of rules that limit what can be written. The first request with a new schema can therefore be slower. Later requests often reuse the prepared rules from a cache for a while. What counts as the same schema, and how long it is kept, differ by provider. A schema built freshly for each request may pay the cost every time, so keep schemas fixed. The cache can have its own data retention terms, so keep personal or secret data out of property names and allowed values. With some providers, changing the output format can reset other caching, such as reuse of the prompt.

### Streaming

With streaming, the text arrives in pieces. Until the last piece, you usually hold only part of a JSON document. The reason the reply ended arrives at the end too. So partial data is not final yet. You may show it to a person, but do not act on it, because the reply can still be cut off, filtered or refused.

Other features interact with this one. If tools are enabled, the response may be a tool call instead of your JSON, so check which kind you received. Reasoning modes, citations and other extras may not combine cleanly. Check the provider's compatibility list.

## A small version in code

The code in [code/](code/) simulates a model service. It uses only what ships with Python and needs no network and no API key. Characters stand in for tokens, so the length limit counts characters. The task is a book desk that turns a message into a hold request.

`service.py` is the pretend service, `client.py` is the caller, and `demo.py` runs the examples. `test_code.py` and `test_examples.py` hold the tests. The two `.json` files are the request and response shown above. From inside `code/`, run:

- `python3 demo.py`
- `python3 -m unittest`

In `client.py`, the full schema says that `copies` must be at least 1, that the branch is one of two names, and that `needed_by` may be null. `DROPPED` lists limits the client removes before sending, and `PYTHON_TYPES` maps schema types to Python types:

```python
HOLD_SCHEMA = {
    "type": "object",
    "properties": {
        "book_title": {"type": "string"},
        "copies": {"type": "integer", "minimum": 1},
        "pickup_branch": {"type": "string", "enum": ["north", "central"]},
        "needed_by": {"type": ["string", "null"]},
    },
    "required": ["book_title", "copies", "pickup_branch", "needed_by"],
    "additionalProperties": False,
}
DROPPED = {"minimum", "maximum", "minLength", "maxLength"}
PYTHON_TYPES = {"object": dict, "array": list, "string": str,
                "integer": int, "boolean": bool, "null": type(None)}
```

In `service.py`, the service checks a schema before using it. The excerpt below is the first part of that check. `SchemaError` is the rejection error, `ALLOWED` and `TYPES` are the accepted keywords and types, `MAX_DEPTH` is a made-up nesting limit, and `types_of` returns a schema's types as a list. A `$` in a message means the top of the JSON.

```python
def check_schema(schema, strict, path="$", depth=1):
    if depth > MAX_DEPTH:
        raise SchemaError(f"{path}: nested too deeply")
    for key in schema:
        if key not in ALLOWED:
            raise SchemaError(f"{path}: unsupported keyword '{key}'")
    kinds = types_of(schema)
    for kind in kinds:
        if kind not in TYPES:
            raise SchemaError(f"{path}: unsupported type '{kind}'")
    props = schema.get("properties", {})
    if strict and "object" in kinds:
        if schema.get("additionalProperties") is not False:
            raise SchemaError(f"{path}: additionalProperties must be false")
        if set(schema.get("required", [])) != set(props):
            raise SchemaError(f"{path}: every property must be required")
```

It rejects `minimum`. So `to_wire_schema` in `client.py` makes a copy with such limits removed and leaves the original unchanged:

```python
def to_wire_schema(schema):
    """Copy the schema without the limits the service rejects."""
    wire = {k: v for k, v in schema.items() if k not in DROPPED}
    if "properties" in wire:
        wire["properties"] = {k: to_wire_schema(v) for k, v in wire["properties"].items()}
    if "items" in wire:
        wire["items"] = to_wire_schema(wire["items"])
    if "anyOf" in wire:
        wire["anyOf"] = [to_wire_schema(v) for v in wire["anyOf"]]
    return wire
```

The client then checks the reply against the original. `validate` handles the keywords this example knows about and returns a list of problems, empty when there are none:

```python
def validate(value, schema, path="$"):
    """Check a value against the original schema, dropped limits included."""
    errors = []
    if "anyOf" in schema and all(validate(value, s, path) for s in schema["anyOf"]):
        errors.append(f"{path}: matches no option")
    kinds = schema.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    # type() rather than isinstance(), so True does not count as an integer
    if kinds and type(value) not in [PYTHON_TYPES[k] for k in kinds]:
        return errors + [f"{path}: wrong type"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: not an allowed value")
    size = len(value) if type(value) is str else None
    number = value if type(value) is int else None
    for key, actual, sign in (("minimum", number, 1), ("maximum", number, -1),
                              ("minLength", size, 1), ("maxLength", size, -1)):
        if key in schema and actual is not None and (actual - schema[key]) * sign < 0:
            errors.append(f"{path}: breaks {key} {schema[key]}")
    if type(value) is list and "items" in schema:
        for i, item in enumerate(value):
            errors += validate(item, schema["items"], f"{path}[{i}]")
    if type(value) is dict:
        props = schema.get("properties", {})
        errors += [f"{path}.{k}: missing" for k in schema.get("required", []) if k not in value]
        if schema.get("additionalProperties") is False:
            errors += [f"{path}.{k}: unexpected" for k in value if k not in props]
        for k in [k for k in props if k in value]:
            errors += validate(value[k], props[k], f"{path}.{k}")
    return errors
```

`handle` reads the outcome first, parses second and checks third:

```python
def handle(response, schema):
    """Read the outcome first, parse second, check third."""
    if response["refusal"]:
        return "refused", response["refusal"]
    if response["stop"] == "max_tokens":
        return "truncated", response["text"]
    if response["stop"] != "end_turn":
        return "stopped", response["stop"]
    try:
        data = json.loads(response["text"])
    except json.JSONDecodeError as error:
        return "invalid", [str(error)]
    errors = validate(data, schema)
    return ("invalid", errors) if errors else ("ok", data)
```

`request_hold` takes the service object and the user's message. A cut reply gets one more try with a larger limit. A refusal gets none. The `log` argument lets the demo print each attempt:

```python
def request_hold(service, prompt, max_chars=200, log=lambda *attempt: None):
    """One retry with a larger limit after truncation; none after a refusal."""
    fmt = {"type": "json_schema", "strict": True, "schema": to_wire_schema(HOLD_SCHEMA)}
    for limit in (max_chars, max_chars * 4):
        result = handle(service.create(prompt, fmt, limit), HOLD_SCHEMA)
        log(limit, *result)
        if result[0] != "truncated":
            break
    return result
```

Running the demo prints:

```text
1. Full schema, strict mode
   rejected: $.copies: unsupported keyword 'minimum'
2. Wire schema for copies: {'type': 'integer'}
3. Normal reply: end_turn {"book_title": "Tide Tables", "copies": 2, "pickup_branch": "north", "needed_by": null}
4. Cache: first miss, second hit
5. Refusal: refusal -> ('refused', "asks for a borrower's address")
6. Truncation, then retry
   limit 40: truncated {"book_title": "Tide Tables", "copies": 
   limit 160: ok 
7. JSON mode: ('invalid', ['$.copies: missing', '$.quantity: unexpected'])
8. Valid shape: end_turn -> ('invalid', ['$.copies: breaks minimum 1'])
9. First streamed piece: {"book_title": "Tide Tab
   does not parse yet
```

Output 7 shows JSON mode using the wrong key. Output 8 matters most. The reply finished normally and matched the schema that was sent, yet it asked for zero copies. Only the client's check against the original schema caught it. The simulation measures no time.

## Where it goes wrong

- **Parsing before reading the stop signal.** A cut or filtered reply then looks like a bad JSON bug, or worse, passes as complete.
- **Assuming an accepted keyword is enforced.** Keep the original schema and validate against it.
- **Confusing JSON mode with a schema-bound mode.** One aims at valid syntax; the other also enforces the supported parts of a shape.
- **Acting on partial streamed data.** An early field can belong to a reply that never finishes.
- **Assuming one schema behaves the same everywhere.** Keep to the common core, put the request format and outcome names behind a small adapter for each provider, and test each provider and model.
- **Treating a valid shape as a true answer.** A well-formed hold can still name the wrong book. Check values against the input and your own rules.

## Check yourself

1. What does putting a schema in the request add over describing it in the prompt?
2. What does JSON mode promise, and what does it not?
3. Your request with a length rule on a string was accepted. What can you conclude about that rule?
4. How can you express an optional value in a way that usually works across strict modes?
5. What should your code read before it parses a reply, and why is parsing alone not enough?
6. Why can the first request with a schema be slower than later ones?
7. A streamed reply already shows the `copies` field. Why not place the hold yet?
8. In the demo, the reply for zero copies matched the sent schema. What caught the problem?

<details>
<summary>Answers</summary>

1. In a schema-bound mode, the service enforces the parts of the schema it supports, in a finished reply. A prompt is only text the model may or may not follow.
2. It promises JSON that parses, for a finished reply. It does not promise your keys or types.
3. Very little. The rule may be enforced, or let through and never applied. Check the provider's rules and validate the reply yourself.
4. Keep the key required and let its value also be null. This usually travels well, but providers differ on how to add null to a fixed list of values.
5. Read the stop or finish signal and any refusal. A reply that was cut, refused or filtered is outside the guarantee, and a cut reply can sometimes still parse.
6. The service has to prepare rules from the schema first. It often caches that work for later.
7. The reply has not ended. It can still be cut off, filtered or refused.
8. The client's validation against the original schema, which still held the minimum that was removed before sending.

</details>
