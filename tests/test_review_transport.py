"""Exercise the actual wire format with no outbound connection."""

import json
import os
import unittest
from unittest.mock import patch

from spydell.review_transport import send


class ReviewTransportTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"EXAMPLE_API_KEY": "fixture-only"})
        env.start()
        self.addCleanup(env.stop)
        fake = patch("spydell.review_transport.http.client.HTTPSConnection")
        self.addCleanup(fake.stop)
        self.https = fake.start()
        self.conn = self.https.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.route = {
            "endpoint": "https://example.test/v1/chat/completions",
            "provider": "example.test",
            "recipient": "example.test",
            "api_key_env": "EXAMPLE_API_KEY",
            "model": "reviewer",
            "mode": "paid",
            "max_tokens": 200,
            "maximum": 100,
            "input_per_million": 1000,
            "output_per_million": 5000,
        }
        self.body = {"parts": [{"description": "проверка"}], "reasons": ["wave"]}
        self.result = {
            "model": "reviewer",
            "usage": {"prompt_tokens": 123, "completion_tokens": 10},
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": json.dumps(
                            {"status": "reviewed", "summary": "проверено"}
                        )
                    },
                }
            ],
        }

    def test_multiline_echo_cannot_hide_a_negative_verdict(self):
        self.body["parts"][0]["code"] = "begin()\nretry(A)\nend()"
        self.result["choices"][0]["message"]["content"] = json.dumps(
            {"status": "changes_requested", "summary": "Check retry(A) for duplicate."}
        )
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(
            send(self.route, self.body), {"status": "changes_requested", "amount": 2}
        )

    def test_exact_recipient_bound_and_no_redirects(self):
        for opts in (
            {"endpoint": "http://example.test/v1/chat/completions"},
            {"endpoint": "https://other.test/v1/chat/completions"},
            {"maximum": 1},
            {"output_per_million": 0},
            {"api_key_env": "OTHER"},
        ):
            self.assertEqual(
                send(self.route | opts, self.body)["status"], "unavailable"
            )
        self.https.assert_not_called()
        self.response.status = 302
        self.assertEqual(send(self.route, self.body)["status"], "unknown")
        self.https.assert_called_once_with("example.test", timeout=60)

    def test_amount_and_unverified_result(self):
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(
            send(self.route, self.body),
            {"status": "reviewed", "summary": "проверено", "amount": 2},
        )
        data = json.loads(self.conn.request.call_args.args[2])
        self.assertEqual(json.loads(data["messages"][1]["content"]), self.body)
        self.assertEqual(data["max_tokens"], 200)
        for override in ({"usage": {}}, {"model": "substitute"}):
            self.response.read.return_value = json.dumps(
                self.result | override
            ).encode()
            self.assertEqual(send(self.route, self.body)["status"], "unknown")
        for text in (
            "invalid json",
            json.dumps({"summary": "проверка", "status": "reviewed"}),
        ):
            self.result["choices"][0]["message"]["content"] = text
            self.response.read.return_value = json.dumps(self.result).encode()
            self.assertEqual(
                send(self.route, self.body), {"status": "partial", "amount": 2}
            )
        self.conn.request.side_effect = TimeoutError
        self.assertEqual(send(self.route, self.body)["status"], "unknown")
