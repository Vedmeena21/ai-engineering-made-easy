"""Streaming demo: bytes -> SSE events -> accumulated text and tool call.
Stdlib only. No network, no key. The event schema is made up for this demo."""
import codecs
import json
import re

LINE_END = re.compile(r"\r\n|\n|\r")


DEMO_EVENTS = [
    {"type": "text", "text": "Café open, "},
    {"type": "text", "text": "starting your timer. "},
    {"type": "tool_args", "id": "t1", "name": "set_timer", "fragment": '{"minutes": 2'},
    {"type": "tool_args", "id": "t1", "fragment": '5, "label": "te'},
    {"type": "tool_args", "id": "t1", "fragment": 'a"}'},
    {"type": "done", "reason": "end"},
]


def build_wire(events=DEMO_EVENTS):
    """Return the byte payload a server could send (made-up schema)."""
    out = ": keep-alive comment\r\n\r\n"
    for ev in events:
        out += "event: %s\ndata: %s\n\n" % (ev["type"], json.dumps(ev, ensure_ascii=False))
    return out.encode("utf-8")


def fake_stream(wire, cuts):
    """Yield wire in chunks split at the given byte offsets (any offset is fine)."""
    start = 0
    for cut in list(cuts) + [len(wire)]:
        if cut > start:
            yield wire[start:cut]
            start = cut


class SSEParser:
    """Incremental SSE decoder: feed bytes, get back finished events."""

    def __init__(self):
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.buf, self.started = "", False
        self.event, self.data = None, []

    def feed(self, chunk):
        text = self.decoder.decode(chunk)
        if text and not self.started:  # drop a BOM at the very start only
            self.started = True
            if text.startswith("\ufeff"):
                text = text[1:]
        self.buf += text
        if self.buf.endswith("\r"):  # may be the first half of CRLF, wait
            return self._lines(self.buf[:-1], keep="\r")
        return self._lines(self.buf, keep="")

    def _lines(self, text, keep):
        parts = LINE_END.split(text)
        self.buf = parts.pop() + keep  # last piece has no line end yet
        events = []
        for line in parts:
            ev = self._line(line)
            if ev:
                events.append(ev)
        return events

    def _line(self, line):
        if line == "":  # blank line dispatches the event
            if not self.data:  # no data line seen: nothing to dispatch
                self.event = None
                return None
            ev = {"event": self.event or "message", "data": "\n".join(self.data)}
            self.event, self.data = None, []
            return ev
        if line.startswith(":"):  # comment
            return None
        name, _, value = line.partition(":")
        value = value[1:] if value.startswith(" ") else value
        if name == "data":
            self.data.append(value)
        elif name == "event":
            self.event = value
        return None

    def close(self):
        """Stream ended: whatever is half-built is dropped, never dispatched."""
        self.buf, self.event, self.data = "", None, []


class Accumulator:
    """Builds final text and tool calls from events."""

    def __init__(self):
        self.text, self.tools = "", {}
        self.done, self.error, self.reason = False, None, None
        self.cancelled, self.skipped = False, 0

    def add(self, ev):
        kind = ev.get("type")
        if kind == "text":  # text is one buffer: one reply, in order
            self.text += ev["text"]
        elif kind == "tool_args":  # tool arguments: one buffer per call id
            fragment = ev["fragment"]
            if not isinstance(fragment, str):
                raise TypeError("fragment must be text")  # before any state changes
            call = self.tools.setdefault(ev["id"], {"name": None, "raw": ""})
            call["name"] = ev.get("name", call["name"])
            call["raw"] += fragment  # fragments are not valid JSON alone
        elif kind == "done":
            self.done, self.reason = True, ev.get("reason")
        elif kind == "error":
            self.error = ev.get("message") or "unknown error"  # never empty
        else:
            self.skipped += 1  # unknown type: count it, do not crash

    def tool_calls(self):
        """Parse arguments once, at the end. A bad fragment raises here."""
        return [{"id": i, "name": c["name"], "args": json.loads(c["raw"])}
                for i, c in self.tools.items()]

    def runnable_calls(self):
        """Calls that are safe to run, or None if the reply is not complete."""
        if self.status() != "complete":
            return None
        try:
            return self.tool_calls()
        except ValueError:
            return None

    def status(self):
        if self.error:
            return "error"  # partial text is kept on purpose
        if self.cancelled:
            return "cancelled"
        if not self.done:
            return "truncated"
        if self.reason == "end":
            return "complete"
        return "cut_off" if self.reason == "length" else "unknown_end"


def consume(chunks, stop_after=None):
    """Run parser + accumulator over a chunk iterator. Close it on exit."""
    parser, acc, seen = SSEParser(), Accumulator(), 0
    try:
        for chunk in chunks:
            for raw in parser.feed(chunk):
                seen += 1
                try:
                    acc.add(json.loads(raw["data"]))
                except (ValueError, KeyError, TypeError, AttributeError):
                    acc.skipped += 1  # bad JSON or wrong shape: skip, keep going
                if acc.error:
                    return acc  # error: stop reading
                if stop_after and seen >= stop_after and not acc.done:
                    acc.cancelled = True  # cancel: stop reading
                    return acc
        parser.close()
        return acc
    finally:
        if hasattr(chunks, "close"):
            chunks.close()  # runs the generator's cleanup


def main():
    wire = build_wire()
    accent = wire.index("é".encode())  # first byte of the accented letter
    cuts = [7, 31, accent + 1, 90, 118, 145, 170, 200, len(wire) - 9]  # mid-line, mid-char
    acc = consume(fake_stream(wire, cuts))
    print("status:", acc.status())
    print("text:", acc.text)
    print("tool calls:", acc.tool_calls())

    print("--- truncated (connection dropped) ---")
    acc = consume(fake_stream(wire[:-14], cuts))  # last 14 bytes lie inside the done event
    print("status:", acc.status(), "| text kept:", repr(acc.text))

    print("--- mid-stream error ---")
    bad = build_wire(DEMO_EVENTS[:2] + [{"type": "error", "message": "overloaded"}])
    acc = consume(fake_stream(bad, [50]))
    print("status:", acc.status(), "|", acc.error, "| partial text:", repr(acc.text))

    print("--- cancel after 2 events ---")
    closed = []

    def source():
        try:
            yield from fake_stream(wire, cuts)
        finally:
            closed.append(True)

    acc = consume(source(), stop_after=2)
    print("status:", acc.status(), "| text:", repr(acc.text), "| generator closed:", bool(closed))


if __name__ == "__main__":
    main()
