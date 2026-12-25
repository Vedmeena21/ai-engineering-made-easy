"""Tests for the simulated model service (no network; characters stand in for tokens)."""
import json
import unittest

from client import HOLD_SCHEMA, handle, request_hold, to_wire_schema, validate
from service import SchemaError, Service, check_schema

WIRE = to_wire_schema(HOLD_SCHEMA)
FMT = {"type": "json_schema", "strict": True, "schema": WIRE}


def obj(**props):
    return {"type": "object", "properties": props,
            "required": list(props), "additionalProperties": False}


class Tests(unittest.TestCase):
    def setUp(self):
        self.service = Service()

    def rejects(self, schema, message):
        with self.assertRaises(SchemaError) as caught:
            check_schema(schema, strict=True)
        self.assertIn(message, str(caught.exception))

    def test_rejections_name_the_path(self):
        self.rejects(HOLD_SCHEMA, "$.copies: unsupported keyword 'minimum'")
        self.rejects(obj(a={"type": "string", "maxLength": 3}), "$.a: unsupported keyword")
        self.rejects(obj(a={"type": "number"}), "$.a: unsupported type")
        self.rejects(dict(WIRE, additionalProperties=True), "$: additionalProperties")
        self.rejects(dict(WIRE, required=["copies"]), "$: every property")
        self.rejects(obj(a=obj(b=obj(c=obj(d={"type": "string"})))), "nested too deeply")

    def test_stripping_keeps_original(self):
        self.assertNotIn("minimum", WIRE["properties"]["copies"])
        self.assertEqual(HOLD_SCHEMA["properties"]["copies"]["minimum"], 1)

    def test_normal_reply_and_cache(self):
        first = self.service.create("hold", FMT)
        self.assertEqual(handle(first, HOLD_SCHEMA)[0], "ok")
        self.assertEqual(first["cache"], "miss")
        self.assertEqual(self.service.create("hold", FMT)["cache"], "hit")

    def test_refusal_is_not_retried(self):
        calls = []
        original = self.service.create
        self.service.create = lambda *a: calls.append(a) or original(*a)
        self.assertEqual(request_hold(self.service, "home address")[0], "refused")
        self.assertEqual(len(calls), 1)

    def test_truncation_and_retry(self):
        short = self.service.create("hold", FMT, max_chars=40)
        self.assertEqual(handle(short, HOLD_SCHEMA)[0], "truncated")
        self.assertEqual(request_hold(self.service, "hold", 40)[0], "ok")
        self.assertEqual(request_hold(self.service, "hold", 5)[0], "truncated")

    def test_unknown_stop_is_not_parsed(self):
        reply = {"stop": "content_filter", "text": "{}", "refusal": None}
        self.assertEqual(handle(reply, HOLD_SCHEMA), ("stopped", "content_filter"))

    def test_json_mode_misses_a_key(self):
        reply = self.service.create("hold", {"type": "json_object"})
        self.assertIn("$.copies: missing", handle(reply, HOLD_SCHEMA)[1])

    def test_dropped_minimum_is_caught_by_client(self):
        reply = self.service.create("zero copies", FMT)
        self.assertEqual(validate(json.loads(reply["text"]), WIRE), [])
        self.assertEqual(handle(reply, HOLD_SCHEMA), ("invalid", ["$.copies: breaks minimum 1"]))

    def test_every_dropped_limit_is_checked(self):
        number = {"type": "integer", "minimum": 1, "maximum": 3}
        text = {"type": "string", "minLength": 2, "maxLength": 3}
        for value, schema, key in ((0, number, "minimum"), (4, number, "maximum"),
                                   ("a", text, "minLength"), ("abcd", text, "maxLength")):
            self.assertEqual(validate(value, schema), [f"$: breaks {key} {schema[key]}"])
            self.assertNotIn(key, to_wire_schema(schema))
        self.assertEqual(validate(3, number) + validate("ab", text), [])

    def test_items_and_any_of(self):
        limit = {"type": "integer", "maximum": 3}
        self.assertEqual(validate([1, 9], {"type": "array", "items": limit}),
                         ["$[1]: breaks maximum 3"])
        either = {"anyOf": [limit, {"type": "null"}]}
        self.assertEqual(validate(None, either), [])
        self.assertEqual(validate(9, either), ["$: matches no option"])

    def test_nullable_object(self):
        inner = dict(obj(copies={"type": "integer"}), type=["object", "null"])
        self.rejects(obj(a=dict(inner, required=[])), "$.a: every property")
        self.rejects(obj(a=dict(inner, additionalProperties=True)), "$.a: additional")
        fmt = dict(FMT, schema=obj(a=inner))
        data = json.loads(self.service.create("hold", fmt)["text"])
        self.assertEqual(data, {"a": {"copies": 2}})
        self.assertEqual(validate(data, fmt["schema"]) + validate(None, inner), [])

    def test_retry_is_logged(self):
        seen = []
        request_hold(self.service, "hold", 40, log=lambda *a: seen.append(a[:2]))
        self.assertEqual(seen, [(40, "truncated"), (160, "ok")])

    def test_stream_prefix_does_not_parse(self):
        pieces = list(self.service.stream("hold", FMT))
        with self.assertRaises(json.JSONDecodeError):
            json.loads(pieces[0])
        self.assertEqual(json.loads("".join(pieces))["copies"], 2)


if __name__ == "__main__":
    unittest.main()
