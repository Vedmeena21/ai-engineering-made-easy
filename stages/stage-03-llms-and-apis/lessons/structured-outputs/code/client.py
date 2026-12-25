"""Client for the simulated model service (no network; characters stand in for tokens)."""
import json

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


def request_hold(service, prompt, max_chars=200, log=lambda *attempt: None):
    """One retry with a larger limit after truncation; none after a refusal."""
    fmt = {"type": "json_schema", "strict": True, "schema": to_wire_schema(HOLD_SCHEMA)}
    for limit in (max_chars, max_chars * 4):
        result = handle(service.create(prompt, fmt, limit), HOLD_SCHEMA)
        log(limit, *result)
        if result[0] != "truncated":
            break
    return result
