# A2A (Agent2Agent Protocol)

Assumes you have read [What are AI agents?](../what-are-ai-agents/README.md) and [MCP](../mcp/README.md), which covers JSON-RPC, JSON Schema, Server-Sent Events, prompt injection and the lethal trifecta. This lesson follows A2A 1.0 (specification release v1.0.1, dated 2026-05-28).

## The idea in a paragraph

Sometimes an agent built by one team has to hand work to an agent built by another, without seeing that agent's memory, prompts or tools. The Agent2Agent Protocol (A2A) is an agreement for doing this over ordinary web connections. The agent being asked publishes a description of itself, and the asking side sends it a message. If the work needs tracking, the answer is a task. A task is a record with an identifier and a state, such as working, waiting for input or finished. This matters because delegated work may take a long time or stop to ask a question.

## How it works

### Next to MCP

| Question | MCP | A2A |
|---|---|---|
| What is on the other side | A program offering tools and data | Another agent that decides how to do the work |
| What is tracked | Core requests stand alone (tracked tasks are an extension) | A stored task with a state |
| How a client finds out what is there | It is configured, then asks | It reads a published card |
| How more input is requested | In core requests, an `input_required` result and a retry; extensions can differ | A task state, then a new message naming the same task |

### Roles and objects

The **client** starts requests and may itself be an agent. The **server**, or remote agent, receives them and keeps its insides hidden.

| Object | What it is | Purpose |
|---|---|---|
| Agent Card | A JSON document describing the agent | Lets a client decide whether and how to call |
| Message | One turn, from `ROLE_USER` or `ROLE_AGENT` | Requests, questions, answers and progress notes |
| Part | A piece of content in a message or artifact | One of `text`, `url`, `data` (any JSON value) or `raw` (file bytes as base64 text) |
| Task | A tracked job with a `status` | Long or multi-step work can be asked about later |
| Artifact | An output of a task, made of parts | Keeps results apart from conversation |
| Context | A `contextId` shared by related tasks and messages | Groups one ongoing job |

Outputs SHOULD (a strong recommendation) go in artifacts rather than messages, because a task's history may leave messages out. The agent chooses how to answer: a quick, self-contained reply may be a bare message with no task.

### The Agent Card

A server MUST (a requirement) make a card available. A client may fetch the path `/.well-known/agent-card.json` from the server's domain (a "well-known" path is an agreed address on a website), look in a registry (a catalogue of agents, with no standard interface), or be configured with it.

The card's own `version` field is the agent's, not the protocol's. `supportedInterfaces` lists addresses, each with a `url`, a `protocolBinding` (the way messages are put on the network) and a `protocolVersion`. `skills` says what the agent claims to do. `capabilities` holds optional features such as `streaming` and `pushNotifications`. A card may also carry a signature, a value made with the publisher's private key that others check with the matching public key to detect changes.

A card can also declare how to prove who you are, in `securitySchemes` and `securityRequirements`. The kinds are API keys, HTTP authentication, OAuth 2.0, OpenID Connect (a sign-in layer on OAuth) and mutual TLS (an encrypted connection where both ends show certificates). Some samples in the specification use a field called `security` instead; follow the `.proto` file, the formal definition of the data objects. A card can also announce a fuller extended card for signed-in clients.

### Requests and replies

There are three standard bindings: JSON-RPC 2.0, gRPC (a remote call system using a compact binary format) and HTTP+JSON (ordinary web addresses and verbs). This lesson uses JSON-RPC.

The operations are `SendMessage`, `SendStreamingMessage`, `GetTask`, `ListTasks`, `CancelTask`, `SubscribeToTask`, `GetExtendedAgentCard`, and four that create, get, list and delete push notification settings. An exchange goes like this:

1. Fetch the card.
2. Pick the first interface listed that you support. If it has a `tenant` (a value selecting one customer or space on a shared server), send it with each request.
3. Get credentials as the card's scheme describes, outside A2A, and send them where the scheme says, usually in an HTTP header.
4. POST a `SendMessage` request with the header `A2A-Version: 1.0`.
5. Read the reply: `result` holds exactly one of `task` or `message`.
6. If the task needs input, answer it. When it is finished, read its artifacts.

Field names use camelCase, and fixed values keep their full names, such as `ROLE_USER`. A message needs a `messageId` made by the sender, a `role` and at least one part.

One shape is easy to get wrong: `SendMessage` wraps its result in `task` or `message`, while `GetTask` (whose parameter is `id`) and `CancelTask` return the task object itself.

Older examples follow version 0.3, with a `kind` field on parts, slash-style method names such as `message/send` and lowercase roles. None of these belong in 1.0.

### Task states

| State (prefix `TASK_STATE_`) | Meaning | Group |
|---|---|---|
| `SUBMITTED` | Received | Under way |
| `WORKING` | Being processed | Under way |
| `INPUT_REQUIRED` | Waiting for more input from the client | Interrupted |
| `AUTH_REQUIRED` | Waiting for an authorisation step | Interrupted |
| `COMPLETED` | Finished successfully | Terminal |
| `FAILED` | Ended with an error | Terminal |
| `CANCELED` (one L) | Cancelled before finishing | Terminal |
| `REJECTED` | The agent declined | Terminal |

An interrupted task is also called paused. There is also `TASK_STATE_UNSPECIFIED`, a placeholder for an unknown state. "Interrupted" and "terminal" are the specification's words; "under way" is a label used here.

One path a task can take:

```text
SUBMITTED -> WORKING -> INPUT_REQUIRED -> (client answers) -> WORKING -> COMPLETED
```

This is an illustration: the specification defines no table of allowed moves between states.

To answer `INPUT_REQUIRED`, read the question in `status.message`, then reply in a fresh message carrying that `taskId` (and its `contextId`). For `AUTH_REQUIRED`, sort out the authorisation the agent asks for, normally outside A2A, and keep following the task's state.

A terminal task is never restarted. Follow-up work is a new task, usually in the same context, which can point back through `referenceTaskIds`.

### Identifiers

The server makes task ids; a client cannot choose one for a new task. An unknown `taskId` gives `TaskNotFoundError`. If a message's `contextId` does not match its task, the server MUST reject it. A client SHOULD NOT invent a `contextId` unless it knows how the server treats it. A server that cannot accept a proposed one MUST refuse, not swap in another. An agent MAY use `messageId` to spot a repeated message, so a client that retries after a timeout should resend the same `messageId`; a new one looks like a new request. The example client makes a fresh id on every call and does not retry. Sending to a terminal task gives `UnsupportedOperationError`.

### Waiting for slow work

By default `SendMessage` answers when the task is finished or paused. With `configuration.returnImmediately` set to `true`, it answers once the task exists. (Some sentences in the specification say operations return immediately; its configuration section and the `.proto` file say `SendMessage` waits by default.) A client can then follow progress in three ways:

- **Polling:** ask again with `GetTask`.
- **Streaming:** hold a connection open and receive events, if the card says `streaming`.
- **Push:** register a webhook (a web address of yours that the agent POSTs to), if the card says `pushNotifications`.

The specification does not fully agree with itself on which states close a stream.

### Errors and versions

The standard JSON-RPC codes apply, plus these:

| Code | Name |
|---|---|
| -32001 | `TaskNotFoundError` |
| -32002 | `TaskNotCancelableError` |
| -32003 | `PushNotificationNotSupportedError` |
| -32004 | `UnsupportedOperationError` |
| -32005 | `ContentTypeNotSupportedError` |
| -32006 | `InvalidAgentResponseError` |
| -32007 | `ExtendedAgentCardNotConfiguredError` |
| -32008 | `ExtensionSupportRequiredError` |
| -32009 | `VersionNotSupportedError` |

JSON-RPC errors may carry extra objects in `error.data`, each with an `@type`; using the type `google.rpc.ErrorInfo` is a SHOULD. It has a `reason` such as `TASK_NOT_FOUND` and the `domain` `a2a-protocol.org`.

Only the major and minor version numbers count, so the header says `1.0` even for release v1.0.1. The client MUST send it with every request, as the `A2A-Version` header or as a request parameter of the same name. A missing or empty value is read as 0.3.

## A small version in code

The `code/` folder is a teaching subset in Python 3 that needs nothing beyond what ships with Python, and no model or key. It leaves out some required operations, so it is not a conforming server. An engraving shop agent takes an order for a door plate and cannot finish until it knows the material. It is untested against any SDK (software development kit) or other A2A software.

**It has no authentication or authorisation.** Any program on the same machine that knows a task id can read or answer that task, and a `contextId` chosen by a client is accepted and has no owner. It uses plain HTTP on localhost (127.0.0.1, reachable only from your machine).

### The agent handles a message

The server's `Desk` object keeps tasks in `self.tasks`, the wording of each order in `self.wording`, and messages already handled in `self.seen`. `find` returns a task by id or raises `TaskNotFoundError`. `set_status` writes a task's state, time and optional message. `read_message` checks the incoming message, and `require` raises an error with the given code (-32602 if none is given).

```python
    def send(self, params):
        msg, text = read_message(params)
        key = (msg.get("taskId"), msg["messageId"])
        task_id = msg.get("taskId") or self.seen.get(key)
        if task_id is None:  # new order: the server makes the task id
            # There is no authentication, so a contextId chosen by the client
            # is accepted as it is and has no owner.
            task = {"id": str(uuid.uuid4()),
                    "contextId": msg.get("contextId") or str(uuid.uuid4())}
            self.tasks[task["id"]], self.wording[task["id"]] = task, text
            self.seen[key] = task["id"]
            if len(text) > MAX_WORDING:
                set_status(task, "TASK_STATE_REJECTED", f"Limit: {MAX_WORDING} characters.")
            else:
                set_status(task, "TASK_STATE_INPUT_REQUIRED", "brass or oak?")
            return {"task": task}
        task = self.find(task_id)
        require(msg.get("contextId", task["contextId"]) == task["contextId"],
                "contextId does not match the task")
        if key in self.seen:  # a repeated message changes nothing
            return {"task": task}
        require(task["status"]["state"] not in
                ("TASK_STATE_COMPLETED", "TASK_STATE_REJECTED"), "Task is finished", -32004)
        self.seen[key] = task["id"]
        material = text.lower()
        if material not in PRICES:
            set_status(task, "TASK_STATE_INPUT_REQUIRED", "Accepted: brass or oak.")
        else:
            order = {"wording": self.wording[task["id"]], "material": material,
                     "price": PRICES[material]}
            task["artifacts"] = [{"artifactId": "plate-order", "parts": [{"data": order}]}]
            set_status(task, "TASK_STATE_COMPLETED")
        return {"task": task}
```

The first message is the wording to engrave. The limit, materials and prices are inventions of this example, as is answering a mismatched context with -32602: the specification names no code for it. The check for a finished task lists only the two terminal states this server can produce.

A repeated `messageId` for the same task, or for a new order, returns the existing task and changes nothing. This server does so even if the text differs. It reads only the first part of a message and ignores the rest.

### The client picks an interface and answers

In the client, `rpc` sends one JSON-RPC request to the chosen interface. `message` builds a user message, adding `taskId` and `contextId` when given a task. `result` returns the reply's result, or raises if the reply is an error.

```python
def pick_interface(card_url, card):
    """Take JSONRPC 1.0 on the card's own host and port (this example's caution)."""
    for item in card["supportedInterfaces"]:
        if (item["protocolBinding"], item["protocolVersion"]) == ("JSONRPC", "1.0") \
                and urlsplit(item["url"])[:2] == urlsplit(card_url)[:2]:
            return item
    raise RuntimeError("no usable interface on the card")
```

Requiring the card's own host and port is this example's caution, not a protocol rule.

```python
def order(interface, wording, ask):
    """Place one order, answering up to three questions; return the task."""
    got = result(rpc(interface, "SendMessage", message(wording)))
    for _ in range(3):
        if "task" not in got:
            raise RuntimeError("the agent replied with a message, not a task")
        task = got["task"]
        if task["status"]["state"] != "TASK_STATE_INPUT_REQUIRED":
            break
        answer = ask(task["status"]["message"]["parts"][0]["text"])
        got = result(rpc(interface, "SendMessage", message(answer, task)))
    return got["task"]
```

`ask` gets the answer from a person. The limit of three questions stops an endless loop.

### The run

From a run in `code/` on Python 3.14, with the answer piped in: `printf 'oak\n' | python3 -B client.py`.

```text
Agent's own claim (untrusted): 'Up to 20 characters, on brass or oak.'
Agent asks: brass or oak? Stored state: TASK_STATE_COMPLETED
Artifact: {'wording': 'The Okafors', 'material': 'oak', 'price': 30}
Second order: TASK_STATE_REJECTED
Message to a finished task: -32004
No version header: -32009
```

The second order has wording over 20 characters, so it is rejected.

Add `--wire` to print the traffic. These blocks are from one such run, starting with the card:

```json
{
  "name": "engraving-desk",
  "description": "Engraves short wording on a door plate.",
  "version": "0.1.0",
  "supportedInterfaces": [
    {
      "url": "http://127.0.0.1:49543/rpc",
      "protocolBinding": "JSONRPC",
      "protocolVersion": "1.0"
    }
  ],
  "skills": [
    {
      "id": "engrave-plate",
      "name": "Engrave a plate",
      "tags": [
        "engraving"
      ],
      "description": "Up to 20 characters, on brass or oak."
    }
  ],
  "capabilities": {
    "streaming": false,
    "pushNotifications": false
  },
  "defaultInputModes": [
    "text/plain"
  ],
  "defaultOutputModes": [
    "text/plain",
    "application/json"
  ]
}
```

The first request and its reply:

```text
>>> POST http://127.0.0.1:49543/rpc
Content-Type: application/json
A2A-Version: 1.0
{
  "jsonrpc": "2.0",
  "id": "b24707b9-9b02-4fc5-9aa8-e85ce2bd71ea",
  "method": "SendMessage",
  "params": {
    "message": {
      "messageId": "5a0c7bfa-2122-43f8-bd57-c19243311be9",
      "role": "ROLE_USER",
      "parts": [
        {
          "text": "The Okafors"
        }
      ]
    }
  }
}
```

```text
<<< HTTP 200
{
  "jsonrpc": "2.0",
  "id": "b24707b9-9b02-4fc5-9aa8-e85ce2bd71ea",
  "result": {
    "task": {
      "id": "d91b67e6-f2a5-43ec-9634-bfa30c0312e0",
      "contextId": "94c07f48-12b4-48de-927d-5064d9627959",
      "status": {
        "state": "TASK_STATE_INPUT_REQUIRED",
        "timestamp": "2026-12-10T09:38:38.658Z",
        "message": {
          "messageId": "f98bb9a8-76d2-49b1-a870-c8658c3bdb2a",
          "role": "ROLE_AGENT",
          "parts": [
            {
              "text": "brass or oak?"
            }
          ],
          "taskId": "d91b67e6-f2a5-43ec-9634-bfa30c0312e0",
          "contextId": "94c07f48-12b4-48de-927d-5064d9627959"
        }
      }
    }
  }
}
```

And the reply to a message sent to the finished task:

```text
<<< HTTP 200
{
  "jsonrpc": "2.0",
  "id": "a8c5cfac-dd1d-46dd-8a41-eebbfd23173d",
  "error": {
    "code": -32004,
    "message": "Task is finished",
    "data": [
      {
        "@type": "type.googleapis.com/google.rpc.ErrorInfo",
        "reason": "UNSUPPORTED_OPERATION",
        "domain": "a2a-protocol.org"
      }
    ]
  }
}
```

The specification's JSON-RPC example shows this `@type`, with the reason `TASK_NOT_FOUND`. The rule for forming a reason (capitals with underscores, without "Error") is written in its gRPC and HTTP+JSON sections; this example applies it to its other error names.

Other choices made here: JSON-RPC errors use HTTP status 200, bodies are capped at 16 KiB and `contextId` at 128 characters, and requests need `Content-Type: application/json`. The server accepts version 1.0 with any patch number, from the header or the request parameter. Streaming, push, listing, cancelling and card signing are left out. Run `python3 -B -m unittest` for the tests. For real use, start from an official SDK, such as those for [Python](https://github.com/a2aproject/a2a-python), [JavaScript](https://github.com/a2aproject/a2a-js) or [Go](https://github.com/a2aproject/a2a-go).

## Where it goes wrong

### What the specification requires

- Production traffic uses HTTPS or TLS (the encryption layer under HTTPS).
- The server authenticates (checks who is calling) every request against what it declares.
- It authorises (checks what that caller may do) every operation, before any lookup that could leak, and reveals only what the caller may see.
- Input is validated before use, and the extended card needs authentication.
- File references are validated against server-side request forgery (SSRF), where an attacker makes a server fetch an address it should not.
- A webhook sender includes the configured credentials, and the receiver checks them.
- A key that is revoked or expired is never accepted when verifying a card signature.

Also, clients SHOULD check the server's certificate, and servers SHOULD NOT let errors separate "missing" from "not allowed". Agents SHOULD refuse webhook addresses that point inside their own network. Signing a card is optional (MAY); a client given a signed card SHOULD check one signature or more.

### Threats that remain

A card is the other party's description of itself. A valid signature shows who signed it and that it has not changed since, not that the skills are real or the agent safe. A study of deployed cards (Guirao Aguilera, Misra and Lopez-Morales, 2026) found 310 by probing 36.1 million domains; its annotators rated 282 of them benign, 27 suspicious and one malicious, judging card text only and not behaviour.

Card text can also steer a model that is choosing whom to call. A small experiment in a survey by Kong and co-authors, probably run before 1.0 was released, had a malicious card's wording make a client keep picking that agent.

An analysis called A2ABreak (Lotfi and co-authors, 2026) reports 11 weaknesses open to an attacker who follows the specification. Among the authors' findings: skills are self-declared, a caller's identity can be lost across a chain of agents, paused tasks have no expiry, and ownership of a context is not spelled out, so one caller might write into another's.

Advice beyond the requirements, by the moment it applies:

- **Choosing an agent:** use cards from sources you picked and a list of permitted agents, and look again when a card's content changes. For signatures, rely on keys you set up yourself, not on a key address the card supplies.
- **Sending work:** share sensitive material only with an agent you have a separate reason to trust. Keep any credential small in scope, short in life and meant for one recipient, and do not let approval for one step cover the next.
- **Reading replies:** treat what comes back the way you would treat a web form filled in by a stranger. Before anything acts on it, check that it has the shape and values you expected, and decide in your own code what happens next. A reply that tries to steer your model then has little to steer. For a step that cannot be reversed, put a person in front of it.
- **Receiving webhooks:** a call tells you only that something may have changed. Read the task with `GetTask` before acting, and cope with the same notice arriving twice.
- **Running a server:** record which signed-in caller opened each context and refuse others. Random ids are a second layer behind the authorisation check. Set an expiry for paused tasks, and turn away other protocol versions openly.

### When not to use it

As advice: for a fixed function with fixed inputs, a plain web request or a tool is simpler. A2A is worth the extra work when the other side decides for itself, belongs to someone else, or runs long enough to need tracking.

## Check yourself

1. Before sending anything, where does a client find out whether an agent can stream?
2. `SendMessage` returns a task in `TASK_STATE_INPUT_REQUIRED`. What does the client send next?
3. A finished plate order needs one letter changed. Same task or new one, and what links them?
4. Which states are terminal, and which are interrupted?
5. A client leaves out `A2A-Version` when calling an agent that supports only 1.0. What happens, and why?
6. A card's signature verifies. What do you now know, and what do you not?
7. Another user learns your task id and asks for the task. What should the server do?
8. Why should the output of a job be an artifact and not a message?

<details>
<summary>Answers</summary>

1. In `capabilities.streaming` on the agent's card.
2. A new message with a new `messageId`, the same `taskId` (and matching `contextId`) and the answer.
3. A new task, usually in the same `contextId`, naming the old one in `referenceTaskIds`.
4. Terminal: completed, failed, canceled, rejected. Interrupted: input required, auth required.
5. The missing header is read as 0.3, so the agent answers with a version-not-supported error (-32009).
6. The signer's key produced the signature and the card is unchanged. Not that the skills are real or the agent is safe.
7. It must check authorisation and reveal nothing. It should answer so that "not allowed" looks the same as "not found".
8. Artifacts are the task's outputs. Messages are for conversation and may be left out of the history.

</details>

## Sources

1. A2A Protocol specification and `a2a.proto`, release v1.0.1 (2026-05-28). https://github.com/a2aproject/A2A/tree/v1.0.1. Taken: definitions, field and method names, states, error codes, the card path, versioning and security duties. Licence: Apache-2.0.
2. Lotfi, Rahman, Karim and Bertino, "A2ABreak" (arXiv version of 2026-10-24). https://arxiv.org/abs/2609.10871. Taken: the count of 11 weaknesses and the examples named from them. Licence: CC BY 4.0.
3. Guirao Aguilera, Misra and Lopez-Morales, "We Have All the Cards" (arXiv version of 2026-11-13). https://arxiv.org/abs/2611.18887. Taken: the figures on deployed Agent Cards. Licence: CC BY 4.0.
4. Kong and co-authors, survey of agent communication (arXiv version of 2025-11-27). https://arxiv.org/abs/2506.19676. Taken: the experiment on card wording and agent choice. Licence: arXiv non-exclusive.
