# Structured output

## The idea in a paragraph

A language model, left on its own, writes free-running text. Nothing stops it from adding a sentence before the answer, changing how it spells a field name, dropping a value it was asked for, or wrapping a correct answer in a paragraph of explanation. None of that bothers a person reading the reply, but it breaks the moment a program tries to put that text into a database column, pass it as an argument to a function, or match it against a fixed set of allowed values. Structured output names the techniques that narrow what a model is allowed to produce, so a program can use the result directly, without a person checking each reply first. There are three broad ways to get there: limit what the model can even generate while generating, ask it to call a declared function instead of writing a free answer, and check whatever comes back and ask again when the check fails. A real system usually leans on more than one, since each closes a gap the others leave open.

## How it works

### Why plain text is not enough

Picture a program that expects a small record back: a name, a count, a status. It reads a fixed key, expects a fixed type, and acts on what it finds. A person skimming the same reply would not notice most of the ways it can go wrong for that program: a sentence like "Sure, here is the record:" tacked on before the data, a number spelled out as a word instead of digits, a status capitalized when the program only recognizes the lowercase form. Telling the model to reply with nothing but the data helps, but an instruction is just more text competing with everything else the model has learned to produce, so it lowers how often these problems happen without removing them. That gap is why systems serving language models built dedicated machinery for shaping output, instead of relying on asking nicely.

### Two different strengths of guarantee

"Making the model output structured data" sounds like one thing, but it hides two different guarantees. The weaker one only promises what comes back is syntactically well formed: matched braces, properly quoted and escaped strings. It says nothing about which keys show up, what type each value has, or whether a field the program needs is present at all. A reply can satisfy this completely and still be useless, for example by leaving out a field the calling code requires.

The stronger guarantee goes further. The caller hands over a description of the exact shape it wants: which keys must appear, what type each holds, which values are allowed where there is a fixed set, how pieces nest. The system serving the model then restricts, at every step of writing the reply, which pieces of text it is even allowed to pick from, so the finished reply cannot help but match that shape. A required key ends up present because nothing else was ever a legal choice there; a type matches because a wrong-type value was never offered as an option. That guarantee is about which choices are offered, though, not about whether the reply ever finishes: cut off by a length limit, what comes back is still incomplete even though every choice made along the way was legal, so a shape guarantee and a complete reply are two different things that usually, but not always, arrive together.

The mechanism can be described without naming any one product. A shape description, whether a schema or a grammar, describes a set of acceptable strings, representable as a state machine: states capture what has already been written, transitions capture what is legal to write next. Before generation starts, the shape is compiled into this machine, and for every state the system works out in advance which text keeps the output on a legal path. While the model writes, at each step only the legal pieces are offered at all; everything else is removed before anything is chosen, not merely discouraged afterward. That question is answered once, while the machine is built, so the extra cost stays small and steady rather than growing with the reply's length. The build itself has its own cost, easy to miss: many optional parts or branches produce a larger machine, and a large enough one can make the system refuse the request outright rather than hand back a slower but still correct reply. A cost limit is not the only way a shape can be turned away, either: some branching or self-reference a declaration format simply cannot express, however small the shape looks, so a request can be rejected because the shape cannot be written down in that format at all, not only because writing it down would be slow.

### Asking for a function call instead of an answer

A second route to output a program can act on directly is to give the model a set of declared actions, each with declared arguments, and have it pick one and fill in the arguments instead of writing a final answer, usually called function calling or tool calling. The chosen action is already something a program can run without parsing a sentence. Its arguments face the same shape question as a final answer: left unconstrained, or constrained with the same mechanism, turning "usually matches" into "cannot help but match." A shape on a final answer controls what the program stores at the end of a turn; a shape on an action's arguments controls an instruction the program is about to run, often inside a longer exchange where the result is fed back to the model first.

### What a shape guarantee cannot do

Even the strongest shape guarantee only promises the reply is structurally sound: the right keys, the right types, values drawn from an allowed set. It promises nothing about whether a value is correct or sensible. A date can be validly formed and still already have passed when a future date was needed. Catching that is a separate step, usually called validation, sitting on top of whichever shaping mechanism produced the reply.

Extra keys depend on the settings. By default, a JSON Schema allows keys it does not name, so a schema listing name, count and status still accepts a reply that includes those three correctly and tacks on a fourth, such as a debug field the model volunteered on its own. Setting `additionalProperties` to false forbids that, and some strict modes require it. Where no such rule is enforced, catching the extra key is a separate check to add.

The common pattern is: produce a candidate reply, check it against whatever rule actually matters, and on failure do not discard the reply silently. Go back to the model with the original request plus a plain description of what failed, and ask again. That description is information the model lacked on its first attempt, and a retry that includes it tends to behave differently from a bare repeat.

A few things matter here. There has to be a hard limit on attempts, since retrying forever on a request that will never pass wastes effort for nothing. Not every failure deserves the same treatment: a brief network failure and a structural validation failure are different problems, and feeding back what was wrong helps more on the second than an identical retry helps on the first.

The validate-then-retry pattern above is all-or-nothing: the full reply arrives, and only then does a check run over it. A related idea checks a reply field by field as it arrives, rather than waiting for the last character, so a problem with an early field can be noticed while the rest is still being written. This does not replace a shape guarantee or a full check at the end, since a field that looks fine alone can still turn out wrong once a later field arrives, but it can shorten how long a caller waits before learning something is off, which matters more as replies get longer.

### The recurring ways it goes wrong

A handful of failure patterns recur, regardless of which shaping mechanism was in use: a reply wrapped in extra text a parser does not expect, such as a code fence; a reply cut off partway through, leaving a string with no closing quote, a different signature from one that is complete but wrong; a shape so elaborate it is rejected before any reply is produced; a value from a fixed set differing from every allowed option only in letter case; a reply padded with a key nobody asked for, every required key still present, which a check that only looks for required keys never notices; and a reply that is entirely well formed and still wrong, since a shape check constrains form, never meaning. Treating "the reply parsed" as the same thing as "the reply is correct" is its own mistake worth naming.

## A small version in code

The code below needs nothing beyond what ships with Python, no network call and no key for any service. It stands in for an unreliable model with a function that returns one of seven broken or clean reply styles, chosen by a counter rather than left to chance, so the same input always reproduces the same output:

```python
STYLES = [
    "valid",
    "fenced",
    "truncated",
    "wrong_type",
    "enum_drift",
    "negative_count",
    "extra_keys",
]


def fake_model(prompt, attempt_index):
    """Stand-in for a real model call. The style returned is a deterministic
    function of attempt_index, so the same index always reproduces the same
    broken (or clean) output. prompt is accepted but not inspected, the same
    way a real model would receive the retry feedback without that
    guaranteeing it acts on it."""
    style = STYLES[attempt_index % len(STYLES)]
    payload = {"name": "batch-7", "count": 3, "status": "done", "tags": ["batch", "demo"]}

    if style == "valid":
        return json.dumps(payload)
    if style == "fenced":
        return "```json\n" + json.dumps(payload) + "\n```"
    if style == "truncated":
        full = json.dumps(payload)
        return full[: len(full) // 2]
    if style == "wrong_type":
        broken = dict(payload)
        broken["count"] = "three"
        return json.dumps(broken)
    if style == "enum_drift":
        broken = dict(payload)
        broken["status"] = "Done"
        return json.dumps(broken)
    if style == "negative_count":
        # well-typed (count is still an int) but fails the business rule
        # that validate_semantics() checks after validate() passes
        broken = dict(payload)
        broken["count"] = -1
        return json.dumps(broken)
    if style == "extra_keys":
        # otherwise a perfectly valid object, but padded with a key nobody
        # asked for; the kind of thing a model does unprompted (adding a
        # "debug" or "confidence" field), which the required-keys-present
        # check alone never catches since every required key is still there
        broken = dict(payload)
        broken["debug"] = True
        return json.dumps(broken)
    raise ValueError("unknown style: " + style)
```

The expected shape is a plain mapping from key to type, with a separate list of values allowed at the status key. A fourth key, tags, holds a list of strings, which needs its own check below since "this key holds a list" says nothing about what the list may hold:

```python
SCHEMA = {
    "name": str,
    "count": int,
    "status": str,
    "tags": list,
}
ALLOWED_STATUS = ["pending", "done", "failed"]
```

A check function strips a code fence if one wraps the reply, parses what is left, and checks every key, type, and allowed value in turn, returning a specific note either way. The tags key gets two checks of its own: that the value is a list, and that every item inside it is a string. Right after the required-keys check, a second pass over the object catches the opposite problem, a key that should not be there:

```python
def validate(raw):
    """Check raw model output against SCHEMA.

    Returns (ok, obj_or_none, note). On success, note describes the pass
    (including a normalization note for case-drifted enums). On failure,
    note is a specific, actionable description of what went wrong.
    """
    text = strip_fence(raw)
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        return False, None, f"parse_error: could not parse JSON ({exc})"

    if not isinstance(obj, dict):
        return False, None, "parse_error: top-level value is not a JSON object"

    for key in SCHEMA:
        if key not in obj:
            return False, None, f"missing_key: '{key}' is required"

    unexpected = [key for key in obj if key not in SCHEMA]
    if unexpected:
        return False, None, f"unexpected_keys: {sorted(unexpected)}"

    name = obj["name"]
    if not isinstance(name, str):
        return False, None, f"wrong_type: 'name' expected str, got {type(name).__name__}"

    count = obj["count"]
    if not isinstance(count, int) or isinstance(count, bool):
        return False, None, f"wrong_type: 'count' expected int, got {type(count).__name__}"

    tags = obj["tags"]
    if not isinstance(tags, list):
        return False, None, f"wrong_type: 'tags' expected list, got {type(tags).__name__}"
    if not all(isinstance(tag, str) for tag in tags):
        return False, None, "wrong_type: 'tags' must be a list of strings"

    status = obj["status"]
    if not isinstance(status, str):
        return False, None, f"wrong_type: 'status' expected str, got {type(status).__name__}"

    if status in ALLOWED_STATUS:
        return True, obj, "ok"

    lowered = status.lower()
    match = next((s for s in ALLOWED_STATUS if s.lower() == lowered), None)
    if match is None:
        return False, None, (
            f"invalid_enum: 'status' value '{status}' is not one of {ALLOWED_STATUS}"
        )
    obj["status"] = match
    return True, obj, f"ok (normalized enum case: '{status}' -> '{match}')"
```

Notice the enum check: an exact match passes outright, a case-insensitive match passes after being corrected to the allowed spelling, and only a value matching nothing fails. That is the casing failure from above, fixed directly instead of left to a shaping guarantee that does not cover it.

Notice also the unexpected-keys check right after it: a reply can have every key SCHEMA names, each with the right type, and still fail here because it carries a key SCHEMA never mentioned. That is the gap the earlier section named: a schema that does not forbid extra keys lets them through, so an extra field then needs its own check, the same way a positive count needs its own check on top of the shape check.

Passing this check only proves the reply has the shape SCHEMA describes; it says nothing about whether the values inside that shape make sense. A second, independent function checks one business rule on top of the shape check: count has to be positive. It only runs once the shape check has already passed, since checking whether a value makes sense before checking whether it even parsed would be checking meaning on data that might not be there:

```python
def validate_semantics(obj):
    """Business-rule check that only runs once validate() has already
    confirmed obj has the right shape and types. A reply can be perfectly
    well-formed JSON matching SCHEMA and still be wrong in a way shape
    checking can never catch, such as a count that makes no sense.

    Returns (ok, note), with note following the same ok/specific-failure
    shape as validate()'s note.
    """
    count = obj["count"]
    if count <= 0:
        return False, f"semantic_error: 'count' must be positive, got {count}"
    return True, "ok"
```

Checked once on its own, each style gives:

```text
valid          -> OK: ok
fenced         -> OK: ok
truncated      -> FAIL: parse_error: could not parse JSON (Unterminated string starting at: line 1 column 33 (char 32))
wrong_type     -> FAIL: wrong_type: 'count' expected int, got str
enum_drift     -> OK: ok (normalized enum case: 'Done' -> 'done')
negative_count -> FAIL: semantic_error: 'count' must be positive, got -1
extra_keys     -> FAIL: unexpected_keys: ['debug']
```

negative_count passes validate outright, since every key is present with the right type, and only the semantic check catches that -1 is not a usable count. extra_keys fails validate itself, on the unexpected-keys check, even though every required key is present and correct.

A truncated reply fails at the parsing step itself, before any key or type is looked at, the different signature from one that parses but holds a wrong value.

The retry loop ties this together, calling the fake model, checking the result, running the semantic check only once the shape check has passed, and on either kind of failure appending the note to the next prompt before trying again, stopping once the budget runs out:

```python
def run_extraction(start_index=0, budget=4):
    """Drive the retry loop: call fake_model, validate, and on failure feed
    the specific error back into the next attempt's prompt, up to budget
    attempts. Returns (obj_or_none, attempts_used)."""
    feedback = None
    for attempt in range(1, budget + 1):
        prompt = "Return JSON for the batch record."
        if feedback:
            prompt += f" Previous attempt failed: {feedback}"
        raw = fake_model(prompt, start_index + attempt - 1)
        style = STYLES[(start_index + attempt - 1) % len(STYLES)]
        ok, obj, note = validate(raw)
        if ok:
            # shape passed; a second, independent layer now checks whether
            # the values make business sense before accepting the reply
            sem_ok, sem_note = validate_semantics(obj)
            if not sem_ok:
                ok, note = False, sem_note
        print(f"attempt {attempt}: style={style} -> {'OK' if ok else 'FAIL'} ({note})")
        if ok:
            return obj, attempt
        feedback = note
    return None, budget
```

Starting at index 2 with a budget of four, the run hits truncated, then wrong_type, then enum_drift, which passes once its casing is corrected:

```text
attempt 1: style=truncated -> FAIL (parse_error: could not parse JSON (Unterminated string starting at: line 1 column 33 (char 32)))
attempt 2: style=wrong_type -> FAIL (wrong_type: 'count' expected int, got str)
attempt 3: style=enum_drift -> OK (ok (normalized enum case: 'Done' -> 'done'))
final result: {'name': 'batch-7', 'count': 3, 'status': 'done', 'tags': ['batch', 'demo']}
attempts used: 3
```

With a budget of only one, starting at the same index, the single attempt hits the truncated style, fails, and the run gives up:

```text
attempt 1: style=truncated -> FAIL (parse_error: could not parse JSON (Unterminated string starting at: line 1 column 33 (char 32)))
final result: None
attempts used: 1
```

Starting on negative_count with a budget of three, the first attempt passes the shape check completely and fails only the semantic check, the second attempt fails on the unexpected-keys check instead, and the third lands on a clean reply:

```text
attempt 1: style=negative_count -> FAIL (semantic_error: 'count' must be positive, got -1)
attempt 2: style=extra_keys -> FAIL (unexpected_keys: ['debug'])
attempt 3: style=valid -> OK (ok)
final result: {'name': 'batch-7', 'count': 3, 'status': 'done', 'tags': ['batch', 'demo']}
attempts used: 3
```

That run strings together two different kinds of failure in one retry loop: a reply that passes the shape check and fails only the semantic check, then a reply that fails the shape check itself on the unexpected-keys rule. The same retry machinery handles both, because the loop never treats "parsed" as the same thing as "done," and a fix for one kind of problem is not assumed to fix the other.

Starting on extra_keys with a budget of two, the first attempt fails on the unexpected-keys note and the retry lands clean:

```text
attempt 1: style=extra_keys -> FAIL (unexpected_keys: ['debug'])
attempt 2: style=valid -> OK (ok)
final result: {'name': 'batch-7', 'count': 3, 'status': 'done', 'tags': ['batch', 'demo']}
attempts used: 2
```

With a budget of one, attempt 1 is identical, but there is no second attempt:

```text
attempt 1: style=extra_keys -> FAIL (unexpected_keys: ['debug'])
final result: None
attempts used: 1
```

Same note either way; only the budget decides whether the loop tries again, the hard-limit tradeoff from the validation section above.

The pattern in miniature: a reply comes back, two layers of check decide whether it is usable, a failure at either layer produces a note that feeds the next attempt, and a fixed budget stops the loop running forever.

## Where it goes wrong

- A program trusts that a reply parsed cleanly means it is correct. Parsing and correctness are separate properties.
- A wrapper, such as a code fence, is stripped and the reply is assumed fine from there. Removing it can reveal a second, unrelated problem, such as a wrong-type value.
- A retry loop has no hard limit, so a request that will never pass keeps retrying forever.
- A validation failure is retried exactly like a brief network failure, throwing away the benefit of a specific error to work with.
- An allowed-values check uses an exact match only, rejecting a value that differs only by letter case.
- A check only confirms the required keys are present, so a reply padded with an extra, unrequested key passes even though nothing asked for that field.
- A shape keeps growing optional parts and allowed values until it becomes too expensive to build, and the request starts failing outright.
- A single reported pass rate hides that one pipeline cuts off replies early while another drifts on casing, each needing a different fix.

## Check yourself

1. What is the difference between a reply that merely parses and one that matches a declared shape?
2. Why does restricting which text the model can choose at each step give a stronger guarantee than an instruction to follow a shape?
3. Why can a very elaborate shape cause a request to be rejected before any reply is produced?
4. Why is asking the model to call a declared action a structured-output technique in its own right, separate from shaping a final answer?
5. A reply passes every structural check and is still wrong. What kind of wrongness is that, and which layer catches it?
6. In a validate-then-retry loop, why does feeding back the specific failure reason work better than repeating the same request?
7. Give two different reasons a reply can fail a check, and explain why fixing one does nothing for the other.
8. Why can two systems report the same pass rate and still need different fixes?

<details>
<summary>Answers</summary>

1. Parsing means the text is well formed at the format level. Matching a shape also means the right keys are present, each value has the expected type, and any fixed-set value is an allowed choice.
2. An instruction is text the model can follow loosely or ignore. Restricting the choices at each step removes unwanted options before anything is picked, so nothing left to choose could break the shape.
3. Enforcing a shape needs a structure built in advance tracking every legal path through the output. More optional parts or branches make that structure bigger, and a large enough one costs too much time or memory, so the request is refused outright.
4. A chosen action with filled-in arguments is already something a program can run, without parsing a sentence. Its arguments face the same shape question as a final answer, so the same guarantee can target them.
5. It can be factually wrong or otherwise incorrect in a way no shape or type check could notice, since that check constrains form, not meaning. A separate validation step catches it.
6. A bare repeat gives the model no new information, so the same mistake likely recurs. A specific failure description gives it something concrete to correct.
7. A reply can be cut off partway, a completeness problem fixed by allowing more length, or complete but holding a wrong-type value, a correctness problem fixed by changing what is checked. Fixing one does nothing for the other.
8. A single pass rate collapses every failure into one number. One system might mostly cut off replies, another drift on letter case, each needing a fix the rate alone cannot point to.

</details>
