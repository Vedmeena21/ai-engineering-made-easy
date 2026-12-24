# Structured output demo

A small, runnable version of the validate-then-retry idea from the structured
output lesson. No network calls and no API key: `fake_model` stands in for a
real model call and deterministically returns one of seven output styles,
chosen by a call counter -

1. `valid` - a clean JSON object matching the target shape
2. `fenced` - the same object wrapped in a markdown code fence
3. `truncated` - the object cut off partway through, as if a length limit was hit
4. `wrong_type` - the object is well-formed JSON but one field has the wrong type
5. `enum_drift` - the object is well-formed but an enum field differs only in letter case
6. `negative_count` - the object matches the shape exactly, but `count` is a
   value that makes no business sense (zero or negative)
7. `extra_keys` - the object has every required key, correctly typed, but
   also carries an unrequested `debug` field nobody asked for

Around it, `validate()` checks raw model output against a target shape
(`SCHEMA`: expected keys and types, plus `ALLOWED_STATUS` for the enum
field, and a list field `tags` whose elements are checked separately since
a list of a given element type cannot go into `SCHEMA` as a plain type),
using only `json` and `re` from the standard library. It strips a markdown
fence if the whole response is wrapped in one, parses the JSON, checks each
key and type, and for the status field accepts a case-insensitive match
while normalizing it and flagging the normalization in its returned note.

Once every required key is confirmed present, `validate()` also checks the
other direction: any key in the object that is not in `SCHEMA` fails the
reply with an `unexpected_keys` note naming the stray field. A model padding
its JSON with an extra field it was not asked for (a `debug` flag, a
`confidence` score) is a real structured-output failure mode - some model
APIs offer a strict or no-additional-properties mode specifically to rule
it out - and the required-keys-present check alone would never catch it,
since every required key is still there.

Passing `validate()` only proves the reply has the right shape; it says
nothing about whether the values make sense. `validate_semantics()` is a
second, independent check that only runs once `validate()` has already
passed, and applies one business rule: `count` must be positive. A reply
can be well-typed JSON and still fail this layer, which is exactly what the
`negative_count` style demonstrates.

`run_extraction()` drives the retry loop: each attempt calls `fake_model`,
runs `validate()` and then, only if that passes, `validate_semantics()`,
and on either kind of failure appends the specific failure note to the next
attempt's prompt, up to a small retry budget. It stops and reports success
on the first attempt that passes both checks, or stops and reports failure
once the budget runs out.

## Files

- `structured_output_demo.py` - the fake model, the shape validator, the semantic check, and the retry loop
- `test_structured_output_demo.py` - unittest coverage for all seven styles, the tags field, the unexpected-keys check, the semantic check, and the retry loop

## Run it

```
python3 -B structured_output_demo.py
python3 -B -m unittest
```

## What the demo run shows

Checking each style once on its own: `valid` and `fenced` pass immediately
(the fence gets stripped before parsing), `truncated` fails to parse at all,
`wrong_type` parses but fails its type check, and `enum_drift` passes but
its note shows the enum value being normalized from `Done` to `done`.

A full retry loop started on the `truncated` style fails twice (truncated,
then wrong_type) before recovering on the third attempt (enum_drift, which
passes after normalization) - showing the loop feeding each specific failure
back and recovering from two different real failure types in a row. A loop
given a budget of only one attempt starting from the same point exhausts its
budget and correctly reports failure instead of retrying forever.

A separate run started on `negative_count` shows the second layer at work:
`validate()` passes the reply (the shape and every type are correct), but
`validate_semantics()` rejects it for a count that is not positive, and the
loop retries with that distinct `semantic_error` note. The next attempt
lands on `extra_keys`, which `validate()` itself rejects for the stray
`debug` field, and only the attempt after that lands on `valid` - the same
retry machinery handling two different kinds of failure, one shape-level
and one semantic, in the same run.

A final run started on `extra_keys` shows the unexpected-keys check on its
own: the reply has every required key, correctly typed, but the stray
`debug` field fails it immediately with an `unexpected_keys` note, and the
loop recovers on the next attempt (`valid`) in two tries.
