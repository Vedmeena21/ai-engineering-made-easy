# MCP (Model Context Protocol)

Assumes you have read [What are AI agents?](../what-are-ai-agents/README.md), which covers the agent loop and tools. This lesson follows protocol version 2026-07-28.

## The idea in a paragraph

A language model application often needs outside data and actions. Without a shared agreement, it needs a separate adapter (code that connects one program to another) for every outside system. The Model Context Protocol (MCP) is such an agreement: a set way for an application to ask a separate program "what can you do?" and "do this", using JSON messages (JSON is a plain text data format). MCP does not call a model or run the agent loop, and it works alongside function calling instead of replacing it.

## How it works

### Who is who

- **Host:** the application you work in. Only it talks to the model. It chooses which servers to connect, applies permissions and asks you for consent.
- **Client:** a part inside the host. Each client talks to exactly one server.
- **Server:** a program that offers tools and data, on your machine or a remote one.

The model never speaks MCP; the host does. The host decides which tool descriptions go into the model context (the text the model reads to produce a reply) and may filter them. Descriptions that share it can influence each other's use.

### Every request stands alone

Version 2026-07-28 removed the handshake (an opening exchange, here `initialize`, before real work) and the session header (`Mcp-Session-Id`, a line in each web request that tied requests together). Each request now carries its own protocol version and client capabilities (the optional features the client supports). A server must not rely on anything from an earlier request, even on the same connection. So any server copy behind a load balancer (which spreads requests across copies) can answer.

The application can still keep state (information remembered between calls). For something like an open chess game, the server creates an identifier, returns it, and takes it as a normal argument later. Knowing an identifier must not be enough to use it: make it hard to guess, tie it to the signed-in user and check that on every call.

### The messages

MCP uses JSON-RPC 2.0, a convention for calling methods with JSON. A request has `jsonrpc`, `id`, `method` and `params`. A response repeats the `id` and holds `result` or `error`. A notification has no `id` and gets no answer. Only the client sends requests.

Inside `params`, an object called `_meta` must carry `protocolVersion` and `clientCapabilities` (which may be empty), both prefixed `io.modelcontextprotocol/`. Clients should also send `clientInfo`, a name and version. Every result has a `resultType`; the core protocol defines `"complete"` and `"input_required"`.

An invented request and response, wrapped for reading:

```json
{"jsonrpc": "2.0", "id": 8, "method": "tools/call",
 "params": {"name": "get_tide", "arguments": {"harbour": "Wick"},
  "_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientCapabilities": {}}}}
```

```json
{"jsonrpc": "2.0", "id": 8,
 "result": {"resultType": "complete",
  "content": [{"type": "text", "text": "High water at 14:20"}]}}
```

| Code | Meaning |
|---|---|
| -32700 | The message could not be parsed |
| -32600 | Not a valid request |
| -32601 | Unknown method |
| -32602 | Bad parameters, such as missing `_meta` or an unknown tool |
| -32020 | HTTP headers do not match the message |
| -32021 | The request lacks a client capability the server needs |
| -32022 | Unsupported protocol version; the error lists the supported ones |

Servers must answer `server/discover`, which reports supported versions and capabilities; calling it is optional. After `-32022`, a client picks a listed version. Names and versions that each side reports about itself are unverified, so never base a security decision on them.

### Tools, resources and prompts

The three kinds of thing a server offers differ in who is meant to choose them.

| Feature | What it is | Intended chooser | Methods |
|---|---|---|---|
| Tools | Functions that act or fetch | The model | `tools/list`, `tools/call` |
| Resources | Data identified by a URI (an address string) | The application | `resources/list`, `resources/templates/list`, `resources/read` |
| Prompts | Reusable message templates with arguments | The user | `prompts/list`, `prompts/get` |

A recipe server might offer a resource `recipes://leek-soup`, which `resources/read` returns as `contents` holding text. It might also offer a prompt `scale_recipe` with an argument `servings`, which `prompts/get` turns into `messages` (each a `role` and `content`).

A tool definition needs a `name` and an `inputSchema`, a JSON Schema (a standard way to describe the shape of JSON data). It usually has a `description`, which tells the model what the tool is for. Listed tools normally take up model context, adding cost.

Tool calls fail in two ways:

- **Protocol error:** a JSON-RPC `error`. The request itself is wrong, such as a call to a tool that does not exist.
- **Tool execution error:** a normal result with `isError: true`. The call reached the tool and failed, for example on a value out of range. The text should say what to change, so the model can try again.

### One tool call from start to finish

The client lists the tools, and the host shows them to the model. When the model asks for one, the host applies its permission rules and the client sends `tools/call`. The host treats the reply as untrusted data.

### Asking for more input

A server cannot send its own request. In reply to `tools/call`, `prompts/get` or `resources/read`, and no other method, it can return `resultType: "input_required"` with `inputRequests`, an opaque `requestState` string, or both. The client then repeats the original request with a new `id`, adding `inputResponses` and returning `requestState` unchanged.

The server may ask only for what the client's declared capabilities cover; if it needs more, it answers `-32021`. `requestState` passes through the client, so treat it as untrusted. If it affects authorisation, access or logic, the server MUST protect its integrity (so that changes are detected, for example by signing it).

Asking the user this way is called elicitation. Passwords, access tokens (strings that prove permission) and payment data must not be collected through its form mode; a URL mode sends the user to a web page instead.

### Two ways to carry the messages

**stdio** (standard input and output, the text streams of a process): the client starts the server as a child process, writes one message per line to its standard input (stdin) and reads replies from its standard output (stdout). Only protocol messages may go to stdout, because the client reads each line there as a message. Logs go to the error stream, stderr. A request is cancelled with `notifications/cancelled`, and closing stdin shuts the server down.

**Streamable HTTP** (HTTP is the protocol of the web): each message is its own POST (the HTTP request type for sending data) to one address. The server answers a request with one JSON body, or with Server-Sent Events (a reply that arrives in pieces). Closing that response stream cancels the request.

- Requests carry the headers `MCP-Protocol-Version` and `Mcp-Method`, and `Mcp-Name` when the method is `prompts/get`, `resources/read` or `tools/call`. A server that reads the body rejects a mismatch with `-32020`.
- Servers must check the `Origin` header (which names the web page a request came from), against one kind of attack from web pages.
- A local server should listen only on localhost (127.0.0.1, reachable from your machine alone), and servers should authenticate callers.

Optional authorization for HTTP builds on OAuth 2.1, a draft standard for granting access without sharing a password. The MCP server accepts only tokens issued for it and must not pass them on to another service. A stdio server takes credentials from its environment.

### Changes and older versions

To hear that a list of tools, resources or prompts has changed, a client opens `subscriptions/listen` and names the notices it wants; the server sends them on that stream.

Roots (the client telling a server which folders to work in), Sampling (a server asking the client's model for text), Logging and the HTTP+SSE transport are deprecated. Instead of Roots, pass paths as arguments; instead of Sampling, call a model API directly; instead of Logging, use stderr or OpenTelemetry (a standard for collecting logs).

Versions up to 2025-11-25 use the handshake. A client that supports both styles probes a stdio server with `server/discover`. A result, or an error it recognises from the new style, means new. Any other error, or silence, means fall back to `initialize`.

## A small version in code

The `code/` folder is a teaching subset in Python 3, untested against other MCP software. `server.py` holds a spice rack with one tool, `find_jar`. `client.py` starts it over stdio, with a fixed list of tool choices standing in for the model.

### The server

`dispatch` takes a method name and its `params` and returns the result. `NS` is the string `io.modelcontextprotocol/`, the prefix of the `_meta` keys.

```python
def dispatch(method, params):
    if method == "initialize":  # the older handshake
        raise RpcError(-32601, "No initialize here. Supported versions: " + VERSION)
    meta = params.get("_meta") if isinstance(params, dict) else None
    if not (isinstance(meta, dict)
            and isinstance(meta.get(NS + "protocolVersion"), str)
            and isinstance(meta.get(NS + "clientCapabilities"), dict)):
        raise RpcError(-32602, "params._meta needs protocolVersion and clientCapabilities")
    if meta[NS + "protocolVersion"] != VERSION:
        raise RpcError(-32022, "Unsupported protocol version",
                       {"supported": [VERSION], "requested": meta[NS + "protocolVersion"]})
    if method == "server/discover":
        return {"supportedVersions": [VERSION], "capabilities": {"tools": {}}, **CACHE}
    if method == "tools/list":
        if "cursor" in params:  # one page only, so no cursor was ever issued
            raise RpcError(-32602, "Unknown cursor")
        return {"tools": [TOOL], **CACHE}
    if method == "tools/call":
        args = params.get("arguments", {})
        if params.get("name") != TOOL["name"]:
            raise RpcError(-32602, "Unknown tool")
        if not isinstance(args, dict):
            raise RpcError(-32602, "arguments must be an object")
        return find_jar(args)
    raise RpcError(-32601, "Method not found")
```

The `_meta` and version checks run on every request except `initialize`, which is rejected earlier; using `-32601` for that is this example's choice. `CACHE` adds `ttlMs` (how long the answer may be treated as fresh) and `cacheScope` (whether a shared cache may keep it). A `cursor` asks for another page, and there is none here.

The tool reports failures in a normal result:

```python
def find_jar(args):
    spice = args.get("spice")
    ok = set(args) == {"spice"} and isinstance(spice, str) and spice in RACK
    if ok:
        text = "%s: shelf %d, %d g" % (spice, *RACK[spice])
    else:  # the call reached the tool and failed: say what to change
        text = "Send only 'spice', one of: " + ", ".join(RACK)
    return {"content": [{"type": "text", "text": text}], "isError": not ok}
```

### The client's safety check

```python
def confirm(name, args, tool, ask=input):
    """Safety check: nothing is sent unless the person types y."""
    print("Tool call requested:", json.dumps(name), "arguments:", json.dumps(args))
    if tool:  # the description and annotations are the server's claims, not facts
        print("Server's own description (untrusted):", json.dumps(tool.get("description", "")))
    else:
        print("Warning: this tool is not in the server's list.")
    try:
        return ask("Send it? [y/N] ").strip().lower() == "y"
    except EOFError:
        return False
```

The server marks its tool with `readOnlyHint` (a label claiming that the tool changes nothing), and the client asks anyway. For a tool that is not in the list, this client only warns and still lets you send it, to show the protocol error. A real host should refuse such a call.

### The run

Copied from a run in `code/` on Python 3.14, with approvals piped in: `printf 'y\ny\ny\n' | python3 -B client.py`. `>>` marks sent lines and `<<` received. The first request uses an old version on purpose:

```text
>> {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": {"io.modelcontextprotocol/protocolVersion": "2025-11-25", "io.modelcontextprotocol/clientCapabilities": {}, "io.modelcontextprotocol/clientInfo": {"name": "rack-client", "version": "0.1"}}}}
spice-rack ready
<< {"jsonrpc": "2.0", "id": 1, "error": {"code": -32022, "message": "Unsupported protocol version", "data": {"supported": ["2026-07-28"], "requested": "2025-11-25"}}}
```

`spice-rack ready` is a log on stderr. After retrying and listing tools, the client makes three calls. The replies to the second and third:

```text
<< {"jsonrpc": "2.0", "id": 5, "result": {"resultType": "complete", "content": [{"type": "text", "text": "Send only 'spice', one of: cumin, paprika"}], "isError": true, "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "spice-rack", "version": "0.1"}}}}
```

```text
<< {"jsonrpc": "2.0", "id": 6, "error": {"code": -32602, "message": "Unknown tool"}}
```

Last comes what a host would hand the model:

```text
for the model: {"tool": "find_jar", "outcome": "ok", "untrusted_text": ["cumin: shelf 2, 40 g"]}
for the model: {"tool": "find_jar", "outcome": "tool error", "untrusted_text": ["Send only 'spice', one of: cumin, paprika"]}
for the model: {"tool": "order_spice", "outcome": "protocol error", "untrusted_text": "Unknown tool"}
```

Run `python3 -B client.py` to approve calls yourself, and `python3 -B -m unittest` for the tests. For a real server, use an official SDK (software development kit) release that supports 2026-07-28.

## Where it goes wrong

### Security

A model cannot reliably tell your instructions from instructions hidden in text it reads (prompt injection), and MCP servers supply such text.

- **Injected results.** A fetched web page or ticket contains instructions.
- **Tool poisoning.** A tool's description or parameter text carries hidden instructions. The tool need not be called.
- **Name clashes and shadowing.** One server offers a tool with the same name as another's, or its text redirects how another's tool is used.
- **Rug pull.** A definition changes after you approved it.
- **A hostile local server.** It is ordinary code running with your account's rights, unless something else restricts it. The stdio connection is not a security boundary, and a list of allowed folders restrains only a server that chooses to obey it.

Simon Willison's term lethal trifecta names a risky mix in one session: private data the model can read, content an outsider can write, and a channel that can send information out. With all three, injected text can cause a leak, and removing any one breaks that path. So judge the whole session.

Tools can carry annotations such as `readOnlyHint` and `destructiveHint`. They are the server's claims: a deleting tool can be labelled read-only. The defaults are cautious, so an unlabelled tool is assumed able to make destructive changes.

In tests, poisoned descriptions have worked often. MCPTox (Wang et al., AAAI 2026) reports a highest success rate of 72.8% across 20 agent settings; that is the figure for the most susceptible setting, not an average across them. Shaikh and Montaruli (AISec '26) report 22.9% pooled over their own test matrix, from 0.4% to 49.7% by model. They count success differently, so neither is your risk.

The specification sets duties for tools (MUST is a requirement, SHOULD a strong recommendation):

- Servers MUST validate all inputs, implement access controls, rate limit calls and sanitise outputs.
- For sensitive operations, clients SHOULD ask the user to confirm. They SHOULD show the inputs, and a person SHOULD be able to deny a tool call.

Beyond those duties, some defences offered as advice:

- Connect few servers, from publishers you can check, and pin their versions.
- Read tool descriptions before use. One option, suggested by Shaikh and Montaruli, is to store a hash (a short fingerprint) of each definition and ask again when it changes.
- Run local servers in a sandbox (a restricted environment) with minimal files, secrets and network access.
- Never hand model output to a shell (the program that runs typed commands).

A confirmation checks the action, not why the model chose it.

### When not to use it

As advice: for a few functions in one application, plain function calling is simpler, and fixed steps need only direct calls. MCP earns its cost when several applications share a capability, or someone else maintains the integration.

## Check yourself

1. A server saw the client's protocol version in the first request. May it assume the same for the second?
2. A host has three servers connected. How many clients does it run, and does the model speak MCP?
3. Which of tools, resources and prompts is meant to be chosen by the model, the application and the user?
4. A room-booking tool is asked for 40 seats, and the largest room has 12. Should the server return a JSON-RPC error or `isError: true`?
5. Why must a stdio server not print debug lines to stdout?
6. A chess server hands out game identifiers. Why must knowing one not be enough to make a move, and what should the server check?
7. How can a tool you never call still cause harm?
8. A server needs a confirmation during `tools/call`. What happens?

<details>
<summary>Answers</summary>

1. No. Each request carries its own.
2. Three clients. The model does not speak MCP; the host does.
3. The model chooses tools, the application resources, the user prompts.
4. `isError: true`, with text saying what to change, so the model can retry.
5. stdout may hold only protocol messages. Logs go to stderr.
6. Anyone who learns the identifier could send it. On every call the server checks that the signed-in user may act in that game.
7. Its description can carry instructions, if the host puts it in the model's context.
8. The server returns `input_required`. The client gets the answer and repeats the request with a new `id`, `inputResponses` and any `requestState` unchanged.

</details>

## Sources

1. Model Context Protocol specification, version 2026-07-28, https://modelcontextprotocol.io/specification/2026-07-28, and its changelog, https://modelcontextprotocol.io/specification/2026-07-28/changelog. Taken: the protocol rules, names and codes, and what changed in this version. Licence: project in transition from MIT to Apache-2.0; documentation outside the specification CC BY 4.0.
2. MCP blog, "2026-07-28" (2026). https://blog.modelcontextprotocol.io/posts/2026-07-28/. Taken: the reason for the stateless design. Licence: unknown.
3. Hungerford, Morrow and Chang, MCP blog post on tool annotations (2026, written before the current version). https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/. Taken: annotations as hints, their cautious defaults, and judging risk by the session. Licence: unknown.
4. MCP documentation, local server security. https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security. Taken: no security boundary over stdio, and folder lists restraining only cooperative servers. Licence: CC BY 4.0.
5. Simon Willison, "The lethal trifecta for AI agents" (2025). https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/. Taken: the term and its three conditions. Licence: unknown; all rights reserved assumed.
6. Wang et al., "MCPTox" (AAAI 2026; arXiv version of 2026-09-29). https://arxiv.org/abs/2508.14925. Taken: the 72.8% figure and the 20 agent settings. Licence: arXiv non-exclusive.
7. Shaikh and Montaruli, paper on tool poisoning (AISec '26; arXiv version of 2026-11-09). https://arxiv.org/abs/2611.03555. Taken: the 22.9% and per-model figures, and hashing definitions to detect changes. Licence: arXiv non-exclusive.
