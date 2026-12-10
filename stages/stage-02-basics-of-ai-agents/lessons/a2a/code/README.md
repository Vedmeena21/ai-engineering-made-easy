# Sign-engraving agent

A client orders a door plate from an agent over A2A 1.0 (JSON-RPC). The agent asks
for the material before it can finish. It uses only standard Python modules and needs
no key or model.

## Run

```
python3 -B client.py
python3 -B client.py --wire
python3 -B -m unittest
```

The first command starts the server on a free port of 127.0.0.1, asks for brass or
oak, then stops the server. With `--wire` it also prints the JSON the client
sends and receives.

## What it shows

- Before ordering anything, the client reads the description the agent publishes
  at `/.well-known/agent-card.json` and picks an interface from it.
- `SendMessage` returning a task, `TASK_STATE_INPUT_REQUIRED`, and a follow-up with
  the same `taskId` and `contextId`.
- `TASK_STATE_COMPLETED` with an artifact, and `TASK_STATE_REJECTED` for wording
  longer than 20 characters.
- `GetTask`, whose result is the task itself with no wrapper.
- Version 1.0 with any patch number, sent as the `A2A-Version` header or request
  parameter. Other versions, or none, are refused.
- Error replies: parse and request errors, version, unknown task, finished task,
  mismatched context, unsupported methods and part types.

## Choices made by this example

These are not spec requirements.

- The client only calls an interface with the same host and port as the card.
- A mismatched `contextId` is answered with -32602.
- JSON-RPC errors are sent with HTTP status 200.
- A repeated `messageId` for the same `taskId` (or for a new order) returns the
  existing task, even if the text differs.
- Request bodies are limited to 16 KiB (413) and `contextId` to 128 characters.
- Requests need `Content-Type: application/json` (415).
- Unpaired surrogates (-32600), `NaN` and infinite numbers (-32700) are refused.

## Left out

- There is no authentication or authorisation. Any program on the same machine that
  knows a task id can read that task or answer it. A `contextId` chosen by a client
  is accepted and has no owner.
- Plain HTTP. Production use requires HTTPS.
- No card signing, streaming, push notifications, task list or cancel.
- `TASK_STATE_WORKING` is never visible to the client.
- Tasks are kept in memory, never expire, and are lost on exit.
- Not tested against any SDK or other A2A software. For real use, start from an
  official A2A SDK.
