import json
import unittest

from streaming_demo import (Accumulator, SSEParser, build_wire, consume,
                            fake_stream, DEMO_EVENTS)

WIRE = build_wire()


def parse_all(chunks):
    p, out = SSEParser(), []
    for c in chunks:
        out += p.feed(c)
    return p, out


class ParserTests(unittest.TestCase):
    def test_every_split_point_gives_same_events(self):
        _, whole = parse_all([WIRE])
        for i in range(1, len(WIRE)):
            _, got = parse_all(fake_stream(WIRE, [i]))
            self.assertEqual(got, whole, "split at %d" % i)

    def test_byte_by_byte(self):
        _, whole = parse_all([WIRE])
        _, got = parse_all(fake_stream(WIRE, range(1, len(WIRE))))
        self.assertEqual(got, whole)

    def test_split_inside_utf8_char(self):
        acc = consume(fake_stream(WIRE, [WIRE.index("é".encode()) + 1]))
        self.assertTrue(acc.text.startswith("Café"))

    def test_crlf_and_lf(self):
        _, ev = parse_all([b"data: a\r\n\r\ndata: b\n\n"])
        self.assertEqual([e["data"] for e in ev], ["a", "b"])

    def test_crlf_split_between_cr_and_lf(self):
        _, ev = parse_all([b"data: a\r", b"\n\r", b"\n"])
        self.assertEqual([e["data"] for e in ev], ["a"])

    def test_multiline_data_joined(self):
        _, ev = parse_all([b"data: one\ndata: two\n\n"])
        self.assertEqual(ev[0]["data"], "one\ntwo")

    def test_comment_ignored_and_event_field(self):
        _, ev = parse_all([b": ping\nevent: custom\ndata: x\n\n"])
        self.assertEqual(ev, [{"event": "custom", "data": "x"}])

    def test_event_line_only_dispatches_nothing(self):
        _, ev = parse_all([b"event: ping\n\ndata: a\n\n"])
        self.assertEqual(ev, [{"event": "message", "data": "a"}])

    def test_bare_data_line_dispatches_empty(self):
        _, ev = parse_all([b"data\n\n"])
        self.assertEqual(ev, [{"event": "message", "data": ""}])

    def test_leading_bom_stripped(self):
        bom = b"\xef\xbb\xbf"
        _, whole = parse_all([bom + b"data: a\n\n"])
        self.assertEqual(whole, [{"event": "message", "data": "a"}])
        _, split = parse_all([bom[:2], bom[2:] + b"data: a\n\n"])
        self.assertEqual(split, whole)

    def test_invalid_utf8_replaced(self):
        _, ev = parse_all([b"data: a\xffb\n\n"])
        self.assertEqual(ev[0]["data"], "a\ufffdb")

    def test_incomplete_final_event_dropped(self):
        p, ev = parse_all([b"data: a\n\ndata: half"])
        self.assertEqual(len(ev), 1)
        p.close()
        self.assertEqual((p.buf, p.data), ("", []))


class AccumulatorTests(unittest.TestCase):
    def test_full_run(self):
        acc = consume(fake_stream(WIRE, [5, 40, 99]))
        self.assertEqual(acc.status(), "complete")
        self.assertEqual(acc.text, "Café open, starting your timer. ")
        self.assertEqual(acc.tool_calls()[0]["args"], {"minutes": 25, "label": "tea"})

    def test_fragment_alone_is_not_json(self):
        with self.assertRaises(ValueError):
            json.loads(DEMO_EVENTS[2]["fragment"])

    def test_truncated_stream_detected(self):
        acc = consume(fake_stream(WIRE[:-10], [30]))
        self.assertEqual(acc.status(), "truncated")
        self.assertIn("timer", acc.text)

    def test_truncated_tool_json_fails_at_end(self):
        acc = Accumulator()
        acc.add(DEMO_EVENTS[2])
        with self.assertRaises(ValueError):
            acc.tool_calls()

    def test_a_cut_really_lands_inside_the_accent(self):
        i = WIRE.index("é".encode())
        self.assertEqual(len("é".encode()), 2)
        p = SSEParser()
        p.feed(WIRE[:i + 1])  # only the first byte of the letter
        self.assertNotIn("\ufffd", p.buf)
        self.assertNotIn("é", p.buf)

    def test_truncation_offset_cuts_inside_done_event(self):
        start = WIRE.rindex(b"event: done")
        cut = len(WIRE) - 14
        self.assertTrue(start < cut < len(WIRE) - 2)
        acc = consume(fake_stream(WIRE[:cut], [30]))
        self.assertFalse(acc.done)
        self.assertEqual(acc.status(), "truncated")

    def test_bad_json_and_unknown_type_skipped(self):
        wire = (b"data: not json\n\ndata: [1]\n\ndata: {\"type\": \"new\"}\n\n"
                b"data: {\"type\": \"text\"}\n\n"
                b"data: {\"type\": \"text\", \"text\": \"ok\"}\n\n"
                b"data: {\"type\": \"done\", \"reason\": \"end\"}\n\n")
        acc = consume(fake_stream(wire, [9]))
        self.assertEqual(acc.skipped, 4)
        self.assertEqual(acc.text, "ok")
        self.assertEqual(acc.status(), "complete")

    def test_invalid_bytes_do_not_crash_consume(self):
        wire = b'data: {"type": "text", "text": "a\xffb"}\n\n'
        self.assertEqual(consume([wire]).text, "a\ufffdb")

    def test_interleaved_tool_calls_keep_separate_buffers(self):
        evs = [
            {"type": "tool_args", "id": "a", "name": "set_timer", "fragment": '{"min'},
            {"type": "tool_args", "id": "b", "name": "set_timer", "fragment": '{"label": "x'},
            {"type": "text", "text": "hi "},
            {"type": "tool_args", "id": "a", "fragment": 'utes": 5}'},
            {"type": "text", "text": "there"},
            {"type": "tool_args", "id": "b", "fragment": '"}'},
            {"type": "done", "reason": "end"},
        ]
        acc = consume(fake_stream(build_wire(evs), [40, 200]))
        self.assertEqual(acc.text, "hi there")  # text is a single buffer
        got = {c["id"]: c["args"] for c in acc.tool_calls()}
        self.assertEqual(got, {"a": {"minutes": 5}, "b": {"label": "x"}})

    def test_done_reason_end_is_complete(self):
        acc = consume([build_wire()])
        self.assertEqual((acc.status(), acc.reason), ("complete", "end"))

    def test_length_reason_is_cut_off_and_calls_not_runnable(self):
        evs = [DEMO_EVENTS[2], DEMO_EVENTS[3], {"type": "done", "reason": "length"}]
        acc = consume([build_wire(evs)])
        self.assertEqual(acc.status(), "cut_off")
        self.assertIsNone(acc.runnable_calls())
        with self.assertRaises(ValueError):
            acc.tool_calls()

    def test_done_without_reason_is_not_complete(self):
        acc = consume([build_wire([{"type": "done"}])])
        self.assertEqual(acc.status(), "unknown_end")

    def test_error_keeps_partial_text(self):
        wire = build_wire(DEMO_EVENTS[:2] + [{"type": "error", "message": "boom"}])
        acc = consume(fake_stream(wire, [20]))
        self.assertEqual(acc.status(), "error")
        self.assertEqual(acc.error, "boom")
        self.assertEqual(acc.text, "Café open, starting your timer. ")

    def test_cancel_closes_generator(self):
        closed = []

        def source():
            try:
                yield from fake_stream(WIRE, [10, 50, 90])
            finally:
                closed.append(True)

        acc = consume(source(), stop_after=1)
        self.assertEqual(closed, [True])
        self.assertEqual(acc.text, "Café open, ")
        self.assertEqual(acc.status(), "cancelled")
        self.assertTrue(acc.cancelled)

    def test_error_with_empty_message_still_errors(self):
        for message in ("", None):
            wire = build_wire([{"type": "error", "message": message},
                               {"type": "done", "reason": "end"}])
            acc = consume(fake_stream(wire, []))
            self.assertEqual(acc.status(), "error")
            self.assertIsNone(acc.runnable_calls())

    def test_bad_fragment_leaves_no_phantom_call(self):
        wire = build_wire([{"type": "tool_args", "id": "a", "fragment": 5}])
        acc = consume(fake_stream(wire, []))
        self.assertEqual(acc.tools, {})
        self.assertEqual(acc.skipped, 1)


if __name__ == "__main__":
    unittest.main()
