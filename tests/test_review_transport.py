"""Exercise the actual wire format with no outbound connection."""

import json
import os
import unittest
from unittest.mock import patch
from uuid import UUID

from spydell import review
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

    def savant(self):
        route = self.route | {
            "endpoint": "https://opencode.ai/inference/go/openai/v1/responses",
            "provider": "opencode.ai",
            "recipient": "opencode.ai",
            "model": "subq-savant-1.4-free",
            "mode": "free",
            "maximum": 0,
            "input_per_million": 0,
            "output_per_million": 0,
        }
        result = {
            "model": route["model"],
            "usage": {"input_tokens": 110, "output_tokens": 17, "cost": 0},
            "status": "completed",
            "output": [
                {"type": "reasoning"},
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": json.dumps(
                        {"status": "changes_requested", "summary": "Missing checks."}
                    )}],
                },
            ],
        }
        return route, result

    def router_savant(self):
        return dict(self.route, provider="openrouter.ai", recipient="openrouter.ai",
                    endpoint="https://openrouter.ai/api/v1/chat/completions",
                    family="subquadratic", reviewer="savant", transport="https",
                    model="subquadratic/subq-savant-1.5", api_key_env="OPENROUTER_API_KEY",
                    input_per_million=50000, output_per_million=250000, maximum=1000)

    def test_openrouter_savant_pins_provider_and_charges_receipt(self):
        route = self.router_savant()
        review._route({"live": True}, route)
        self.result.update(model=route["model"], provider="Subquadratic")
        self.result["usage"]["cost"] = 0.0000071
        self.response.read.return_value = json.dumps(self.result).encode()
        with patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"):
            self.assertEqual(send(route, self.body), {
                "status": "reviewed", "amount": 8, "summary": "проверено",
            })
        request = json.loads(self.conn.request.call_args.args[2])
        self.assertEqual(request["provider"], {
            "only": ["subquadratic"], "allow_fallbacks": False,
            "max_price": {"prompt": 0.05, "completion": 0.25},
        })
        self.assertTrue(request["response_format"]["json_schema"]["strict"])
        self.assertTrue(request["reasoning"]["exclude"])

    @patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only")
    def test_router_checks_exact_tariff_before_rounding(self):
        route = self.router_savant()
        self.result.update(model=route["model"], provider="Subquadratic")
        # 123 input and 10 output tokens cost at most 8.65 micro-USD.
        for cost, expected in ((0, 0), (0.00000865, 9), (0.00000866, None)):
            with self.subTest(cost=cost):
                self.result["usage"]["cost"] = cost
                self.response.read.return_value = json.dumps(self.result).encode()
                reply = send(route, self.body)
                if expected is None:
                    self.assertEqual(reply, {"status": "unknown"})
                else:
                    self.assertEqual((reply["status"], reply["amount"]), ("reviewed", expected))

    def test_ambiguous_reply_does_not_confirm_review(self):
        choice = self.result["choices"][0]
        for changes in (
            {"choices": [choice, choice]},
            {"choices": [dict(choice, message=dict(choice["message"], refusal="No"))]},
            {"choices": [dict(choice, message={"content":
                '{"status":"partial","status":"reviewed","summary":"OK"}'})]},
        ):
            with self.subTest(changes=changes):
                self.response.read.return_value = json.dumps(self.result | changes).encode()
                self.assertEqual(send(self.route, self.body), {"status": "partial", "amount": 2})
        raw = json.dumps(self.result).replace('"prompt_tokens":', '"prompt_tokens": 1, "prompt_tokens":')
        self.response.read.return_value = raw.encode()
        self.assertEqual(send(self.route, self.body), {"status": "unknown"})

    def test_reject_unapproved_router_combinations_before_send(self):
        route = self.router_savant()
        for change in (dict(model="other/model"), dict(model="subq-savant-1.5"),
                       dict(endpoint="https://openrouter.ai/other/chat/completions"),
                       dict(family="other"), dict(api_key_env="EXAMPLE_API_KEY"),
                       dict(mode="free", maximum=0), dict(recipient="elsewhere"),
                       dict(provider="example.test", recipient="example.test",
                            endpoint=self.route["endpoint"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review._route({"live": True}, route | change)
        self.https.assert_not_called()

    def test_unverified_router_receipt_holds_reservation(self):
        route = self.router_savant()
        self.result.update(model=route["model"], provider="Subquadratic")
        usage = self.result["usage"]
        for change in ({"provider": "other", "usage": usage | {"cost": 0}},
                       {"usage": usage}, {"usage": usage | {"cost": -1}},
                       {"usage": usage | {"cost": 0.001}}, {"usage": usage | {"cost": True}}):
            self.response.read.return_value = json.dumps(self.result | change).encode()
            with self.subTest(change=change), patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"):
                self.assertEqual(send(route, self.body), {"status": "unknown"})

    def test_savant_sessions_and_verdict(self):
        route, result = self.savant()
        self.response.read.return_value = json.dumps(result).encode()
        ids = set()
        for _ in range(2):
            self.assertEqual(send(route, self.body), {
                "status": "changes_requested", "summary": "Missing checks.", "amount": 0,
            })
            method, path, body, headers = self.conn.request.call_args.args
            self.assertEqual((method, path), ("POST", "/inference/go/openai/v1/responses"))
            session = UUID(headers["x-opencode-session"])
            self.assertEqual(session.version, 4)
            ids.add(session)
            request = json.loads(body)
            self.assertFalse(request["store"])
            self.assertFalse(request["stream"])
            self.assertEqual(request["max_output_tokens"], 200)
            self.assertEqual(json.loads(request["input"][1]["content"]), self.body)
        self.assertEqual(len(ids), 2)

    def test_savant_only_pinned_free_route(self):
        route, _ = self.savant()
        for opts in (
            {"endpoint": route["endpoint"] + "?extra=1"},
            {"endpoint": "https://opencode.ai/v1/responses"},
            {"model": "subq-savant-latest"},
            {"mode": "paid"}, {"input_per_million": 1}, {"maximum": 1},
        ):
            self.assertEqual(send(route | opts, self.body)["status"], "unavailable")
        self.https.assert_not_called()

    def test_savant_requires_verified_usage_and_final_message(self):
        route, result = self.savant()
        for change in (
            {"model": "substitute"},
            {"usage": result["usage"] | {"cost": 1}},
            {"usage": {"input_tokens": 3, "output_tokens": 4}},
        ):
            self.response.read.return_value = json.dumps(result | change).encode()
            self.assertEqual(send(route, self.body), {"status": "unknown"})
        for change in (
            {"status": "incomplete"}, {"output": []},
            {"output": result["output"] + [{"type": "tool_call"}]},
        ):
            self.response.read.return_value = json.dumps(result | change).encode()
            self.assertEqual(send(route, self.body), {"status": "partial", "amount": 0})

    def test_free_route_with_positive_receipt_is_unknown(self):
        route = dict(self.route, mode="free", maximum=0, input_per_million=0, output_per_million=0)
        self.result["usage"]["cost"] = 0.1
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(route, self.body), {"status": "unknown"})

    def test_short_identifier_only_matches_a_whole_word(self):
        self.body["parts"][0]["code"] = "A"
        for text, expected in (("Plan incomplete.", "reviewed"), ("Check A.", "partial")):
            self.result["choices"][0]["message"]["content"] = json.dumps(
                {"status": "reviewed", "summary": text}
            )
            self.response.read.return_value = json.dumps(self.result).encode()
            self.assertEqual(send(self.route, self.body)["status"], expected)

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
        self.assertNotIn("x-opencode-session", self.conn.request.call_args.args[3])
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
