# Streaming demo

Standard library only, no network, no API key. The server is faked in the same process and the event schema is made up.

Run the tests:

    cd code
    python3 -m unittest -v

The run ends with `Ran 28 tests` and `OK`.

Run the demo:

    python3 streaming_demo.py

Real output:

```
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

Files: streaming_demo.py (build_wire, fake_stream, SSEParser, Accumulator, consume, main) and test_streaming_demo.py (28 tests).
