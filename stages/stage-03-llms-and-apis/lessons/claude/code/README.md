# Claude Messages API demo

Standard library only, no network, no API key. `FakeService` is a scripted simulation of the service, not the real API. The model name is a placeholder and no headers are sent. The validator checks only a few mistakes, its rules on prefill and changed turns are simplified, and token counts and the model maximum are made up.

Run the tests:

    cd code
    python3 -m unittest -v

The run ends with `Ran 25 tests` and `OK`.

Run the demo:

    python3 claude_messages_demo.py

Real output:

```
SIMULATED service, scripted replies
user: When is the next bus from Library?
  stop_reason=tool_use -> run_tools  usage={'input_tokens': 50, 'output_tokens': 20}
  stop_reason=end_turn -> done  usage={'input_tokens': 50, 'output_tokens': 20}
  result: ('done', 'The next bus leaves at 14:10.')
  messages sent in last request: 3
user: And the one after?
  stop_reason=max_tokens -> retry_bigger  usage={'input_tokens': 50, 'output_tokens': 20}
  stop_reason=end_turn -> done  usage={'input_tokens': 50, 'output_tokens': 20}
  result: ('done', 'The one after that is at 14:40.')
  messages sent in last request: 5
user: And the third?
  stop_reason=some_new_reason -> discard  usage={'input_tokens': 50, 'output_tokens': 20}
  result: ('discard', 'Maybe 15:10')
  messages sent in last request: 7
thinking dropped, inside the tool loop: "assistant turn in the active tool loop was changed"
thinking dropped, finished turn: accepted
```

Files: claude_messages_demo.py (build_request, turn_start, validate, FakeService, visible_text, next_step, append_assistant, run_tool, converse, main), test_claude_messages_demo.py (25 tests) and demo_output.txt.
