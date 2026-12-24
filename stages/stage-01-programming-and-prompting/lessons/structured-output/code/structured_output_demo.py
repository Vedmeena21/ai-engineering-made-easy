"""
Structured output demo.

A small stand-in for "the model" returns one of seven broken-output
styles, picked deterministically from a call counter. Around it sits a
validate-then-retry loop, built only from the standard library (json, re),
that checks the output against a target shape, then against a business
rule, feeds the specific failure back on the next attempt, and gives up
once a small retry budget runs out.

No network calls, no API key.
"""

import json
import re

# the shape every response must match: key -> expected python type.
# tags is a list field, so its elements get a separate check in validate()
# rather than a plain isinstance(obj[key], SCHEMA[key]) against this map.
SCHEMA = {
    "name": str,
    "count": int,
    "status": str,
    "tags": list,
}
ALLOWED_STATUS = ["pending", "done", "failed"]

# matches a markdown code fence wrapped around a payload, optionally tagged
# with a language like ```json, with or without a trailing newline inside it
FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL)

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


def strip_fence(raw):
    """Remove a markdown code fence wrapped around a JSON payload, if one is
    present. Leaves the text alone otherwise."""
    stripped = raw.strip()
    match = FENCE_RE.match(stripped)
    if match:
        return match.group(1).strip()
    return stripped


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


if __name__ == "__main__":
    print("=== every failure style, checked once on its own ===")
    for i, style in enumerate(STYLES):
        raw = fake_model("extract the record", i)
        ok, obj, note = validate(raw)
        if ok:
            sem_ok, sem_note = validate_semantics(obj)
            if not sem_ok:
                ok, note = False, sem_note
        print(f"{style:12s} -> {'OK' if ok else 'FAIL'}: {note}")

    print()
    print("=== a retry loop recovering from two real failures in a row ===")
    result, attempts_used = run_extraction(start_index=2, budget=4)
    print(f"final result: {result}")
    print(f"attempts used: {attempts_used}")

    print()
    print("=== a retry loop that exhausts its budget ===")
    result, attempts_used = run_extraction(start_index=2, budget=1)
    print(f"final result: {result}")
    print(f"attempts used: {attempts_used}")

    print()
    print("=== a retry loop recovering from a semantic failure (right shape, bad value) ===")
    result, attempts_used = run_extraction(start_index=5, budget=3)
    print(f"final result: {result}")
    print(f"attempts used: {attempts_used}")

    print()
    print("=== a retry loop recovering from an extra_keys failure (unrequested field) ===")
    result, attempts_used = run_extraction(start_index=6, budget=2)
    print(f"final result: {result}")
    print(f"attempts used: {attempts_used}")
