# GPT family API demo

Stdlib only, no network, no API key. This simulates the service: the server is faked in the same process, the model name is made up, replies follow simple rules and token counts are word counts. It shows the response shape, not real model quality. Stored conversations are not simulated.

Run the tests:

    cd code
    python3 -m unittest -v

The run ends with `Ran 14 tests` and `OK`.

Run the demo:

    python3 gpt_demo.py

Real output:

```
--- request ---
{
  "model": "repair-desk-model",
  "input": [{"type": "message", "role": "user", "content": "My chain keeps slipping."}],
  "instructions": "Reply briefly.",
  "max_output_tokens": 100
}
--- response (trimmed) ---
{
  "id": "resp_1",
  "status": "completed",
  "incomplete_details": null,
  "error": null,
  "output": [
    {"type": "reasoning", "id": "rs_1", "summary": []},
    {
      "type": "message",
      "id": "msg_1",
      "role": "assistant",
      "status": "completed",
      "content": [
        {
          "type": "output_text",
          "text": "Bring it to the shop and a mechanic will take a look.",
          "annotations": []
        }
      ]
    }
  ],
  "usage": {
    "input_tokens": 6,
    "output_tokens": 32,
    "output_tokens_details": {"reasoning_tokens": 20},
    "total_tokens": 38
  }
}
--- normal turn ---
item types: ['reasoning', 'message']
answer: Bring it to the shop and a mechanic will take a look.
tokens: 4 in, 32 out
--- tiny output limit ---
item types: ['reasoning']
incomplete (max_output_tokens), partial text: ''
output tokens billed: 16
--- refusal ---
refused: I cannot help open a lock you do not own.
--- memory between turns ---
no state        input_tokens=5   answer: You have not told me its name.
resend history  input_tokens=35  answer: Your bike is called Biscuit.
previous id     input_tokens=35  answer: Your bike is called Biscuit.
--- store false, then chain ---
request rejected: previous_response_not_found
--- instructions on a chained turn ---
turn 1 instructions: 'Reply briefly.'
turn 2 instructions: None
developer message still in chain: True
```

Files: gpt_demo.py (FakeResponses, build_request, read_reply, describe, extend_history, main) and test_gpt_demo.py (14 tests).
