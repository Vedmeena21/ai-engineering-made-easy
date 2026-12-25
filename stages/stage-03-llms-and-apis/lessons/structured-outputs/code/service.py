"""Simulation of a model service: no network, characters stand in for tokens."""
import hashlib
import json

ALLOWED = {"type", "properties", "required", "additionalProperties",
           "items", "enum", "anyOf", "description"}
TYPES = {"object", "array", "string", "integer", "boolean", "null"}
MAX_DEPTH = 4  # made-up limit


class SchemaError(Exception):
    pass


def types_of(schema):
    kinds = schema.get("type", [])
    return [kinds] if isinstance(kinds, str) else kinds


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
    for name, sub in props.items():
        check_schema(sub, strict, f"{path}.{name}", depth + 1)
    if "items" in schema:
        check_schema(schema["items"], strict, f"{path}[]", depth + 1)
    for i, sub in enumerate(schema.get("anyOf", [])):
        check_schema(sub, strict, f"{path}.anyOf[{i}]", depth + 1)


def build(schema, values, name=""):
    """Walk the schema and fill it with scripted values."""
    if "anyOf" in schema:
        return build(schema["anyOf"][0], values, name)
    if "object" in types_of(schema):
        return {k: build(s, values, k) for k, s in schema["properties"].items()}
    if "array" in types_of(schema):
        return [build(schema["items"], values, name)]
    return values[name]


class Service:
    def __init__(self):
        self.compiled = set()

    def create(self, prompt, fmt, max_chars=200):
        values = {"book_title": "Tide Tables", "copies": 2,
                  "pickup_branch": "north", "needed_by": None}
        if "zero copies" in prompt:
            values["copies"] = 0
        cache = None
        if fmt["type"] == "json_schema":
            check_schema(fmt["schema"], fmt["strict"])
            canonical = json.dumps(fmt["schema"], sort_keys=True)
            key = hashlib.sha256(canonical.encode()).hexdigest()
            cache = "hit" if key in self.compiled else "miss"
            self.compiled.add(key)
            reply = build(fmt["schema"], values)
        else:  # any-JSON mode: parses, but the keys are not promised
            values["quantity"] = values.pop("copies")
            reply = values
        if "home address" in prompt:  # scripted refusal trigger
            return {"stop": "refusal", "text": "That cannot be shared.",
                    "refusal": "asks for a borrower's address", "cache": cache}
        text = json.dumps(reply)
        stop = "max_tokens" if len(text) > max_chars else "end_turn"
        return {"stop": stop, "text": text[:max_chars],
                "refusal": None, "cache": cache}

    def stream(self, prompt, fmt, size=24):
        """Yield the same reply in pieces."""
        text = self.create(prompt, fmt)["text"]
        for start in range(0, len(text), size):
            yield text[start:start + size]
