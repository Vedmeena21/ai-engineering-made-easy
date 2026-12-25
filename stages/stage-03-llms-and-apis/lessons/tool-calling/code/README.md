# Tool calling demo

Standard library only, no network, no API key. The model is scripted.

Run the tests:

    cd code
    python3 -m unittest -v

Real output (last lines):

```

----------------------------------------------------------------------
Ran 17 tests in 0.000s

OK
```

Run the demo:

    python3 tool_calling_demo.py

Real output:

```
=== 1. one call, then an answer, with a bad unit corrected on retry
USER      Convert some lengths.
MODEL     call c1: convert_length({"value": 3, "from_unit": "furlongs", "to_unit": "m"})
RESULT    c1 [ERROR] invalid arguments: 'from_unit' must be one of ['cm', 'ft', 'km', 'm', 'mi'], got 'furlongs'
MODEL     call c2: convert_length({"value": 3, "from_unit": "mi", "to_unit": "km"})
RESULT    c2 [ok] 3 mi = 4.828 km
MODEL     3 miles is about 4.828 km.
FINAL     3 miles is about 4.828 km.

=== 2. two calls in one reply, matched by id
USER      Convert some lengths.
MODEL     call a: convert_length({"value": 10, "from_unit": "km", "to_unit": "mi"})
MODEL     call b: convert_length({"value": 6, "from_unit": "ft", "to_unit": "cm"})
RESULT    a [ok] 10 km = 6.2137 mi
RESULT    b [ok] 6 ft = 182.88 cm
MODEL     10 km is 6.2137 mi and 6 ft is 182.88 cm.
FINAL     10 km is 6.2137 mi and 6 ft is 182.88 cm.

=== 3. unknown tool and a tool that raises
USER      Convert some lengths.
MODEL     call x: drop_tables({})
MODEL     call y: lookup_rate({"currency": "EUR"})
RESULT    x [ERROR] unknown tool 'drop_tables'. Available tools: convert_length, lookup_rate
RESULT    y [ERROR] tool 'lookup_rate' failed to run. Try again later or use another tool.
MODEL     I could not look that up right now.
FINAL     I could not look that up right now.

PRIVATE LOG (never sent to the model): ["lookup_rate raised ConnectionError('connect to db.internal:5432 failed, password=hunter2')"]

=== 4. a runaway model hits the round cap
USER      Convert some lengths.
MODEL     call r0: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r0 [ERROR] invalid arguments: 'value' must be at least 0
MODEL     call r1: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r1 [ERROR] invalid arguments: 'value' must be at least 0
MODEL     call r2: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r2 [ERROR] invalid arguments: 'value' must be at least 0
MODEL     call r3: convert_length({"value": -1, "from_unit": "m", "to_unit": "km"})
RESULT    r3 [ERROR] invalid arguments: 'value' must be at least 0
FINAL     Stopped after 4 rounds without a final answer.
```

Files: tool_calling_demo.py (two tools, validate, execute_call, run_conversation, scripted_model, main) and test_tool_calling_demo.py (17 tests).
