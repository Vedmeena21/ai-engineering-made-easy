# Streaming

## The idea in a paragraph

A language model produces its reply a piece at a time, and a streaming API lets the client see those pieces while the model is still generating instead of waiting for the full answer. On the wire this is one long HTTP response whose body arrives in many small deliveries. Many hosted model APIs frame the body as server-sent events: each event is a few `name: value` lines closed by an empty line. A client that consumes this has four separate jobs: turn raw bytes into lines, turn lines into events, turn events into an accumulated reply (text and tool calls), and decide what that reply means once the stream stops. Many streaming bugs come from mixing those four jobs together, so this lesson keeps them apart.

## How it works

### Why stream at all

A long reply can take many seconds. Streaming puts the first words on screen almost at once, but it does not make generation faster. It also adds a new situation: a reply can be half delivered, and the client needs a policy for that.

### The framing: server-sent events

Many model APIs send the reply as a stream of events in one text format, and the parser follows a short set of rules.

- An empty line ends the current event and hands it over. An event that has no `data` line is not dispatched, and the empty line just resets it. A byte order mark at the very start of the stream is dropped.
- Lines that open with a colon are comments, often keep-alive pings, and are skipped.
- Any other line is split at its first colon into a field name and a value. If the value starts with a space, that one space is removed, and no more.
- A line with no colon is a field name with an empty value.
- The field `data` holds the payload, and several `data` lines in one event are joined with a newline. The field `event` gives a type label. Unknown fields are skipped.
- Lines may end in carriage return plus line feed, a lone line feed, or a lone carriage return. The text is UTF-8.

For model APIs the `data` value is usually a JSON object, and its shape and event names differ between providers. This lesson uses a made-up schema with a text event, a tool-argument event, a done event and an error event. A real client skips event types it does not recognise.

### Chunk boundaries are not event boundaries

Each network read returns whatever bytes are available. A read can end mid-line, between the two characters of a line ending, mid-JSON, or in the middle of a character that takes several bytes in UTF-8.

Two habits follow. Keep a buffer, so only complete lines are processed. And decode with an incremental decoder, which remembers half of a split character. A read that ends in a carriage return may be half of a two-character line ending, so hold it back. Chunk sizes and timing are not under the client's control, so a parser must not depend on either. Test a parser by cutting the same bytes at every position and checking the events are identical.

### Assembling text and tool arguments

Each text event carries a fragment of the final string, in order. Append it to a buffer and do not trim it, since a fragment may start with a space that matters. Text is a single buffer. Each tool call has an id, and the client keeps one buffer per id, so interleaved calls stay apart.

A tool call's arguments are a JSON document, and when they stream, what arrives are arbitrary slices of that text. One slice might be `{"minutes": 2`, the next `5, "label": "te`, the next `a"}`. None parses alone, and the first cut lands inside a number and the second inside a word. So join the fragments per call, in order, and parse once when the call is complete. Parsing after every fragment and ignoring failures tends to lose the call. A lenient partial parser can feed a live preview, but never a run.

### How a stream ends

A well-behaved stream ends with an explicit terminal event, and that event can carry a stop reason. A whole reply needs the terminal event with reason `end` and no earlier error event. Running out of data proves nothing, because a dropped connection also ends the loop. A reason of `length` means the model hit a limit, so the reply is cut off. The endings are complete, cut_off, error, truncated (data stopped with no terminal event), and cancelled, which is the client's own choice. A terminal event with a missing or unrecognised reason is unknown_end, not a success.

### An error can arrive after a success status

The status line is sent before the first byte of the body, and once it says success the server cannot take it back. If generation fails later, the only way to report it is an error event inside the body. A client that checks only the status treats the reply as fine. Look for the error event, and treat the reply as failed. Whether a fresh request is worthwhile depends on what the error says, such as a temporary overload versus a rejected request.

### A dropped connection says nothing

If the network changes or a server crashes, no error event can be sent. The reader gets a transport exception or sometimes just an ordinary-looking end of body, so the terminal event is the only proof of a finish.

Some servers support reconnection. Events can carry an `id` field, the server can send a `retry` field with a wait time, and a client that reconnects can send the last id it saw so the server resumes after it. Support varies, and the demo does not implement it.

An event counts only once its closing empty line arrives, so a client that follows the format drops an unfinished event at the end of the data. If the cut falls in the event that carried the answer, it is lost silently. An idle timeout is guidance only and is not shown in the code: if no bytes at all arrive for longer than a generous limit, treat the stream as stalled.

### Cancellation and cleanup

Stopping the reading loop on a cancel is not enough, because the response stays open and the connection can stay checked out. Close the response on every exit path, a normal finish, an error and a cancel, using a context manager or `try` with `finally`.

In runtimes where cancellation arrives as an exception, a broad catch can swallow it and silently break stop buttons and timeouts. Do the cleanup, then let the cancellation continue. In Python async code that means re-raising the cancellation exception. A cancel is a decision, so it should not be retried.

### Partial output policy

A partial reply is a normal result, so keep an explicit state for each reply (complete, cut_off, error, truncated, cancelled) with the partial content beside it, rather than one string.

- Text: show partial text if you like, marked unfinished, and do not save it into history as a finished turn.
- Retry safety: sending the request again and discarding the partial output is safe for the model output itself, not for side effects already run. It costs time and the new reply may differ.
- Tool calls: never run a call whose arguments are incomplete or do not parse. Even a parsed call can be followed by an error, so run side effects only after the terminal event, and guard them against running twice.
- Length limits: hitting the limit is a normal ending with a reason. A tool call cut there will not parse, and the status is cut_off.

## A small version in code

The file `streaming_demo.py` uses only the standard library, needs no network and no key, and plays a fake server in the same process. This is the scripted reply.

```python
DEMO_EVENTS = [
    {"type": "text", "text": "Café open, "},
    {"type": "text", "text": "starting your timer. "},
    {"type": "tool_args", "id": "t1", "name": "set_timer", "fragment": '{"minutes": 2'},
    {"type": "tool_args", "id": "t1", "fragment": '5, "label": "te'},
    {"type": "tool_args", "id": "t1", "fragment": 'a"}'},
    {"type": "done", "reason": "end"},
]
```

Two text events, three argument fragments of one `set_timer` call, and a done event with the reason `end`. The accented letter takes more than one byte in UTF-8.

```python
def build_wire(events=DEMO_EVENTS):
    """Return the byte payload a server could send (made-up schema)."""
    out = ": keep-alive comment\r\n\r\n"
    for ev in events:
        out += "event: %s\ndata: %s\n\n" % (ev["type"], json.dumps(ev, ensure_ascii=False))
    return out.encode("utf-8")
```
```python
def fake_stream(wire, cuts):
    """Yield wire in chunks split at the given byte offsets (any offset is fine)."""
    start = 0
    for cut in list(cuts) + [len(wire)]:
        if cut > start:
            yield wire[start:cut]
            start = cut
```

`build_wire` mixes both line-ending styles. `fake_stream` cuts the bytes at any offsets, even inside a character. Next is the parser, which knows nothing about text or tools.

```python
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
```

`feed` decodes incrementally, so half a multi-byte character waits inside the decoder, and invalid bytes become the replacement character instead of raising. A leading byte order mark is removed once, at the start. A trailing carriage return is held back. `_lines` splits on all three line endings and keeps the unfinished last piece.

```python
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
```

This is the line grammar. An empty line dispatches the event only if at least one `data` line was seen, since an event with no data line is reset and dropped. A bare `data` line counts as a data line with an empty value. Comments are dropped, the first colon splits name from value, and several `data` lines are joined with a newline.

```python
    def close(self):
        """Stream ended: whatever is half-built is dropped, never dispatched."""
        self.buf, self.event, self.data = "", None, []
```

`close` is the unfinished-event rule: whatever is half-built is erased, never delivered.

```python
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
```

Text is one buffer, since there is one reply in order. Argument fragments are joined into a raw string per call id, so two calls in flight stay apart. `tool_calls` runs `json.loads` once per finished string, and a bad fragment raises there. `runnable_calls` returns `None` unless the status is complete, and also when parsing fails. `status` encodes the endings: error first, then cancelled, then truncated when no done event came, then the done reason: `end` is complete, `length` is cut_off, anything else is unknown_end. Unknown event types are counted in `skipped`.

```python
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
```

The `finally` closes the generator on a normal finish, an early return on an error, a cancel, or an exception. Bad JSON, a wrong shape or an unknown type is counted in `skipped` and reading goes on. When `stop_after` is reached before a done event, `cancelled` is set, so a stop is not mistaken for a dropped connection. After a normal loop end, `parser.close()` discards any half-built event. The driver `main` in the same file runs four scenarios.

The cut offsets land inside lines, and one is computed in `main` as one byte past the start of the accented letter, so it falls inside that character (a test checks this). The second scenario removes the last 14 bytes, which lie inside the done event (a test checks this too), imitating a dropped connection. The third ends with an error event. The fourth stops after two events and records whether cleanup ran. Run `python3 streaming_demo.py` in the `code` folder. This is the real output:

```text
status: complete
text: Café open, starting your timer. 
tool calls: [{'id': 't1', 'name': 'set_timer', 'args': {'minutes': 25, 'label': 'tea'}}]
--- truncated (connection dropped) ---
status: truncated | text kept: 'Café open, starting your timer. '
--- mid-stream error ---
status: error | overloaded | partial text: 'Café open, starting your timer. '
--- cancel after 2 events ---
status: cancelled | text: 'Café open, starting your timer. ' | generator closed: True
```

Reading the output: the first run is complete despite the cuts, with the arguments parsed once at the end. The truncated run never saw the done event, so the partial text is kept but not called finished. The error run keeps its two good events. The cancel run reports "cancelled" and the closed flag is `True`, so cleanup ran.

The tests are in `test_streaming_demo.py`. Run them with `python3 -m unittest` from the same folder. They report `Ran 28 tests` and `OK`. They cover every split point, a byte-by-byte run, the accent cut, the event with no data line, a leading byte order mark, skipped bad events, interleaved tool calls, reason `length`, an empty error message, and cancellation.

## Where it goes wrong

1. Splitting every read on newlines with no carry-over buffer, so lines and events break at read boundaries.
2. Treating one read as one event, or one fragment as valid JSON.
3. Parsing every argument fragment and swallowing the failure, which loses the call.
4. Trusting the success status when an error event can follow it.
5. Treating the end of data as success, with no terminal-event check.
6. Running a tool on a partial call, or before the reply has ended.
7. Crashing on a comment, a keep-alive, bad JSON or an event type the client has not seen.
8. Stopping the loop without closing the response, or swallowing a cancel in a broad catch.
9. Saving a partial reply as a finished message.
10. Assuming one provider's event names apply everywhere.

## Check yourself

1. Why can a single tool-argument fragment not be parsed on its own?

   Answer: A fragment is an arbitrary slice of the JSON text and is usually invalid alone.

2. What dispatches a server-sent event, and what happens to an event with no closing empty line when the data ends?

   Answer: An empty line dispatches it. The unfinished event is discarded.

3. How can a stream fail even though the status was a success?

   Answer: The status is sent before generation and cannot change, so a later problem can only arrive inside the body as an error event.

4. How do you tell a dropped connection from a normal finish?

   Answer: By whether the terminal event arrived. The end of data looks the same in both cases, and a dropped connection sends no error event.

5. Why are buffers keyed by call id?

   Answer: Several blocks or calls can be in progress at once, and each needs its own buffer so fragments do not mix.

6. Besides stopping the loop, what must a client do on cancel?

   Answer: Close the response, ideally in a `finally` or context-manager path.

7. A stream is cut with a tool call's arguments half received. What should the client do with that call?

   Answer: Discard it and never run it.
