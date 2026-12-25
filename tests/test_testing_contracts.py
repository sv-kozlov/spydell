"""Contract results as seen in local status and replayed from Git."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

from spydell.testing import portable, store
from spydell.testing.evidence import summarize
from tests import test_testing_collections as http
from tests.test_testing import digest
from tests.test_testing_evidence import EvidenceProject


def verdict(condition):
    return "passed" if condition else "failed"


class Contracts(EvidenceProject):
    def setUp(self):
        super().setUp()
        self.direct["steps"].append(self.reopen)
        self.binding = self.catalog["bindings"]["retry.flow"]
        api = {
            "consumer": "web",
            "provider": "api",
            "contract": "delays",
            "collection": "native.py",
            "data": "data.json",
            "environment_template": "lab.json",
        }
        for path in ("native.py", "data.json", "lab.json"):
            (self.root / path).write_text("{}")
        self.catalog["rules"]["records/retry"].update(
            api, surfaces=["public_api"], risk="ordinary"
        )
        self.binding.update(
            api, method="api_collection", runner="native", test="delays.read"
        )
        self.pin()
        self.doc["versions"]["delays"] = "v1"
        self.flow.update(
            method="api_collection",
            adapter="native",
            test="delays.read",
            channel="api",
            participants={"web": "w18", "api": "a9"},
            contract={"id": "delays", "version": "v1", "operation": "delays.read"},
            real=True,
            substitutes=[],
            provider_state="private: empty store",
            effect={
                "shape": "passed",
                "semantic": "passed",
                "readback": "passed",
                "negative_control": "passed",
            },
        )

    def pin(self):
        self.save()
        self.plan["pins"] = store.load(self.project, self.change, preview=True)["pins"]
        (self.accept / "testing.yaml").write_text(yaml.safe_dump(self.plan))
        self.state = store.load(self.project, self.change)
        self.doc["revision"] = self.state["revision"]

    def outcome(self):
        run = {
            "doc": self.doc,
            "digest": digest(self.doc),
            "trusted": True,
            "sources": ["lab"],
        }
        return summarize(self.state, [run], "build-18")["obligations"][1]

    def test_eval_negative_control(self):
        self.assertEqual(self.outcome()["status"], "passed")
        self.flow["effect"]["negative_control"] = "failed"
        result = self.outcome()
        self.assertEqual(
            (result["status"], result["reason"]), ("failed", "weak_collection")
        )

    def test_api_existing(self):
        for key, value in (
            ("participants", {"web": "w17", "api": "a9"}),
            ("participants", {"web": "w18", "api": "a8"}),
            ("participants", {"stub": "w18", "api": "a9"}),
            ("contract", dict(self.flow["contract"], operation="delays.create")),
            ("contract", dict(self.flow["contract"], version="v0")),
            ("contract", dict(self.flow["contract"], id="payments")),
            ("real", False),
            ("substitutes", [{"role": "provider", "kind": "stub"}]),
            ("substitutes", None),
            ("provider_state", " "),
            ("channel", "event"),
        ):
            with self.subTest(key=key, value=value):
                original = self.flow[key]
                self.flow[key] = value
                self.assertEqual(self.outcome()["status"], "missing")
                self.flow[key] = original
        self.assertEqual(self.outcome()["status"], "passed")
        self.doc["versions"].pop("delays")
        self.assertEqual(self.outcome()["status"], "missing")

    def test_eval_semantic_mismatch(self):
        self.flow["effect"].update(semantic="failed", readback="failed")
        result = self.outcome()
        self.assertEqual(
            (result["status"], result["reason"]), ("failed", "semantic_mismatch")
        )
        self.assertEqual(result["effect"]["shape"], "passed")
        self.assertEqual(result["effect"]["readback"], "failed")
        for key in list(self.flow["effect"]):
            with self.subTest(key=key):
                self.flow["effect"] = dict.fromkeys(self.flow["effect"], "passed")
                self.flow["effect"][key] = "unknown"
                self.assertEqual(self.outcome()["status"], "missing")

    def test_retest_failed_effect_despite_reported_success(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.flow["effect"]["semantic"] = "failed"
        self.record()
        row = self.query("status", build="build-18")["obligations"][1]
        self.assertEqual(
            (row["reported"], row["reason"]), ("passed", "semantic_mismatch")
        )
        self.plan["checks"]["test_retry_e2e"]["owner"] = "api"
        self.pin()
        result = self.query(
            "retest",
            from_build="build-18",
            build="build-19",
            owner="api",
            defect="units",
            run_id="lab-42",
            attempt_id="a1",
        )
        self.assertNotEqual(result["from_revision"], result["revision"])
        self.assertEqual(result["status"], "open")
        self.assertIn("test_retry_e2e", [r["check_id"] for r in result["repeat"]])

    def publish(self):
        self.record()
        selection = [
            {
                "check_id": a["check_id"],
                "environment": a["environment"],
                "stage": a["stage"],
                "run_id": self.doc["run_id"],
                "attempt_id": a["attempt_id"],
                "reason": "acceptance",
            }
            for a in self.doc["attempts"]
        ]
        args = {
            "change": self.change,
            "operation": "publish",
            "build": "build-18",
            "revision": self.state["revision"],
            "selection": json.dumps(selection),
        }
        preview = self.reader.call("test_query", args)
        self.reader.call("test_record", dict(args, expected=preview["expected"]))
        self.assertNotIn("private:", (self.accept / "results.json").read_text())
        return portable.read(self.project, self.change)

    def test_api_publication(self):
        self.flow["effect"]["details"] = "private: payload"
        result = self.publish()
        self.assertTrue(result["complete"])
        self.assertEqual(result["obligations"][1]["effect"]["readback"], "passed")

    def test_api_published_failure(self):
        self.flow["effect"]["readback"] = "failed"
        result = self.publish()
        self.assertFalse(result["complete"])
        self.assertEqual(result["obligations"][1]["reason"], "wrong_effect")

    def test_eval_real_boundary(self):
        consumer = Path(__file__).parent / "api-collections/events/consumer.py"
        self.binding.update(channel="event", test="delays.append")
        (self.root / "native.py").write_bytes(Path(__file__).read_bytes())
        self.pin()
        self.flow.update(channel="event", test="delays.append")
        self.flow["contract"]["operation"] = "delays.append"
        self.doc["versions"].update(
            web=digest(consumer.read_text()), api=digest(Path(__file__).read_text())
        )
        self.flow["participants"] = {
            key: self.doc["versions"][key] for key in ("web", "api")
        }
        self.assertEqual(self.outcome()["status"], "missing")

        def deliver(batch):
            result = subprocess.run(
                [sys.executable, "-B", consumer, self.root / "ledger.sqlite"],
                input=json.dumps(batch),
                check=False,
                text=True,
                capture_output=True,
                timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        first = {"seq": 1, "delay_ms": 30000}
        second = {"seq": 2, "delay_ms": 20}
        early = deliver([second])
        accepted = deliver([first])
        retry = deliver([first, second])
        balance = deliver([])
        self.flow.update(
            observed=json.dumps([early, accepted, retry, balance]),
            proof="artifact:ledger/restart",
            effect={
                "shape": verdict(type(balance["total_ms"]) is int),
                "semantic": verdict(accepted["total_ms"] == 30000),
                "readback": verdict(balance["total_ms"] == 30020),
                "delivery": verdict(accepted["receipts"] == ["accepted"]),
                "order": verdict(
                    early == {"receipts": ["out_of_order"], "total_ms": 0}
                ),
                "repeat": verdict(
                    retry == {"receipts": ["duplicate", "accepted"], "total_ms": 30020}
                ),
                "negative_control": verdict(early["receipts"] == ["out_of_order"]),
            },
        )
        self.assertEqual(self.outcome()["status"], "passed")
        for key in ("delivery", "order", "repeat"):
            with self.subTest(key=key):
                self.flow["effect"][key] = "failed"
                self.assertEqual(self.outcome()["status"], "failed")
                self.flow["effect"][key] = "passed"
        self.assertTrue(self.publish()["complete"])

    def test_api_published_substitutes(self):
        self.flow["substitutes"] = [
            {"role": "provider", "kind": "stub", "basis": "private: trace"},
        ]
        self.assertEqual(
            self.publish()["obligations"][1]["reason"], "missing_real_pair"
        )
        packet = json.loads((self.accept / "results.json").read_text())
        recorded = packet["runs"][0]["doc"]["attempts"][0]
        self.assertEqual(
            recorded["substitutes"], [{"role": "provider", "kind": "stub"}]
        )

    def test_collection_without_named_test(self):
        del self.binding["test"]
        self.pin()
        self.flow["test"] = None
        self.flow["case_revision"] = None
        self.flow["contract"]["operation"] = self.flow["check_id"]
        self.assertTrue(self.publish()["complete"])

    def integration(self, method, real):
        self.catalog["rules"]["records/retry"].update(
            surfaces=["integration"],
            participants=["web", "api"],
            real=real,
        )
        self.binding.clear()
        self.binding.update(method=method, runner="native", test="delays.read")
        self.pin()
        self.flow["method"] = method
        for key in ("effect", "contract", "provider_state"):
            self.flow.pop(key, None)

    def test_real_integration_needs_the_planned_pair(self):
        for method, real in (
            ("integration", True),
            ("real_integration", "Check service build"),
        ):
            self.integration(method, real)
            self.assertEqual(self.outcome()["status"], "passed")
            for key, value in (
                ("participants", None),
                ("participants", {"web": "w18", "db": "a9"}),
                ("participants", {"web": "w18", "api": "a8"}),
                ("real", False),
                ("substitutes", [{"role": "provider", "kind": "mock"}]),
            ):
                with self.subTest(method=method, key=key, value=value):
                    previous = self.flow[key]
                    self.flow[key] = value
                    self.assertEqual(self.outcome()["status"], "missing")
                    self.flow[key] = previous
        self.assertTrue(self.publish()["complete"])

    @unittest.skipUnless(http.NEWMAN, "set NEWMAN to the Newman executable")
    def test_control_from_newman_report(self):
        client = http.ApiCollections()
        self.addCleanup(client.doCleanups)
        url = client.start_server("--wrong-units")
        collection = json.loads(http.COLLECTION.read_text())
        self.doc["versions"].update(web="v1", api="v1")
        self.flow["participants"] = {"web": "v1", "api": "v1"}
        for weak in (False, True):
            with self.subTest(weak=weak):
                if weak:
                    read = next(
                        item for item in collection["item"] if item["name"] == "read"
                    )
                    script = read["event"][0]["script"]["exec"]
                    script[:] = [line for line in script if "read.effect" not in line]
                for field, asset in (
                    ("collection", http.COLLECTION),
                    ("data", http.DATA),
                    ("environment_template", http.ENVIRONMENT),
                ):
                    self.binding[field] = asset.name
                    self.catalog["rules"]["records/retry"][field] = asset.name
                    (self.root / asset.name).write_bytes(asset.read_bytes())
                file = self.root / http.COLLECTION.name
                file.write_text(json.dumps(collection))
                self.pin()
                run = client.run_collection(
                    url, "-n", "1", expected=0 if weak else 1, collection=file
                )
                entry = run["executions"][3]
                (record,) = json.loads(bytes(entry["response"]["stream"]["data"]))
                self.assertEqual(record["delay_ms"], 30)
                self.flow.update(
                    status="failed" if run["failures"] else "passed",
                    observed="read delay_ms=30, expected 30000",
                    effect={
                        "shape": verdict(type(record["delay_ms"]) is int),
                        "semantic": verdict(record["delay_ms"] == 30000),
                        "readback": verdict(
                            record == {"key": "sample-a", "delay_ms": 30000}
                        ),
                        "negative_control": verdict(
                            [f["error"]["test"] for f in run["failures"]]
                            == ["read.effect"]
                        ),
                    },
                )
                result = self.outcome()
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["effect"]["shape"], "passed")
                self.assertEqual(
                    result["reason"], "weak_collection" if weak else "semantic_mismatch"
                )

    def test_api_cannot_report_one_participant_twice(self):
        self.catalog["rules"]["records/retry"]["provider"] = "web"
        self.binding["provider"] = "web"
        self.pin()
        self.flow["participants"] = {"web": "w18"}
        self.assertEqual(self.outcome()["status"], "missing")

    def test_failed_effect_survives_selection(self):
        self.flow["effect"]["semantic"] = "failed"
        self.record()
        self.doc["run_id"] = "second"
        self.flow["effect"]["semantic"] = "passed"
        self.publish()
        report = self.query("report", build="build-18")
        self.assertFalse(report["publication_outdated"])
        self.assertEqual(
            [a["status"] for a in report["obligations"][1]["attempts"]],
            ["failed", "passed"],
        )
