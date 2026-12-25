"""Authentication demo: keys, headers, masking, leak scanning, rotation.

Standard library only. No network. No real key. Every key here is made up.
"""

import re
import secrets

KEY_PREFIX = "sk-demo-"
KEY_PATTERN = re.compile(r"sk-demo-[A-Za-z0-9]{24}")


# 1. Load the key from the environment, never from the source code.
def load_key(env, name="DEMO_API_KEY"):
    key = env.get(name)
    # A missing or blank key is an error. Never fall back to a default.
    if key is None or not key.strip():
        raise RuntimeError(
            f"{name} is not set. Set it outside the source code."
        )
    return key.strip()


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


# 4. Find strings that look like keys, for example before a commit.
def scan_for_keys(text):
    return KEY_PATTERN.findall(text)


# 5. A fake server that checks keys and scopes.
class FakeServer:
    def __init__(self):
        # key -> {"scopes": set, "revoked": bool}
        self.keys = {}

    def issue(self, scopes, key=None):
        if key is None:
            key = KEY_PREFIX + secrets.token_urlsafe(24).replace("-", "a").replace("_", "b")[:24]
        self.keys[key] = {"scopes": set(scopes), "revoked": False}
        return key

    def revoke(self, key):
        if key in self.keys:
            self.keys[key]["revoked"] = True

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


# 6. Rotate: issue a new key, check it, and only then revoke the old one.
def rotate(server, old_key, check):
    new_key = server.issue(server.keys[old_key]["scopes"])
    # Both keys work during the check, so running clients do not break.
    if not check(new_key):
        server.revoke(new_key)
        return old_key
    server.revoke(old_key)
    return new_key


# 7. Demo with only fake keys, always masked in the output.
def main():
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


if __name__ == "__main__":
    main()
