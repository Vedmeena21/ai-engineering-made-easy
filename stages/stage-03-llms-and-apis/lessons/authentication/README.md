# Authentication

## The idea in a paragraph

A hosted model API usually bills by use and keeps a quota for each account, so every request has to say which account it belongs to. The common answer is an API key: a long random string that the provider issues and maps to your account. The server does not ask who is typing or for a second proof. Unless extra restrictions are set up, a valid string is enough: whoever holds it can do everything that key is allowed to do, and the account pays. Possession equals identity. Every practice in this lesson follows from that, and serves one of two aims: keep the string away from strangers, and make it cheap to replace when it gets out anyway.

## How it works

### Bearer credentials and the Authorization header

"Bearer" describes the scheme, not the format of the key: whoever bears the credential is accepted. That is why a leaked key is useful to an attacker at once.

The standard place for a credential is the `Authorization` request header. Its value is a scheme word followed by the credential, and for bearer use the word is `Bearer`. A known field lets tools, proxies and logging code treat it with care. Some providers expect a different header name, so check what yours documents.

Two rules go with the header:

- Use https. Without encryption in transit, anyone along the path can read the key.
- Keep the key out of the URL. Addresses tend to be written into server logs, browser history and proxy records, where headers usually are not.

### Where the key must never be

Leaks are often accidents, so it helps to know the usual places.

- Source code and anything committed to version control, including private repositories. A private repository can be breached, shared with the wrong person or made public later, and history keeps old versions. An ignored settings file only helps while the ignore rule holds.
- Browser scripts and mobile applications. Users can open and inspect them. Put your own backend in between: the app calls the backend, and only the backend holds the key and calls the model API.
- URLs and query strings.
- Chat, email, tickets, forums and third-party tools. Giving a tool your key means trusting its owner with your account.
- Model prompts and coding assistants. A key pasted into a prompt, or an environment file read by an agent, can end up in stored transcripts.
- Log output, error messages and crash reports. Mask any value that could reach them.
- Sharing between people. With one key per person or service, a leak points to a source and revoking it affects only that one.

### Environment variables and secrets managers

A process receives environment variables from whatever starts it: named values that sit outside the program text. It separates what the code does from what the deployment knows. The appeal is practical: no extra library is needed, and each place the program runs can supply its own value.

Set it with care. A key typed into a shell command is often saved in shell history. For local work, put it in a file that is listed in `.gitignore`, and load that file into the environment before the program starts, since Python does not read it by itself. On a hosting platform, use its secret settings.

The case against treating it as the final resting place is that the value is plain text inside the process. Child processes can inherit it, and it can surface in crash dumps and diagnostic output.

A secrets manager is a separate encrypted store with access control, an audit trail and support for rotation, which suits teams and production. It has costs. The program may now depend on it to start. The credentials that open the manager need protecting too. The provider decides when a key stops working, so a lifetime recorded only in the manager changes nothing by itself.

The two approaches often meet: the manager holds the key and hands it to the process, sometimes as an environment variable in the last step. Guidance differs on that step. Some guidance accepts it; other guidance prefers a mounted file or a fetch straight into memory. Choose by looking at where the program runs and who can inspect its process.

### 401 versus 403

- 401 means the request lacked valid credentials. The header may be missing or malformed, or the key mistyped, unknown, expired or revoked. A new or corrected credential can fix it.
- 403 means the server could read the request and still refuses it. In the usual case the identity is accepted and the permission is missing. Sending the same credential again will not help; one with the right access might.

So a 403 is rarely fixed by regenerating a key with the same permissions, and a 401 is not fixed by widening permissions. A related status, 429, means too many requests. Real services do not always follow these meanings exactly, so read the error body too.

### Rotation and revocation

Rotation replaces a working key with a new one on purpose. Revocation disables a key so that it stops working.

When the provider allows two live keys, rotate in this order: create the new key, deploy it, check that it works, then revoke the old one. Revoking first breaks every client still using the old key.

After a suspected leak the order changes: revoke first, then create a replacement and update the applications. Removing the secret from version history is slow and can break other references, and it matters much less once the key is dead. Revocation stops further use of the key; it does not undo what was already done with it. Review usage for calls you do not recognise.

How often to rotate is a trade-off. Frequent rotation shortens the time a stolen key stays useful and keeps the procedure practised, but each change costs effort and can break something. Ask how much harm this key could do and how many places it has been, and set the interval from that. A suspected leak does not wait for the schedule.

### Least privilege and limits

A key that can do everything makes every leak total. Give each key only the permissions its job needs, and keep development, testing and production on different keys. Some platforms can exchange an identity they already trust for a temporary token, which shrinks the useful life of a stolen one.

Limits are not authentication, but they contain the damage when it fails. Spend limits and rate limits cap use, and restricting which network addresses may use a key adds a second lock. An alert only informs you. A limit that refuses requests also refuses your own users once reached, and that refusal is not an identity problem even when it looks like an error with your key.

### Detecting a leak and redacting logs

Watch usage and spend for activity that does not match what the team did. Also scan for keys: a secret scanner searches text for strings shaped like known credentials. Run it before each commit and on the whole history, and remember issue text, comments and wikis. Some code hosts can also reject a push that contains a recognised key, before it reaches the shared repository. Pattern matching can miss unfamiliar formats, so a clean scan is not proof.

For logs:

- Never log the full credential. Use a masked tail, a hash or a label.
- Redact where the log text is produced, such as in the HTTP client or a logging filter.
- Watch for debug output that dumps headers, exception text that includes the request, and tools that print the whole environment.
- Test it: send a fake key through the logging path and assert that it never appears in the output.

## A small version in code

The code in the `code/` folder uses only Python's standard library, makes no network call and uses made-up keys. A small fake server stands in for the provider so that both refusals can be produced on demand.

The first function reads the key and stops if it is missing or blank. It has no default, because a default would hide a configuration mistake.

```python
# 1. Load the key from the environment, never from the source code.
def load_key(env, name="DEMO_API_KEY"):
    key = env.get(name)
    # A missing or blank key is an error. Never fall back to a default.
    if key is None or not key.strip():
        raise RuntimeError(
            f"{name} is not set. Set it outside the source code."
        )
    return key.strip()
```

The environment is passed in as a dictionary, which makes testing easy; a real program would pass `os.environ`.

Next come the header and two helpers that keep the key out of logs. `mask` shows only the last four characters of a long key and nothing of a short one. `redact` replaces every copy of one known key inside a piece of text.

```python
# 2. Send the key in the Authorization header as a Bearer token.
def build_headers(key):
    return {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


# 3. Mask a key for logs: show only the last 4 characters of a long key.
def mask(key):
    if len(key) < 20:
        return "****"
    return "..." + key[-4:]


# Replace every copy of the key inside a piece of text.
def redact(text, key):
    if not key:
        return text
    return text.replace(key, mask(key))
```

The scanner is a regular expression for the shape of this demo's keys. It needs no knowledge of which keys exist.

```python
KEY_PREFIX = "sk-demo-"
KEY_PATTERN = re.compile(r"sk-demo-[A-Za-z0-9]{24}")
```

```python
# 4. Find strings that look like keys, for example before a commit.
def scan_for_keys(text):
    return KEY_PATTERN.findall(text)
```

The fake server stores each key with a set of scopes and a revoked flag. Its `handle` method checks in a fixed order.

```python
    def handle(self, headers, needed_scope):
        auth = headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return 401  # no credentials sent
        record = self.keys.get(auth[len("Bearer "):])
        if record is None or record["revoked"]:
            return 401  # unknown or revoked key
        if needed_scope not in record["scopes"]:
            return 403  # key is fine, but not allowed to do this
        return 200
```

The first two checks are about identity: with no `Bearer` header, or an unknown or revoked key, the answer is 401. Only then does the server look at permission, so a valid key without the needed scope gets 403.

Rotation issues a new key, runs a check while both keys work, and revokes the old one only if the check passes. If it fails, the new key is revoked and the old one stays.

```python
# 6. Rotate: issue a new key, check it, and only then revoke the old one.
def rotate(server, old_key, check):
    new_key = server.issue(server.keys[old_key]["scopes"])
    # Both keys work during the check, so running clients do not break.
    if not check(new_key):
        server.revoke(new_key)
        return old_key
    server.revoke(old_key)
    return new_key
```

The caller supplies `check`, which in real use would make a harmless request with the new key. The new key inherits the old scopes, so rotation does not widen access.

The demo issues a key with only the `read` scope. It loads that key with `load_key` and passes the result to `build_headers`, the same path a real request would take.

```python
    server = FakeServer()
    key = server.issue({"read"}, key=KEY_PREFIX + "A1b2C3d4E5f6G7h8I9j0K1l2")
    print("key in use:", mask(key))

    try:
        load_key({})
    except RuntimeError as err:
        print("missing key:", err)

    # A plain dict stands in for os.environ, so the demo needs no setup.
    loaded = load_key({"DEMO_API_KEY": key})
    print("valid key, read:", server.handle(build_headers(loaded), "read"))
    print("valid key, write:", server.handle(build_headers(key), "write"))
    print("no header:", server.handle({}, "read"))
    print("wrong key:", server.handle(build_headers(KEY_PREFIX + "x" * 24), "read"))
```

The second half covers the log leak and the rotation.

```python
    log_line = f"calling api with {key}"
    print("leaks found in raw log line:", len(scan_for_keys(log_line)))
    safe_line = redact(log_line, key)
    print("log line after redact:", safe_line)
    print("leaks found after redact:", len(scan_for_keys(safe_line)))

    seen = []

    def check(new):
        seen.append((server.handle(build_headers(key), "read"),
                     server.handle(build_headers(new), "read")))
        return seen[-1][1] == 200

    new_key = rotate(server, key, check)
    print("during overlap (old, new):", seen[0])
    print("after rotation, old key:", server.handle(build_headers(key), "read"))
    print("after rotation, new key:", server.handle(build_headers(new_key), "read"))
```

Running `python3 auth_demo.py` prints this:

```
key in use: ...K1l2
missing key: DEMO_API_KEY is not set. Set it outside the source code.
valid key, read: 200
valid key, write: 403
no header: 401
wrong key: 401
leaks found in raw log line: 1
log line after redact: calling api with ...K1l2
leaks found after redact: 0
during overlap (old, new): (200, 200)
after rotation, old key: 401
after rotation, new key: 200
```

What the output shows:

- The same key gets 200 for `read` and 403 for `write`. Its identity is fine; it was never given `write`, so regenerating it with the same scope would change nothing.
- A missing header and a never-issued key both get 401. In neither case can the server tell who is asking.
- The scanner finds one key in the raw log line and none after `redact`, because the masked form no longer matches the pattern.
- During the overlap both keys get 200. Afterwards the old key gets 401 and the new one 200.

## Where it goes wrong

- "My repository is private, so the key is fine." Treat anything committed as readable by others.
- "I deleted the commit, so the key is gone." It may already have been copied. Revoke it.
- "The environment variable is encrypted." The process sees plain text.
- "The page is obfuscated, so a key in the browser is safe." Obfuscation slows reading and does not stop it.
- "A 401 means the server is down." It means credentials were missing or rejected.
- "Printing the key once to check it is harmless." Terminals, logs and shared screens can keep what was printed.

## Check yourself

Try each question before opening the answer.

1. Why can a person who holds your API key spend your money?

<details>
<summary>Answer</summary>

The scheme is bearer-style. Unless extra restrictions are set, a valid string is all the server asks for, so the holder can do whatever the key allows.

</details>

2. Where in an HTTP request should the key go, and why not in the URL?

<details>
<summary>Answer</summary>

In the Authorization header, over https. URLs are logged, stored in history and shared, so a key placed there leaks easily.

</details>

3. A browser app calls the model API directly with the key in its script. What is wrong, and what is the fix?

<details>
<summary>Answer</summary>

Anyone can read the script and reuse the key. Put a backend of your own in between that holds the key and adds it to the outgoing requests.

</details>

4. One call returns 401 and another returns 403. What does each tell you to check first?

<details>
<summary>Answer</summary>

For 401, check the credential: it may be missing, malformed, expired or revoked. For 403, the credential is usually accepted but lacks permission or access; read the error body.

</details>

5. You find your key in a public repository. What are the first three actions, in order?

<details>
<summary>Answer</summary>

Revoke or delete the key. Create and deploy a replacement. Review usage for misuse. Cleaning the history is optional afterwards.

</details>

6. Give one argument for environment variables and one against them as the final storage place.

<details>
<summary>Answer</summary>

For: they are simple, kept out of code, and easy to vary per deployment. Against: they are visible to the process and its child processes and can reach dumps and logs, so production often fetches the key from a secrets manager.

</details>

7. Why issue one key per environment and per service?

<details>
<summary>Answer</summary>

A leak can be traced and disabled without breaking everything else, and usage from different places can be told apart.

</details>

8. How should a log line show which key was used?

<details>
<summary>Answer</summary>

By a label, a hash, or a masked tail, never the full value.

</details>
