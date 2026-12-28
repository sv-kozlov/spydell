"""Exercise the actual wire format with no outbound connection."""

import json
import os
import ssl
import unittest
from unittest.mock import patch
from uuid import UUID

from spydell import review
from spydell.review_transport import send


class ReviewTransportTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"EXAMPLE_API_KEY": "fixture-only", "OPENCODE_GO_API_KEY": "fixture-only"})
        env.start()
        self.addCleanup(env.stop)
        fake = patch("spydell.review_transport.http.client.HTTPSConnection")
        self.addCleanup(fake.stop)
        self.https = fake.start()
        self.go_auth = self.enterContext(patch("spydell.review_transport.go_access"))
        self.auth = self.enterContext(patch("spydell.review_transport.account_access"))
        self.catalog = self.enterContext(patch("spydell.review_catalog.catalog"))
        self.catalog.side_effect = lambda host, model=None: (
            {"id": model, "endpoints": [
                {"model_id": model, "tag": "subquadratic", "provider_name": "Subquadratic",
                 "status": 0, "pricing": {"prompt": "0.00000005", "completion": "0.00000025"}}]}
            if model else [{"id": "subq-savant-1.4-free", "family": "subq-savant",
                            "api": {"responses": {"base_url": "https://opencode.ai/inference/go/openai/v1"}},
                            "cost": {"text": {"input": {"price": 0}, "output": {"price": 0}}}}])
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
            "id": "go", "client": "custom", "protocol": "responses", "transport": "https",
            "api_key_env": "OPENCODE_GO_API_KEY", "trust_gateway": True, "third_party": True,
            "family": "subquadratic",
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
                    self.assertEqual(reply, {"status": "unknown", "reason": "invalid_cost"})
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
        self.assertEqual(send(self.route, self.body), {"status": "unknown", "reason": "invalid_response"})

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
                self.assertEqual(send(route, self.body), {"status": "unknown", "reason": "provider_mismatch" if "provider" in change else "invalid_cost"})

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

    def test_go_requires_listed_model_and_matching_tariff(self):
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
            self.assertEqual(send(route, self.body), {"status": "unknown", "reason": "model_mismatch" if "model" in change else "invalid_usage"})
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
        self.assertEqual(send(route, self.body), {"status": "unknown", "reason": "invalid_usage"})

    def test_short_identifier_only_matches_a_whole_word(self):
        self.body["parts"][0]["code"] = "A"
        for text, expected in (("Plan incomplete.", "reviewed"), ("Check A.", "partial")):
            self.result["choices"][0]["message"]["content"] = json.dumps(
                {"status": "reviewed", "summary": text}
            )
            self.response.read.return_value = json.dumps(self.result).encode()
            self.assertEqual(send(self.route, self.body)["status"], expected)

    def test_punctuation_line_does_not_hide_findings(self):
        for punctuation, summary in (
            (")", "Check the condition (Q77)."),
            ("}", "Check the closing brace } in the result."),
            (";", "Checks are missing; review them."),
            (");", "Check the closing characters ); in the result."),
            ("---", "The separator --- needs checking."),
            (". .", "The marker . . needs checking."),
        ):
            with self.subTest(punctuation=punctuation):
                self.body["parts"][0]["code"] = "begin()\n" + punctuation + "\nend()"
                self.result["choices"][0]["message"]["content"] = json.dumps(
                    {"status": "changes_requested", "summary": summary}
                )
                self.response.read.return_value = json.dumps(self.result).encode()
                self.assertEqual(send(self.route, self.body), {
                    "status": "changes_requested", "amount": 2, "summary": summary,
                })

    def test_identifiers_and_nonpunctuation_symbols_still_block_echo(self):
        for fragment in ("_", "__", "17", "R2", "😀", "∑", "=="):
            with self.subTest(fragment=fragment):
                self.body["parts"][0]["code"] = fragment
                self.result["choices"][0]["message"]["content"] = json.dumps(
                    {"status": "changes_requested", "summary": f"Check {fragment} carefully."}
                )
                self.response.read.return_value = json.dumps(self.result).encode()
                self.assertEqual(send(self.route, self.body), {
                    "status": "changes_requested", "amount": 2,
                })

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
        self.https.assert_called_once()
        context = self.https.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)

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


    @patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only")
    def test_configured_router_model_and_zero_retention(self):
        route = dict(self.router_savant(), id="myroute", client="myclient",
                     model="other/reviewer:free", family="independent", upstream="other",
                     protocol="chat_completions", zero_retention=True,
                     maximum=0, input_per_million=0, output_per_million=0, mode="free")
        self.catalog.side_effect = None
        self.catalog.return_value = {"id": route["model"], "endpoints": [
            {"model_id": route["model"], "status": 0, "tag": "other", "provider_name": "Other",
             "pricing": {"prompt": "0", "completion": "0"}}]}
        self.result.update(provider="Other", model=route["model"])
        self.result["usage"]["cost"] = 0
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(route, self.body)["status"], "reviewed")
        data = json.loads(self.conn.request.call_args.args[2])
        self.assertTrue(data["provider"]["zdr"])
        self.assertEqual(data["provider"]["only"], ["other"])
        self.assertFalse(data["provider"]["allow_fallbacks"])
        self.conn.reset_mock()
        for change in (dict(protocol="responses"), dict(allow_fallbacks=True),
                       dict(upstream="unknown"), dict(model="other/gone:free"),
                       dict(api_key_env="BAD"), dict(mode="paid", maximum=999)):
            self.assertEqual(send(route | change, self.body)["status"], "unavailable")
        self.conn.request.assert_not_called()

    def test_configured_generic_model_slash_and_provider(self):
        self.route.update(model="studio/demo.v2", protocol="chat_completions", upstream="lab",
                          id="studio", client="other", transport="https")
        self.result.update(model=self.route["model"], provider="Lab")
        self.result["usage"]["cost"] = 0.0000001
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(self.route, self.body)["status"], "reviewed")
        self.assertEqual(json.loads(self.conn.request.call_args.args[2])["model"], self.route["model"])

    @patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only")
    def test_failures_never_imply_zero_charge_after_post(self):
        go, _ = self.savant()
        for route in (self.router_savant(), go):
            for status in (401, 403, 429):
                self.response.status = status
                self.assertEqual(send(route, self.body), {"status": "unknown", "reason": f"http_{status}"})
        self.response.status = 200
        self.response.read.return_value = b"invalid"
        self.assertEqual(send(self.router_savant(), self.body), {"status": "unknown", "reason": "invalid_response"})
        self.conn.getresponse.side_effect = TimeoutError("fixture-only")
        self.assertEqual(send(self.router_savant(), self.body), {"status": "unknown", "reason": "timeout"})

    @patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only")
    def test_router_changed_model_or_truncated_verdict(self):
        route = self.router_savant()
        self.result["provider"] = "Subquadratic"
        self.result["usage"]["cost"] = 0
        self.result["choices"][0]["finish_reason"] = "length"
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(route, self.body), {"status": "unknown", "reason": "model_mismatch"})
        self.result["model"] = route["model"]
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(route, self.body), {"status": "partial", "amount": 0})

    def test_go_paid_chat_and_catalog_exclusions(self):
        go, _ = self.savant()
        go.update(model="other", family="other", mode="subscription", metered=True, balance_disabled=True,
                  input_per_million=100000, output_per_million=500000, maximum=1000,
                  protocol="chat_completions", endpoint="https://opencode.ai/inference/go/openai/v1/chat/completions")
        self.catalog.side_effect = None
        self.catalog.return_value = []
        self.assertEqual(send(go, self.body)["status"], "unavailable")
        self.catalog.return_value = [{"id": "other", "family": "other", "cost": {
            "text": {"input": {"price": "0.1"}, "output": {"price": "0.5"}}},
            "api": {"chat-completions": {"base_url": "https://opencode.ai/inference/go/openai/v1"}}}]
        for change in (dict(metered=False), dict(output_per_million=499999), dict(third_party=False)):
            self.assertEqual(send(go | change, self.body)["status"], "unavailable")
        self.conn.request.assert_not_called()
        self.result["model"] = "other"
        usage = self.result["usage"]
        usage.update(cost=0, opencode={"billing_source": "go", "allowance": 0.00001, "list_cost": 0.00001})
        self.response.read.return_value = json.dumps(self.result).encode()
        result = send(go, self.body)
        self.assertEqual((result["amount"], result["balance_charge"]), (10, 0))
        self.go_auth.assert_called_once()
        usage.update(prompt_tokens=124, completion_tokens=256,
                     opencode={"billing_source": "go", "allowance": 0.0002808, "list_cost": 0.0001404})
        self.response.read.return_value = json.dumps(self.result).encode()
        double = go | {"max_tokens": 4096, "maximum": 10000, "allowance_factor": 2}
        self.assertEqual(send(double, self.body)["amount"], 281)
        self.assertEqual(send(double | {"allowance_factor": 1}, self.body)["status"], "unknown")
        self.assertEqual(send(double | {"maximum": 3000}, self.body)["status"], "unavailable")
        usage.update(prompt_tokens=123, completion_tokens=10)
        del usage["opencode"]["allowance"]
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(go, self.body)["status"], "unknown")
        usage.update(cost=0.00001, opencode={"billing_source": "balance"})
        self.response.read.return_value = json.dumps(self.result).encode()
        self.assertEqual(send(go, self.body)["status"], "unknown")
        self.assertEqual(send(go | {"balance_disabled": False, "allow_balance": True},
                              self.body)["balance_charge"], 10)
        self.assertIn("x-opencode-session", self.conn.request.call_args.args[3])


    @patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only")
    def test_invalid_key_or_revocation_prevents_post(self):
        from spydell.review_budget import Blocked
        self.auth.side_effect = Blocked("authorization_denied")
        self.assertEqual(send(self.router_savant(), self.body), {
            "status": "unavailable", "amount": 0, "reason": "authorization_denied"})
        self.auth.side_effect = None
        def revoked():
            raise Blocked("policy_changed")
        self.assertEqual(send(self.router_savant(), self.body, before_post=revoked)["amount"], 0)
        self.conn.request.assert_not_called()


class RouteContracts(unittest.TestCase):
    def test_external_model_names_only(self):
        from spydell.review_routes import model_id
        for model in ("subquadratic/subq-savant-1.5", "team/model-2:free", "other/model"):
            self.assertEqual(model_id(model), model)
            with self.assertRaises(ValueError):
                review.name(model)
        for model in ("", "a//b", "/a", "x/", "a/b/c", "x/../y", "x..y", "x%2Fa",
                      "a/b?key", "x/y#x", "x/y\n", "openrouter/auto", "t/m:auto", "x\\y"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                model_id(model)

    def test_tls_rejects_missing_explicit_bundle(self):
        from spydell.review_catalog import connection
        with patch.dict(os.environ, SSL_CERT_FILE="/missing-spydell-tls-file"):
            with self.assertRaises(OSError):
                connection("example.test")

    def test_public_diagnostics_never_send_keys_or_generate(self):
        from spydell.review_catalog import catalog
        with patch("spydell.review_catalog.connection") as factory:
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"data":[]}'
            self.assertEqual(catalog("openrouter.ai"), [])
            connection.request.assert_called_once_with("GET", "/api/v1/models")
            with self.assertRaises(ValueError):
                catalog("other.test")
            factory.assert_called_once()

    def test_authentication_and_account_visibility_separate_from_generation(self):
        from spydell.review_catalog import inspect_route
        route = dict(provider="openrouter.ai", recipient="openrouter.ai",
                     endpoint="https://openrouter.ai/api/v1/chat/completions",
                     model="subquadratic/subq-savant-1.5", family="subquadratic",
                     api_key_env="OPENROUTER_API_KEY", mode="paid", max_tokens=500,
                     maximum=1000, input_per_million=50000, output_per_million=250000)
        with patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"), patch(
            "spydell.review_catalog.preflight"
        ), patch("spydell.review_catalog.connection") as factory:
            self.assertIsNone(inspect_route(route)["authorized"])
            factory.assert_not_called()
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = 401
            result = inspect_route(route, auth=True)
            self.assertFalse(result["authorized"])
            self.assertNotIn("fixture-only", json.dumps(result))
            response.status = 200
            response.read.side_effect = [b'{"data":{}}', b'{"data":[]}']
            result = inspect_route(route, auth=True)
            self.assertTrue(result["authorized"])
            self.assertFalse(result["account_access"])
            self.assertIsNone(result["generation"])
            self.assertTrue(all(call.args[0] == "GET" for call in connection.request.call_args_list))

    def test_go_access_fails_closed_on_missing_subscription_or_limit(self):
        from spydell.review_catalog import go_access
        meters = {period: {"status": "ok", "percent": 50} for period in ("rolling", "weekly", "monthly")}
        with patch("spydell.review_catalog._get", return_value=meters) as lookup:
            go_access("fixture-only")
            lookup.assert_called_once_with("opencode.ai", "/inference/go/v1/usage", "fixture-only")
            meters["weekly"]["percent"] = 100
            with self.assertRaises(ValueError):
                go_access("fixture-only")
            lookup.side_effect = review.Blocked("authorization_denied")
            with self.assertRaises(review.Blocked):
                go_access("fixture-only")
