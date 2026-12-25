import unittest

import auth_demo as a

KEY = "sk-demo-A1b2C3d4E5f6G7h8I9j0K1l2"


class TestAuth(unittest.TestCase):
    def test_load_key_ok(self):
        self.assertEqual(a.load_key({"DEMO_API_KEY": KEY}), KEY)

    def test_load_key_missing(self):
        with self.assertRaises(RuntimeError):
            a.load_key({})

    def test_load_key_blank(self):
        with self.assertRaises(RuntimeError):
            a.load_key({"DEMO_API_KEY": "   "})

    def test_headers(self):
        self.assertEqual(a.build_headers(KEY)["Authorization"], "Bearer " + KEY)

    def test_mask(self):
        m = a.mask(KEY)
        self.assertNotIn(KEY, m)
        self.assertTrue(m.endswith(KEY[-4:]))
        self.assertEqual(m, "..." + KEY[-4:])

    def test_mask_short(self):
        self.assertEqual(a.mask("abc"), "****")
        self.assertEqual(a.mask("abcdefghijklm"), "****")

    def test_redact(self):
        out = a.redact("token=" + KEY + " end", KEY)
        self.assertNotIn(KEY, out)
        self.assertIn(a.mask(KEY), out)

    def test_scan_finds_and_ignores(self):
        text = f"a {KEY} b sk-demo-short c sk-other-{'x' * 24}"
        self.assertEqual(a.scan_for_keys(text), [KEY])

    def test_server_401_and_403_and_200(self):
        s = a.FakeServer()
        k = s.issue({"read"})
        self.assertEqual(s.handle({}, "read"), 401)
        self.assertEqual(s.handle(a.build_headers("sk-demo-" + "z" * 24), "read"), 401)
        self.assertEqual(s.handle(a.build_headers(k), "write"), 403)
        self.assertEqual(s.handle(a.build_headers(k), "read"), 200)

    def test_revoked_is_401(self):
        s = a.FakeServer()
        k = s.issue({"read"})
        s.revoke(k)
        self.assertEqual(s.handle(a.build_headers(k), "read"), 401)

    def test_rotate_overlap_then_revoke(self):
        s = a.FakeServer()
        old = s.issue({"read", "write"})
        during = []

        def check(nk):
            during.append((s.handle(a.build_headers(old), "read"),
                           s.handle(a.build_headers(nk), "write")))
            return True

        new = a.rotate(s, old, check)
        self.assertEqual(during[0], (200, 200))
        self.assertNotEqual(old, new)
        self.assertEqual(s.handle(a.build_headers(old), "read"), 401)
        self.assertEqual(s.handle(a.build_headers(new), "write"), 200)

    def test_rotate_failed_check_keeps_old_key(self):
        s = a.FakeServer()
        old = s.issue({"read"})
        issued = []

        def check(nk):
            issued.append(nk)
            return False

        self.assertEqual(a.rotate(s, old, check), old)
        self.assertEqual(s.handle(a.build_headers(old), "read"), 200)
        self.assertEqual(s.handle(a.build_headers(issued[0]), "read"), 401)

    def test_redact_empty_key(self):
        self.assertEqual(a.redact("abc", ""), "abc")

    def test_issued_keys_match_scan_pattern(self):
        s = a.FakeServer()
        for _ in range(20):
            k = s.issue({"read"})
            self.assertEqual(a.scan_for_keys(k), [k])


if __name__ == "__main__":
    unittest.main()
