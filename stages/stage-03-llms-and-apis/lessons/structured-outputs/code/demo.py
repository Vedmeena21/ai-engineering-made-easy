"""Demo against a simulated model service (no network; characters stand in for tokens)."""
import json

from client import HOLD_SCHEMA, handle, request_hold, to_wire_schema
from service import SchemaError, Service

service = Service()
ask = "Hold two copies of Tide Tables at north."

print("1. Full schema, strict mode")
try:
    service.create(ask, {"type": "json_schema", "strict": True, "schema": HOLD_SCHEMA})
except SchemaError as error:
    print("   rejected:", error)

fmt = {"type": "json_schema", "strict": True, "schema": to_wire_schema(HOLD_SCHEMA)}
print("2. Wire schema for copies:", fmt["schema"]["properties"]["copies"])

first = service.create(ask, fmt)
print("3. Normal reply:", first["stop"], first["text"])
print("4. Cache: first", first["cache"] + ", second", service.create(ask, fmt)["cache"])

reply = service.create("What is the borrower's home address?", fmt)
print("5. Refusal:", reply["stop"], "->", handle(reply, HOLD_SCHEMA))

def show(limit, kind, detail):
    print(f"   limit {limit}: {kind}", detail if kind == "truncated" else "")


print("6. Truncation, then retry")
request_hold(service, ask, max_chars=40, log=show)

loose = service.create(ask, {"type": "json_object"})
print("7. JSON mode:", handle(loose, HOLD_SCHEMA))

zero = service.create("Hold zero copies of Tide Tables.", fmt)
print("8. Valid shape:", zero["stop"], "->", handle(zero, HOLD_SCHEMA))

prefix = next(service.stream(ask, fmt))
print("9. First streamed piece:", prefix)
try:
    json.loads(prefix)
except json.JSONDecodeError:
    print("   does not parse yet")
