"""V16–21 and R27, with synthetic local inputs only."""

import argparse
import json
import multiprocessing
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import agents
from spydell import review as r
from spydell import review_budget as b
from spydell.core import SCHEMAS, Reader
from spydell.state import Project


def route(provider="p", family="Y", maximum=7, actual=3, result="reviewed"):
    return {
        "provider": provider,
        "recipient": provider,
        "model": "m",
        "family": family,
        "reviewer": "reviewer",
        "mode": "paid",
        "transport": "mock",
        "maximum": maximum,
        "result": result,
        "actual": actual,
    }


def client(home, args, barrier, queue):
    os.environ["HOME"] = str(home)
    barrier.wait(timeout=20)
    queue.put(r.run(args))


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        home = patch.dict(os.environ, HOME=str(self.base / "one"), XDG_CONFIG_HOME=str(self.base / "config"))
        home.start()
        self.addCleanup(home.stop)
        self.root = self.base / "project"
        self.root.mkdir()
        agents.save(self.root, "review", agents.choice("api"))
        self.paths = {"one": b.provision("demo", "one")}
        self.path = self.paths["one"]
        self.policy = {
            "project": "demo",
            "roots": [r.binding(self.root)],
            "enabled": True,
            "live": False,
            "purpose": "review",
            "revision": 0,
            "period": "p1",
            "start": 1,
            "end": 4102444800,
            "routes": [route()],
            "parts": {},
            "wave": "final",
            "wave_parts": ["a"],
            "limits": {"project": {"total": 10, "shares": {"one": 10}}},
        }
        self.request = {"project": "demo", "reasons": ["risk"], "parts": {}}
        self.add_part("a", "X")
        self.sent = []
        send = self.real_dispatch = r._send

        def mock_send(provider, payload):
            self.assertEqual(provider["transport"], "mock")
            self.sent.append((provider["provider"], payload))
            return send(provider, payload)

        mock = patch.object(r, "_send", side_effect=mock_send)
        self.dispatch = mock.start()
        self.addCleanup(mock.stop)

    def add_part(self, key, family):
        (self.root / key).write_text("Sensitive Person / private source")
        material = {
            "description": "Check retry for customer A",
            "code": "retry(A)",
            "spec": "Retry once",
        }
        self.request["parts"][key] = material
        self.policy["parts"][key] = {
            "enabled": True,
            "anonymous": True,
            "sufficient": True,
            "reasons": [],
            "sources": [key],
            "version": r.version(self.root, [key]),
            "authors": {"author": family},
            "providers": ["p", "q"],
            "modes": ["paid", "free"],
            "materials": sorted(r.FIELDS),
            "clean": r.clean(material),
            "allowed_reasons": sorted(r.REASONS),
        }

    def wave(self):
        self.request["reasons"] = ["wave"]
        self.policy["wave_parts"] = list(self.request["parts"])
        for key, material in self.request["parts"].items():
            material.update(integration="Join A and B", qa="Tests passed")
            material[self.policy["wave"]] = "Keep retries bounded"
            self.policy["parts"][key]["clean"] = r.clean(material)
        self.policy["bundles"] = [r.bundle(self.request["parts"])]

    def approve(self):
        self.policy["revision"] += 1
        for path in self.paths.values():
            b.approve(path, self.policy)

    def args(self, filename="request"):
        source = self.base / filename
        source.write_text(json.dumps(self.request))
        return {"root": self.root, "request": str(source)}

    def call(self, status="open", machine="one"):
        with patch.dict(os.environ, HOME=str(self.base / machine)):
            result = r.run(self.args())
        self.assertEqual(result["status"], status, result)
        return result

    def money(self, machine="one", scope="project"):
        with b.transaction(self.paths[machine]) as db:
            return b.available(db, "p1", scope)

    def test_minimal_materials_redaction_and_project_boundary(self):
        self.approve()
        report = self.call("reviewed")
        self.assertEqual(
            self.sent,
            [("p", {"reasons": ["risk"], "parts": [self.request["parts"]["a"]]})],
        )
        for token in ("Sensitive Person", "retry(A)", "customer A"):
            self.assertNotIn(token, json.dumps(report))
            self.assertNotIn(token.encode(), self.path.read_bytes())
        self.policy["parts"]["a"]["anonymous"] = False
        self.approve()
        self.call()
        self.policy["parts"]["a"]["anonymous"] = True
        self.policy["routes"][0]["recipient"] = "unlisted"
        self.approve()
        self.call()
        self.policy["routes"] = [route()]
        self.approve()
        for value in ("api_key=SECRET", "user@example.com", "A different question"):
            self.request["parts"]["a"]["description"] = value
            result = self.call()
            self.assertNotIn(value, json.dumps(result))
        self.request["parts"]["a"]["description"] = "Check retry for customer A"
        self.root = self.base / "other"
        self.root.mkdir()
        (self.root / "a").write_text("Sensitive Person / private source")
        self.call()
        self.assertEqual(len(self.sent), 1)

    def test_project_permission_change_exception_and_revoke(self):
        self.add_part("b", "X")
        part_a = self.request["parts"].pop("a")
        part_b = self.request["parts"].pop("b")
        self.policy["parts"]["a"]["materials"] = ["description"]
        self.policy["parts"]["b"]["providers"] = ["q"]
        self.approve()
        self.request["parts"]["a"] = part_a
        self.call()
        self.request["parts"] = {"b": part_b}
        for field in ("routes", "materials", "limits", "publish"):
            self.request[field] = True
            self.call()
            self.request.pop(field)
        self.call()
        self.policy["routes"].append(route("q"))
        self.approve()
        self.call("reviewed")
        self.assertEqual(self.money(), 7)
        self.policy["enabled"] = False
        self.approve()
        self.call()
        with self.assertRaises(b.Blocked):
            b.approve(self.path, self.policy)
        self.path.rename(self.base / "lost")
        self.call()
        self.assertFalse(self.path.exists())
        self.assertEqual(len(self.sent), 1)

    def test_family_and_mandatory_triggers(self):
        self.policy["routes"] = [
            dict(route("p", "X"), model="alias"),
            route("q", "Z", 2, 1),
        ]
        self.approve()
        self.request["reasons"] = []
        self.call("not_required")
        for reason in ("architecture", "contract", "data_loss", "risk", "dispute"):
            self.request["reasons"] = [reason]
            self.call("reviewed")
        self.assertEqual([p for p, _ in self.sent], ["q", "q", "q", "p", "q"])

    def test_limit_added_mid_period(self):
        self.approve()
        self.call("reviewed")
        self.policy["limits"]["change/a"] = {"total": 3, "shares": {"one": 3}}
        self.approve()
        self.assertEqual(self.money(scope="change/a"), 0)

    def test_prior_findings_survive_route_reordering(self):
        self.policy["routes"] = [route(result="changes_requested"), route("q")]
        self.approve()
        self.call("changes_requested")
        self.policy["routes"].reverse()
        self.approve()
        self.call("changes_requested")
        self.assertEqual(len(self.sent), 1)

    def test_wave_versions_reuse_and_feedback(self):
        self.policy["wave"] = "next"
        self.wave()
        self.approve()
        self.call("reviewed")
        self.policy["wave"] = "final"
        self.request["parts"]["a"].pop("next")
        self.wave()
        self.request["reasons"] += ["contract", "dispute"]
        self.approve()
        self.call("reviewed")
        self.assertTrue(self.call("reviewed")["attempts"][0]["reused"])
        (self.root / "a").write_text("Changed")
        self.call()
        self.policy["parts"]["a"]["version"] = r.version(self.root, ["a"])
        self.policy["routes"] = [
            route("p", "Y", 2, 1, "changes_requested"),
            route("q", "Z", 1, 1),
        ]
        self.approve()
        self.call("changes_requested")
        self.assertEqual(len(self.sent), 3)

    def test_fallback_limits_and_refusal_to_shop_for_approval(self):
        self.policy["routes"] = [
            route(result="unavailable"),
            route("q", "X"),
            route("q", "Z", 8),
            route("q", "Z", None),
            route("q", "Z", 7, 1, "partial"),
        ]
        self.request["reasons"] = ["contract"]
        self.approve()
        self.assertIn("partial", self.call()["gaps"])
        self.assertEqual([p for p, _ in self.sent], ["p", "q"])
        self.assertEqual(self.money(), 6)

    def test_unknown_delivery_stops_fallback_until_reconciled(self):
        self.policy["routes"] = [route(result="unknown", maximum=4), route("q", maximum=4)]
        self.approve()
        for _ in range(2):
            report = self.call()
            self.assertIn("pending_attempt", report["gaps"])
            self.assertEqual(self.money(), 6)
            self.assertEqual(len(self.sent), 1)
        attempt = report["attempts"][0]["id"]
        self.policy["routes"].reverse()
        self.approve()
        self.assertIn("pending_attempt", self.call()["gaps"])
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.money(), 6)
        b.settle(self.path, attempt, 0)
        self.call("reviewed")
        self.assertEqual([p for p, _ in self.sent], ["p", "q"])

    def test_internal_only_for_ordinary_wave(self):
        self.wave()
        self.policy["routes"] = []
        self.policy["internal"] = {
            "approved": True,
            "reviewer": "independent",
            "integration": True,
            "qa_passed": True,
            "wave": "final",
            "versions": {"a": self.policy["parts"]["a"]["version"]},
        }
        self.approve()
        result = self.call("internal")
        self.assertFalse(result["external"])
        for reason in ("risk", "dispute", "contract", "required"):
            self.policy["parts"]["a"]["reasons"] = [reason]
            self.approve()
            self.call()
        self.policy["parts"]["a"]["reasons"] = []
        self.policy["internal"]["reviewer"] = "author"
        self.approve()
        self.call()
        self.assertFalse(self.sent)

    def test_duplicate_request_keys_do_not_start_review(self):
        self.approve()
        args = self.args()
        path = Path(args["request"])
        path.write_text('{"reasons": [],' + path.read_text()[1:])
        result = r.run(args)
        self.assertEqual(result["status"], "open")
        self.assertFalse(self.sent)
        self.assertEqual(self.money(), 10)

    def test_wave_rejection_matches_both_paths(self):
        for wave in ("next", "final"):
            self.policy["wave"] = wave
            self.wave()
            self.policy["internal"] = dict(
                approved=True, reviewer="independent", integration=True, qa_passed=True,
                wave=wave, versions={"a": self.policy["parts"]["a"]["version"]})
            for field in ("qa", "integration", wave):
                for value in (None, " ", 1):
                    material = self.request["parts"]["a"].copy()
                    if value is None:
                        material.pop(field)
                    else:
                        material[field] = value
                    with self.subTest(wave=wave, field=field, value=value):
                        with self.assertRaisesRegex(r.Blocked, "^integration$"):
                            r._part(self.root, self.policy, "a", material, {"wave"})
                        with self.assertRaisesRegex(r.Blocked, "^integration$"):
                            r._internal(self.policy, {"a": material}, {"wave"}, self.root)
        self.assertFalse(self.sent)

    def test_internal_does_not_replace_missing_wave_inputs(self):
        self.wave()
        self.policy["routes"] = []
        self.policy["internal"] = dict(
            approved=True, reviewer="independent", integration=True, qa_passed=True,
            wave="final", versions={"a": self.policy["parts"]["a"]["version"]},
        )
        self.approve()
        material = self.request["parts"]["a"].copy()
        for field in ("qa", "integration", "final"):
            for value in (None, " ", 1):
                with self.subTest(field=field, value=value):
                    part = self.request["parts"]["a"] = material.copy()
                    if value is None:
                        part.pop(field)
                    else:
                        part[field] = value
                    self.assertIn("integration", self.call()["gaps"])
        self.request["parts"]["a"] = material
        self.call("internal")
        self.assertFalse(self.sent)

    def test_internal_waits_for_unsettled_wave(self):
        self.wave()
        self.policy["routes"] = [route(result="unknown")]
        self.approve()
        attempt = self.call()["attempts"][0]["id"]
        self.policy["routes"] = []
        self.policy["internal"] = dict(
            approved=True, reviewer="independent", integration=True, qa_passed=True,
            wave="final", versions={"a": self.policy["parts"]["a"]["version"]},
        )
        self.approve()
        self.assertIn("pending_attempt", self.call()["gaps"])
        b.settle(self.path, attempt, 0)
        self.call("internal")

    def test_withdraw_after_reservation_and_before_fallback(self):
        reserve = b.reserve

        def revoked(db, *args):
            reserve(db, *args)
            changed = dict(self.policy, enabled=False)
            db.execute("UPDATE owner SET policy=?", (json.dumps(changed),))

        self.approve()
        with patch.object(b, "reserve", revoked):
            self.call()
        self.assertEqual(self.money(), 10)
        self.assertFalse(self.sent)
        self.policy["routes"] = [route("q", "Z"), route()]
        self.approve()

        def fail(*args):
            self.policy["enabled"] = False
            self.approve()
            return {"status": "unavailable", "amount": 2}

        self.dispatch.side_effect = fail
        self.call()
        self.assertEqual(self.dispatch.call_count, 1)
        self.assertEqual(self.money(), 8)

    def processes(self, jobs):
        ctx = multiprocessing.get_context("spawn")
        barrier, queue = ctx.Barrier(len(jobs)), ctx.Queue()
        workers = [
            ctx.Process(target=client, args=(self.base / home, args, barrier, queue))
            for home, args in jobs
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=25)
            self.assertEqual(worker.exitcode, 0)
        return [queue.get(timeout=5) for _ in jobs]

    def test_two_processes_restart_and_settle_once(self):
        self.policy["routes"] = [route(result="unknown")]
        self.approve()
        a = self.args("first")
        self.request["reasons"] = ["dispute"]
        second = self.args("second")
        results = self.processes([("one", a), ("one", second)])
        attempts = [row for result in results for row in result["attempts"]]
        self.assertEqual(len(attempts), 1)
        self.assertEqual(self.money(), 3)
        for args in (a, second):
            r.run(args)
        self.assertFalse(self.sent)
        for _ in range(2):
            b.settle(self.path, attempts[0]["id"], 3)
            self.assertEqual(self.money(), 7)
        with self.assertRaises(b.Blocked):
            b.settle(self.path, attempts[0]["id"], 0)
        self.policy["routes"] = [route()]
        self.approve()
        for args in (a, second):
            r.run(args)
        self.assertEqual(len(self.sent), 1)

    def second_machine(self):
        with patch.dict(os.environ, HOME=str(self.base / "two")):
            self.paths["two"] = b.provision("demo", "two")
        self.policy["limits"]["project"]["shares"] = {"one": 6, "two": 4}

    def test_shares_and_interrupted_transfer(self):
        self.second_machine()
        shares = self.policy["limits"]["project"]["shares"]
        shares["two"] = 5
        with self.assertRaises(b.Blocked):
            self.approve()
        shares["two"] = 4
        self.policy["routes"] = [route(maximum=3)]
        self.approve()
        self.call("reviewed")
        self.request["reasons"] = ["contract"]
        self.policy["routes"] = [route(maximum=2, result="unknown")]
        self.approve()
        self.call()
        self.request["reasons"] = ["dispute"]
        self.call()
        self.call(machine="third")
        self.assertEqual(len(self.sent), 2)
        self.assertEqual((self.money(), self.money("two")), (1, 4))
        with self.assertRaises(b.Blocked):
            b.debit(self.path, "tx", "project", "two", 2)
        with self.assertRaises(OSError):
            b.credit(self.paths["two"], "tx", self.base / "offline")
        for _ in range(2):
            b.debit(self.path, "tx", "project", "two", 1)
        self.assertEqual((self.money(), self.money("two")), (0, 4))
        for _ in range(2):
            b.credit(self.paths["two"], "tx", self.path)
            self.approve()
            self.assertEqual((self.money(), self.money("two")), (0, 5))

    def test_parallel_limits_across_machines(self):
        self.second_machine()
        self.policy["limits"]["change/a"] = {"total": 3, "shares": {"one": 2, "two": 1}}
        self.policy["routes"] = [route(maximum=2, actual=2)]
        self.approve()
        results = self.processes([("one", self.args()), ("two", self.args())])
        self.assertEqual(sum(r["status"] == "reviewed" for r in results), 1)
        for key, balances in (("one", (4, 0)), ("two", (4, 1))):
            self.assertEqual((self.money(key), self.money(key, "change/a")), balances)

    def test_joint_author_and_material_restrictions(self):
        self.add_part("b", "Y")
        self.request["parts"]["b"] = {"description": "Caller B retries just once"}
        self.policy["parts"]["b"]["materials"] = [
            "description",
            "integration",
            "qa",
            "final",
        ]
        self.wave()
        self.request["reasons"].append("contract")
        self.policy["limits"]["change/b"] = {"total": 4, "shares": {"one": 4}}
        self.approve()
        self.assertEqual(self.call()["gaps"], ["b", "interaction"])
        self.policy["routes"].append(route("q", "Z", 4, 1))
        self.approve()
        self.call("reviewed")
        self.assertEqual([len(x["parts"]) for _, x in self.sent], [1, 2])
        self.assertNotIn("code", self.sent[-1][1]["parts"][1])
        self.assertEqual((self.money(), self.money(scope="change/b")), (6, 3))

    def test_two_clients_and_isolated_reader(self):
        self.approve()
        parser = argparse.ArgumentParser()
        r.configure(parser.add_subparsers())
        args = vars(parser.parse_args(["review", self.args()["request"]]))
        before = (self.root / "a").read_bytes()
        for _ in range(2):
            self.assertEqual(r.run(dict(args, root=self.root))["status"], "reviewed")
        self.assertEqual(len(self.sent), 1)
        reader = Reader(Project(self.root))
        self.assertEqual(set(SCHEMAS), {"ask", "execute", "init", "ids_export", "ids_compare", "config_check", "bundle_create", "transaction_recover", "move_preview", "move_apply", "test_query", "test_record", "test_run",
                                        "task_complete", "resources_preview", "resources_apply", "matrices_check",
                                        "matrices_compare", "journey_check", "design_audit"})
        with patch.object(b, "transaction", side_effect=AssertionError):
            for op, fields in [
                ("review", {}),
                ("execute", {"operation": "review", "change": "a"}),
            ]:
                with self.assertRaises(ValueError):
                    reader.call(op, fields)
            reader.call("ask", {"question": "review"})
        self.assertEqual((self.root / "a").read_bytes(), before)
        self.assertEqual(self.money(), 7)
        self.assertEqual(len(self.sent), 1)

    def test_scoped_extension_free_only_and_new_period(self):
        self.add_part("b", "Y")
        self.request["parts"].pop("a")
        self.policy["limits"]["change/b"] = {"total": 1, "shares": {"one": 1}}
        item = self.policy["parts"]["b"]
        item["materials"] = ["description"]
        item["providers"] = ["p"]
        self.policy["routes"] = [route("q", "Z", 2, 1)]
        self.approve()
        self.call()
        item["materials"] += ["spec", "code"]
        self.approve()
        self.call()
        item["providers"].append("q")
        self.approve()
        self.call()
        self.assertFalse(self.sent)
        self.policy["limits"]["change/b"] = {"total": 2, "shares": {"one": 2}}
        self.approve()
        self.call("reviewed")
        self.assertEqual(self.money(scope="change/b"), 1)
        self.request["reasons"] = ["dispute"]
        item["modes"] = ["free"]
        self.policy["routes"] = [
            dict(route("q", "Z", 0, 0), mode="free", result="unavailable"),
            route(),
        ]
        self.approve()
        self.call()
        self.assertEqual(self.money(), 9)
        self.assertEqual(len(self.sent), 2)
        self.policy["period"] = "reset"
        with self.assertRaises(b.Blocked):
            self.approve()

    def test_copied_account_expiry_and_stale_sources(self):
        self.approve()
        new = self.base / "copy" / ".spydell" / "review" / "demo" / "account.sqlite"
        new.parent.mkdir(mode=0o700, parents=True)
        new.write_bytes(self.path.read_bytes())
        new.chmod(0o600)
        self.call(machine="copy")
        with patch.object(r.time, "time", return_value=self.policy["end"]):
            self.call()
        original_send = self.dispatch.side_effect

        def change_during_send(*args):
            (self.root / "a").write_text("new version")
            return original_send(*args)

        self.dispatch.side_effect = change_during_send
        self.assertIn("version", self.call()["gaps"])
        self.assertEqual(self.money(), 7)
        self.assertEqual(len(self.sent), 1)

    def test_reject_incomplete_wave_and_unsafe_combination(self):
        self.add_part("b", "Y")
        self.wave()
        self.policy["bundles"] = []
        self.approve()
        self.call()
        self.request["parts"].pop("b")
        self.assertIn("wave_scope", self.call()["gaps"])
        self.assertFalse(self.sent)

    def test_savant_review_reserves_and_bills_once(self):
        self.policy.update(live=True, routes=[dict(
            provider="openrouter.ai", recipient="openrouter.ai", family="subquadratic",
            reviewer="savant", model="subquadratic/subq-savant-1.5", transport="https",
            endpoint="https://openrouter.ai/api/v1/chat/completions",
            mode="paid", api_key_env="OPENROUTER_API_KEY", maximum=1000,
            input_per_million=50000, output_per_million=250000, max_tokens=300,
        )])
        self.policy["limits"]["project"] = {"total": 1000, "shares": {"one": 1000}}
        self.policy["parts"]["a"].update(providers=["openrouter.ai"], sufficient=False)
        self.request["reasons"] = ["contract"]
        self.approve()
        self.dispatch.side_effect = self.real_dispatch
        reply = {
            "model": "subquadratic/subq-savant-1.5", "provider": "Subquadratic",
            "usage": {"cost": 0.0000071, "prompt_tokens": 123, "completion_tokens": 10},
            "choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps({"status": "reviewed", "summary": "Scope checked."})
            }}],
        }
        with patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"), patch(
            "spydell.review_transport.http.client.HTTPSConnection"
        ) as https, patch("spydell.review_transport.preflight", return_value="Subquadratic"), patch(
            "spydell.review_transport.account_access"
        ):
            response = https.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(reply).encode()
            result = self.call()
            self.assertIn("insufficient", result["gaps"])
            self.assertFalse(result["external"])
            self.assertEqual(result["attempts"][0]["summary"], "Scope checked.")
            self.assertTrue(self.call()["attempts"][0]["reused"])
            self.assertEqual(self.money(), 992)
            https.return_value.request.assert_called_once()

    def test_live_boundary_injected_transport(self):
        # Replace the import itself. No HTTPS, API key or provider.
        import sys
        from types import SimpleNamespace
        from unittest.mock import Mock

        def deliver(route, payload, *, before_post):
            before_post()
            return {"status": "reviewed", "amount": 1, "summary": "Mock conclusion"}

        fake = Mock(side_effect=deliver)
        self.policy["live"] = True
        self.policy["routes"][0]["transport"] = "https"
        self.approve()
        with patch.dict(
            sys.modules, {"spydell.review_transport": SimpleNamespace(send=fake)}
        ):
            self.dispatch.side_effect = self.real_dispatch
            report = self.call("reviewed")
            self.assertTrue(report["external"])
            self.assertEqual(report["attempts"][0]["summary"], "Mock conclusion")
            self.assertNotIn("summary", self.call("reviewed")["attempts"][0])
            self.assertEqual(fake.call_count, 1)
            self.assertNotIn(b"Mock conclusion", self.path.read_bytes())

    def test_stdio_cannot_send_or_reserve(self):
        import asyncio
        import importlib.util
        import subprocess
        import sys

        if importlib.util.find_spec("mcp") is None:
            self.skipTest("MCP SDK")
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        self.approve()
        before = self.path.read_bytes()
        args = ["-m", "spydell", "--root", str(self.root)]
        rejected = subprocess.run(
            [sys.executable, *args, "check", "review", "--change", "a"],
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertNotEqual(rejected.returncode, 0)

        async def verify():
            params = StdioServerParameters(
                command=sys.executable,
                args=[*args, "mcp"],
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            async with (
                stdio_client(params) as (read, write),
                ClientSession(read, write) as client,
            ):
                await client.initialize()
                self.assertEqual(
                    {tool.name for tool in (await client.list_tools()).tools},
                    {"ask", "execute", "show_interview", "test_run"},
                )
                info = await client.call_tool("ask", {"question": "review"})
                self.assertFalse(info.isError)
                blocked = await client.call_tool(
                    "execute", {"operation": "review", "arguments": {"change": "a"}}
                )
                self.assertTrue(blocked.isError)
                self.assertEqual(json.loads(blocked.content[0].text)["code"], "unknown_operation")

        asyncio.run(verify())
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(len(self.sent), 0)

    def test_unknown_family_and_case_variants(self):
        self.policy["routes"] = [route("p", "x"), route("q", "UNKNOWN")]
        self.request["reasons"] = ["data_loss"]
        self.approve()
        self.call()
        self.policy["parts"]["a"]["authors"]["author"] = "Unknown"
        self.policy["routes"] = [route()]
        self.approve()
        self.call()
        self.policy["parts"]["a"]["authors"] = {"Reviewer": "Z"}
        self.approve()
        self.call()
        self.assertFalse(self.sent)

    def test_legacy_route_needs_explicit_api_choice(self):
        self.approve()
        agents.save(self.root, "review", agents.choice("browser"))
        result = self.call()
        self.assertIn({"reason": "client"}, result["issues"])
        self.assertFalse(result["attempts"])
        self.assertFalse(self.sent)
        self.assertEqual(self.money(), 10)
        agents.save(self.root, "review", agents.choice("api"))
        self.call("reviewed")

    def test_manual_offline_review_example(self):
        import subprocess
        import sys

        root = Path(__file__).resolve().parents[1]
        guide = (root / "docs/review.md").read_text()
        code = guide.split("```python\n", 1)[1].split("```", 1)[0]
        proc = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        first, again = map(json.loads, proc.stdout.splitlines())
        self.assertEqual(first["status"], "reviewed")
        self.assertTrue(again["attempts"][0]["reused"])

    def test_manual_probe_setup_without_dispatch(self):
        from spydell import review_diagnostics as diagnostics

        guide = (Path(__file__).resolve().parents[1] / "docs/review.md").read_text()
        route = json.loads(guide.split("```json\n", 1)[1].split("```", 1)[0])
        draft = diagnostics.probe_draft(self.root, "probe", route)
        code = guide.split("## Синтетическая проверка")[1].split("```python\n")[1].split("```")[0]
        agents._path(self.root, "review").unlink()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, EMPTY=str(self.root)):
            from contextlib import chdir
            with chdir(tmp):
                Path("draft.json").write_text(json.dumps({"draft": draft}))
                exec(code, {})
            with patch.object(diagnostics, "inspect_route", return_value={}) as inspect:
                report = diagnostics.diagnose(dict(request="doctor", root=self.root, project="probe",
                                                   route=route["id"]))
                inspect.assert_called_once()
            self.assertNotIn("error", report)
            self.assertEqual(report["review"], "available")

    def test_unanswered_review_choice_stops_before_read_and_reserve(self):
        self.approve()
        agents._path(self.root, "review").unlink()
        args = self.args()
        with patch("pathlib.Path.open", side_effect=AssertionError("request read")):
            result = r.run(args)
        self.assertIn("review_choice_required", result["gaps"])
        self.assertEqual(result["status"], "open")
        self.assertFalse(self.sent)
        self.assertEqual(self.money(), 10)
        agents.save(self.root, "review", agents.choice("api"))
        self.call("reviewed")

    def test_review_choice_removed_before_send(self):
        self.approve()
        reserve = b.reserve
        def forget(db, *args):
            reserve(db, *args)
            agents._path(self.root, "review").unlink()
        with patch.object(b, "reserve", forget):
            result = self.call()
        self.assertIn("review_choice_required", result["gaps"])
        self.assertFalse(self.sent)
        self.assertEqual(self.money(), 10)

    def test_review_choice_removed_during_delivery(self):
        self.approve()
        def send(*args):
            agents._path(self.root, "review").unlink()
            return self.real_dispatch(*args)
        self.dispatch.side_effect = send
        result = self.call()
        self.assertIn("review_choice_required", result["gaps"])
        self.assertEqual(self.money(), 7)

    def operator_route(self, **fields):
        agents.save(self.root, "review", agents.choice("browser"))
        item = self.policy["parts"]["a"]
        item["routes"] = ["via-agent"]
        configured = dict(route(), transport="operator", id="via-agent",
                          client="browser", model="studio/model", upstream="studio",
                          via=["relay"])
        configured.update(fields)
        self.policy.update(live=True, routes=[configured])
        self.approve()
        return configured

    def test_operator_confirmed_external_review_in_any_client(self):
        from unittest.mock import Mock
        self.operator_route()
        self.assertIn({"reason": "operator_required"}, self.call()["issues"])
        self.assertEqual(self.money(), 10)

        def confirm(proof, materials):
            self.assertEqual(self.money(), 3)
            self.assertEqual(proof["versions"]["a"], self.policy["parts"]["a"]["version"])
            self.assertEqual((proof["provider"], proof["upstream"], proof["via"]),
                             ("p", "studio", ["relay"]))
            self.assertEqual(materials["parts"], [self.request["parts"]["a"]])
            return dict(confirmation=proof, amount=3, status="reviewed", summary="Evidence OK")

        exchange = Mock(side_effect=confirm)
        for reused in (False, True):
            report = r.operator_review(self.root, self.request, "via-agent", exchange)
            self.assertTrue(report["external"], report)
            self.assertEqual(report["attempts"][0].get("reused", False), reused)
        exchange.assert_called_once()
        self.assertEqual(self.money(), 7)
        self.assertNotIn(b"Evidence OK", self.path.read_bytes())

    def test_operator_wrong_receipt_blocks_retry_and_charge_release(self):
        self.operator_route()
        def wrong(proof, payload):
            proof["model"] = "elsewhere"
            return dict(confirmation=proof, amount=1, status="reviewed", summary="Looks good")
        result = r.operator_review(self.root, self.request, "via-agent", wrong)
        self.assertIn("pending_attempt", result["gaps"])
        self.assertFalse(result["external"])
        self.assertEqual(self.money(), 3)
        result = r.operator_review(self.root, self.request, "via-agent", lambda *_: self.fail())
        self.assertTrue(result["attempts"][0]["reused"])

    def test_hidden_provider_needs_explicit_trust_and_no_strict_guarantees(self):
        from unittest.mock import Mock
        route = self.operator_route(upstream=None)
        exchange = Mock(side_effect=lambda proof, _: dict(confirmation=proof, amount=0,
                        status="reviewed", summary="Checks confirmed"))
        item = self.policy["parts"]["a"]
        for trust, constraints in ((False, {}), (True, {"zero_retention": True}),
                                   (True, {"upstream": "fixed"}), (True, {"routes": []})):
            route["trust_gateway"] = trust
            self.policy["parts"]["a"] = item | constraints
            self.approve()
            self.assertFalse(r.operator_review(self.root, self.request, "via-agent", exchange)["external"])
        exchange.assert_not_called()
        self.policy["parts"]["a"] = item
        self.approve()
        self.assertTrue(r.operator_review(self.root, self.request, "via-agent", exchange)["external"])

    def test_gateway_does_not_change_family(self):
        self.request["reasons"] = ["contract"]
        self.policy["parts"]["a"]["authors"] = {"author": "subq-savant"}
        self.operator_route(model="subquadratic/subq-savant-1.5", family="subquadratic")
        report = r.operator_review(self.root, self.request, "via-agent", lambda *_: self.fail())
        self.assertIn({"reason": "family", "part": "a"}, report["issues"])
        self.assertEqual(self.money(), 10)

    def test_operator_policy_cannot_persist_literal_key(self):
        for field in ("api_key", "api_key_env", "Authorization", "headers"):
            self.policy["routes"] = [dict(route(), **{field: "fixture-only"})]
            with self.assertRaises(b.Blocked):
                self.approve()
        self.assertNotIn(b"fixture-only", self.path.read_bytes())

    def gateway_route(self):
        item = self.policy["parts"]["a"]
        item.update(providers=["openrouter.ai"], routes=["broker"])
        self.policy.update(live=True, routes=[dict(
            provider="openrouter.ai", recipient="openrouter.ai", family="subquadratic",
            reviewer="expert", model="subquadratic/subq-savant-1.5", transport="https",
            id="broker", client="api", protocol="chat_completions", upstream="subquadratic",
            endpoint="https://openrouter.ai/api/v1/chat/completions",
            mode="paid", api_key_env="OPENROUTER_API_KEY", maximum=1000,
            input_per_million=50000, output_per_million=250000, max_tokens=300)])
        self.policy["limits"]["project"] = {"total": 1000, "shares": {"one": 1000}}
        self.approve()
        self.dispatch.side_effect = self.real_dispatch

    def test_gateway_preflight_keeps_reservation_then_records_http_failure(self):
        self.gateway_route()
        states = []

        def observe(*args):
            with b.transaction(self.path) as db:
                states.append(db.execute("SELECT state FROM attempts").fetchone()[0])

        with patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"), patch(
            "spydell.review_transport.preflight", return_value="Subquadratic"
        ), patch("spydell.review_transport.account_access", side_effect=observe), patch(
            "spydell.review_transport.connect"
        ) as connect:
            conn = connect.return_value
            conn.request.side_effect = observe
            conn.getresponse.return_value.status = 429
            report = self.call()
            self.assertEqual(states, ["reserved", "sent"])
            attempt = report["attempts"][0]
            self.assertEqual((attempt["status"], attempt["reason"]), ("unknown", "http_429"))
            self.assertIn("pending_attempt", self.call()["gaps"])
            conn.request.assert_called_once()
            self.assertEqual(self.money(), 0)
            self.assertNotIn("fixture-only", json.dumps(report))

    def test_operator_result_after_owner_disables_review_does_not_close(self):
        from spydell import agents
        self.operator_route()

        def respond(proof, materials):
            agents.save(self.root, "review", agents.choice("off"))
            return dict(confirmation=proof, status="reviewed", summary="Confirmed.", amount=3)

        result = r.operator_review(self.root, self.request, "via-agent", respond)
        self.assertFalse(result["external"])
        self.assertIn("review_disabled", result["gaps"])
        self.assertEqual(self.money(), 7)

    def test_authorization_failure_does_not_spend_or_send(self):
        self.gateway_route()
        with patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"), patch(
            "spydell.review_transport.preflight", return_value="Subquadratic"
        ), patch("spydell.review_transport.account_access",
                 side_effect=b.Blocked("authorization_denied")), patch(
            "spydell.review_transport.connect"
        ) as connect:
            attempt = self.call()["attempts"][0]
            connect.assert_not_called()
        self.assertEqual(attempt["reason"], "authorization_denied")
        self.assertEqual(self.money(), 1000)
        with b.transaction(self.path) as db:
            self.assertEqual(b.entry(db, attempt["id"]), ("cancelled", 0))

    def test_source_change_during_catalogue_check_prevents_post(self):
        self.gateway_route()
        def edit(*args):
            (self.root / "a").write_text("New version")
        with patch.dict(os.environ, OPENROUTER_API_KEY="fixture-only"), patch(
            "spydell.review_transport.preflight", return_value="Subquadratic"
        ), patch("spydell.review_transport.account_access", side_effect=edit), patch(
            "spydell.review_transport.connect"
        ) as connect:
            attempt = self.call()["attempts"][0]
            connect.return_value.request.assert_not_called()
        self.assertEqual(attempt["reason"], "version")
        self.assertEqual(self.money(), 1000)

    def test_isolated_probe_no_project_content_or_implicit_grant(self):
        from spydell.review_diagnostics import probe_draft
        self.gateway_route()
        route_spec = self.policy["routes"][0].copy()
        del route_spec["maximum"]
        draft = probe_draft(self.root, "demo", route_spec, machine="one")
        self.assertFalse(draft["enabled"])
        self.assertEqual(draft["routes"][0]["maximum"], 10000)
        self.assertEqual(probe_draft(self.root, "demo", route_spec | {"maximum": 50})
                         ["routes"][0]["maximum"], 50)
        self.assertEqual(probe_draft(self.root, "demo", route_spec | {
            "mode": "free", "input_per_million": 0, "output_per_million": 0})
            ["routes"][0]["maximum"], 0)
        with self.assertRaises(ValueError):
            probe_draft(self.root, "demo", route_spec | {"api_key": "do-not-store"})
        args = dict(root=self.root, request="test", project="demo", route="broker")
        self.assertIn("probe_not_approved", r.run(args)["gaps"])
        draft.update(enabled=True, revision=2, period="p1", start=1, end=4102444800)
        b.approve(self.path, draft)
        self.assertIn("probe_not_approved", r.run(args | {"route": "other"})["gaps"])
        self.assertIn("probe_not_approved", self.call()["gaps"])

        def send_probe(route, payload, *, before_post):
            before_post()
            self.assertEqual(payload["parts"], [r.PROBE])
            return dict(status="reviewed", amount=8, summary="Matches.")
        self.dispatch.side_effect = send_probe
        with patch.object(r, "version", side_effect=AssertionError("read project source")):
            result = r.run(args)
            self.assertTrue(result["probe"])
            self.assertTrue(result["generation"])
            self.assertFalse(result["external"])
            self.assertTrue(r.run(args)["attempts"][0]["reused"])
        self.assertEqual(self.dispatch.call_count, 1)

    def test_go_subscription_does_not_grant_balance_fallback(self):
        item = self.policy["parts"]["a"]
        item.update(modes=["subscription"], routes=["go"])
        candidate = dict(route(), id="go", mode="subscription", allow_balance=True)
        with self.assertRaisesRegex(b.Blocked, "price"):
            r._eligible(item, candidate, {"risk"})
        item["modes"].append("paid")
        r._eligible(item, candidate, {"risk"})
