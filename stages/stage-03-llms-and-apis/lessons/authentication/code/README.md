# Authentication demo

Standard library only, no network, no real key. All keys are made up.

Run the tests:

    cd code
    python3 -m unittest -v

Real output (last lines):

```
----------------------------------------------------------------------
Ran 14 tests in 0.000s

OK
```

Run the demo:

    python3 auth_demo.py

Real output:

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

Files: auth_demo.py (load_key, build_headers, mask, redact, scan_for_keys, FakeServer, rotate, main) and test_auth_demo.py (14 tests).
