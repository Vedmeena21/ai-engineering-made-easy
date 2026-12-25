"""The example request and response files match the simulated service."""
import json
import pathlib
import unittest

from service import Service

HERE = pathlib.Path(__file__).parent


class ExampleFiles(unittest.TestCase):
    def test_response_matches_request(self):
        request = json.loads((HERE / "request.json").read_text())
        expected = json.loads((HERE / "response.json").read_text())
        reply = Service().create(request["prompt"], request["format"], request["max_chars"])
        self.assertEqual(reply, expected)


if __name__ == "__main__":
    unittest.main()
