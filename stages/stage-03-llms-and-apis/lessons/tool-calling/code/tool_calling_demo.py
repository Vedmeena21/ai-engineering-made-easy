"""Tool calling demo: a registry, a scripted fake model, and the loop. Stdlib only, no network."""
import json

LENGTH_UNITS = {"m": 1.0, "km": 1000.0, "cm": 0.01, "mi": 1609.344, "ft": 0.3048}


# ---- tools: plain functions plus a definition the model would see ----
def convert_length(value, from_unit, to_unit):
    result = value * LENGTH_UNITS[from_unit] / LENGTH_UNITS[to_unit]
    return f"{value} {from_unit} = {round(result, 4)} {to_unit}"


def lookup_rate(currency):
    # Simulates a backend failure whose raw message holds a secret.
    raise ConnectionError("connect to db.internal:5432 failed, password=hunter2")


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
    "lookup_rate": {
        "description": "Look up an exchange rate for a currency code such as EUR.",
        "input_schema": {
            "properties": {"currency": {"type": "string", "maxLength": 3}},
            "required": ["currency"],
        },
        "run": lookup_rate,
    },
}


# ---- a small hand-written validator (not a general JSON Schema library) ----
def _type_ok(value, expected):
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    return False


def validate(args, schema):
    """Return a list of problems; an empty list means the arguments are acceptable."""
    problems = []
    props = schema["properties"]
    for name in schema.get("required", []):
        if name not in args:
            problems.append(f"missing required argument '{name}'")
    for name, value in args.items():
        spec = props.get(name)
        if spec is None:
            problems.append(f"unknown argument '{name}'")
        elif not _type_ok(value, spec["type"]):
            problems.append(f"'{name}' must be a {spec['type']}")
        elif "enum" in spec and value not in spec["enum"]:
            problems.append(f"'{name}' must be one of {spec['enum']}, got {value!r}")
        elif "minimum" in spec and value < spec["minimum"]:
            problems.append(f"'{name}' must be at least {spec['minimum']}")
        elif "maximum" in spec and value > spec["maximum"]:
            problems.append(f"'{name}' must be at most {spec['maximum']}")
        elif "maxLength" in spec and len(value) > spec["maxLength"]:
            problems.append(f"'{name}' must be at most {spec['maxLength']} characters")
    return problems


# ---- execute one call and always produce a result, never an exception ----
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


# ---- the loop ----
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


# ---- scripted fake model: returns pre-written replies, one per round ----
def scripted_model(replies):
    queue = iter(replies)

    def model(messages):
        return next(queue, {"text": "(script ended)"})

    return model


def call(call_id, name, **arguments):
    return {"id": call_id, "name": name, "arguments": arguments}


def print_transcript(messages, final_text):
    for msg in messages:
        if msg["role"] == "user":
            print(f"USER      {msg['content']}")
        elif msg["role"] == "assistant":
            for c in msg.get("tool_calls", []):
                print(f"MODEL     call {c['id']}: {c['name']}({json.dumps(c['arguments'])})")
            if msg.get("text"):
                print(f"MODEL     {msg['text']}")
        else:
            for r in msg["results"]:
                tag = "ERROR" if r["is_error"] else "ok"
                print(f"RESULT    {r['tool_call_id']} [{tag}] {r['content']}")
    print(f"FINAL     {final_text}\n")


def main():
    scenarios = {
        "1. one call, then an answer, with a bad unit corrected on retry": [
            {"tool_calls": [call("c1", "convert_length", value=3, from_unit="furlongs", to_unit="m")]},
            {"tool_calls": [call("c2", "convert_length", value=3, from_unit="mi", to_unit="km")]},
            {"text": "3 miles is about 4.828 km."},
        ],
        "2. two calls in one reply, matched by id": [
            {"tool_calls": [call("a", "convert_length", value=10, from_unit="km", to_unit="mi"),
                            call("b", "convert_length", value=6, from_unit="ft", to_unit="cm")]},
            {"text": "10 km is 6.2137 mi and 6 ft is 182.88 cm."},
        ],
        "3. unknown tool and a tool that raises": [
            {"tool_calls": [call("x", "drop_tables"), call("y", "lookup_rate", currency="EUR")]},
            {"text": "I could not look that up right now."},
        ],
        "4. a runaway model hits the round cap": [
            {"tool_calls": [call(f"r{i}", "convert_length", value=-1, from_unit="m", to_unit="km")]}
            for i in range(10)
        ],
    }
    for title, script in scenarios.items():
        print(f"=== {title}")
        log = []
        messages, final = run_conversation(scripted_model(script), REGISTRY, "Convert some lengths.",
                                           max_rounds=4, private_log=log)
        print_transcript(messages, final)
        if log:
            print(f"PRIVATE LOG (never sent to the model): {log}\n")


if __name__ == "__main__":
    main()
