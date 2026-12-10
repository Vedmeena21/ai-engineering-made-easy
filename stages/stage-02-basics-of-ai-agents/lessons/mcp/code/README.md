# A small MCP exchange over stdio

This is a teaching subset of the Model Context Protocol, spec version 2026-07-28. It is not an MCP implementation and has not been tested against other MCP software. It needs Python 3 only: standard library, no API key, no network.

## Files

- `server.py`: a spice rack server with one tool, `find_jar`. It answers `server/discover`, `tools/list` and `tools/call`, one JSON message per line.
- `client.py`: starts the server as a child process and runs a scripted list of tool choices that stands in for a language model.
- `test_rack.py`: tests that run the server as a subprocess.

## Run

```
python3 -B client.py
python3 -B -m unittest
```

The client asks before each tool call. Type `y` to send it. Anything else, or end of input, refuses it.

## What the run shows

1. A request with an old version is rejected with `-32022`, then sent again with a supported one.
2. No opening handshake takes place. Instead, `params._meta` on each request states which protocol version the client speaks and what it can handle.
3. A missing spice returns a normal result with `isError: true`. An unknown tool returns a JSON-RPC error.

## The safety check

The client shows the tool name and arguments and sends nothing without a `y`. The tool description and its `readOnlyHint` come from the server, so neither one skips the question. Server text is printed with control characters escaped and is kept as labelled data. The scripted model never reads it, so this code does not demonstrate a defence against prompt injection (instructions hidden in text a model reads). Saying `y` approves what will be sent and gives no insight into what led a model to ask for it.

## Left out

- Testing against other MCP software. None has been done.
- HTTP transport, authorization, extensions.
- Resources and prompts.
- Multi round-trip requests (`input_required`).
- Subscriptions, progress, cancellation.
- `outputSchema` and `structuredContent`.
- Pagination. The server has a single page and rejects any cursor.
- Full JSON Schema validation (the one tool checks its own argument by hand).
- Fallback to the older `initialize` handshake.
- Request timeouts, restart of a crashed server, audit log, rate limits.
- Pinning tool definitions to detect later changes.
- Full checking of server replies. The client assumes well-formed fields and stops with a Python error otherwise.
- Cache handling: `ttlMs` and `cacheScope` are sent but not used.
