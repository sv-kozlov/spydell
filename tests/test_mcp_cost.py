"""Offline controls for REQ22–24. No model or tokenizer download."""

import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import AsyncMock

from mcp.types import ListToolsResult, Tool

from evals.mcp_cost.experiment import ClientLog, report, schedule
from evals.mcp_cost.schemas import COMPACT, ORIGINAL, collect, compare, serialize


class Schemas(unittest.TestCase):
    def test_all_pages_in_wire_order(self):
        client = AsyncMock()
        tools = [Tool(name=name, inputSchema={"z": "я", "a": 1}, _meta={"x": "card"}) for name in ("b", "a")]
        client.list_tools.side_effect = [
            ListToolsResult(tools=tools[:1], nextCursor="next"),
            ListToolsResult(tools=tools[1:]),
        ]
        rows = asyncio.run(collect(client))
        self.assertEqual(client.list_tools.call_args.kwargs, {"cursor": "next"})
        self.assertEqual(
            serialize(rows),
            '[{"name":"b","inputSchema":{"z":"я","a":1},"_meta":{"x":"card"}},'
            '{"name":"a","inputSchema":{"z":"я","a":1},"_meta":{"x":"card"}}]',
        )

    def test_schema_boundary(self):
        for size, proof, expected in ((1940, "Q79", True), (1941, "Q79", False), (1940, "", False)):
            with self.subTest(size=size, proof=proof):
                report = self.measure(size, proof)
                self.assertEqual(report["within_limit"], expected)

    def measure(self, size, proof, change=lambda a, b: None):
        def snapshot(build, names):
            return {
                "build": build,
                "sdk": "1.30.0",
                "pydantic": "2.14.4",
                "tools": [{"name": n, "inputSchema": {}} for n in sorted(names)],
            }

        base, candidate = snapshot("dbc3cfc", ORIGINAL), snapshot("new", COMPACT)
        base["tools"][0]["description"] = ""
        base["tools"][0]["description"] = "x" * (19950 - len(serialize(base["tools"])))
        change(base, candidate)
        return compare(base, candidate, proof, lambda text: 4850 if len(text) == 19950 else size)

    def test_bad_reference_or_inventory_stops_comparison(self):
        for change in (
            lambda a, b: a["tools"][0].update(description="drift"),
            lambda a, b: b["tools"].append(b["tools"][0]),
            lambda a, b: b.update(sdk="other"),
        ):
            with self.assertRaises(ValueError):
                self.measure(1900, "Q79", change)


class Cost(unittest.TestCase):
    def setUp(self):
        self.plan = {
            "candidate": "new",
            "repeats": 1,
            "mode": "synthetic",
            "conditions": {
                "model": "m1",
                "client": "c1",
                "loading": "direct",
                "rights": "policy",
                "inputs": "example",
                "state": "seed",
                "context": "empty",
                "limits": "fixed",
                "failures": "scenario",
            },
        }
        self.results = []
        self.dialogue = []
        self.client = StringIO()
        self.log = ClientLog(self.client)
        for row in schedule(self.plan):
            self.results.append(
                dict(row, accepted=True, evidence="proof", mcp_calls=2, interventions=1, elapsed_ms=23)
            )
            total = 12500
            if row["variant"] == "candidate":
                total = 14000 if row["group"] == "acceptance" else 11500
            self.call(row["run"], total)

    def call(self, run, tokens, role="lead", phase="initial", outcome="ok", **extras):
        retry = extras.pop("retry_of", None)
        attempt = self.log.begin(run, role, phase, retry_of=retry)
        self.log.finish(attempt, outcome, tokens, 0, **extras)
        self.dialogue.append(
            {
                "id": attempt,
                "run": run,
                "role": role,
                "phase": phase,
                "outcome": outcome,
                "input": tokens,
                "output": 0,
                "retry_of": retry,
            }
        )

    def measure(self):
        return report(
            self.plan,
            self.results,
            self.dialogue,
            [json.loads(line) for line in self.client.getvalue().splitlines()],
        )

    def test_cost_aggregate(self):
        result = self.measure()
        self.assertTrue(result["lower"])
        self.assertEqual(result["total"]["candidate"]["tokens"], 97000)
        self.assertEqual(result["total"]["baseline"]["tokens"], 100000)
        self.assertEqual(result["total"]["candidate"]["accepted"], 8)
        self.assertEqual(result["groups"]["acceptance"]["delta"], 3000)
        self.assertEqual(len(result["tasks"]), 8)
        self.assertFalse(result["verified"])

    def test_cost_regression(self):
        run = self.results[1]["run"]
        self.call(run, 3000, outcome="interrupted", phase="followup", cached=2500)
        self.call(run, 6000, role="worker")
        result = self.measure()
        self.assertFalse(result["lower"])
        self.assertEqual(result["total"]["candidate"]["other_tokens"], 6000)
        self.assertEqual(result["total"]["candidate"]["tokens"], 100000)
        self.assertEqual(result["total"]["candidate"]["followup"], 3000)
        self.call(run, 1, retry_of=self.dialogue[-2]["id"])
        self.assertFalse(self.measure()["lower"])
        self.assertEqual(self.measure()["total"]["candidate"]["retries"], 1)

    def test_incomplete_pair(self):
        for mutation in (
            lambda: self.results.pop(),
            lambda: self.results[-1].update(accepted=False),
            lambda: self.results[-1].update(evidence=""),
            lambda: self.results[2].update(conditions={"client": "other"}),
            lambda: self.results.reverse(),
            lambda: self.plan.update(repeats=2),
            lambda: self.dialogue.pop(),
            lambda: self.dialogue.append(self.dialogue[-1]),
            lambda: self.dialogue[-1].update(output=1),
            lambda: self.dialogue[-1].update(role="worker"),
            lambda: self.log.begin(self.results[0]["run"], "lead", "initial"),
            lambda: self.call(self.results[0]["run"], 0),
        ):
            with self.subTest(mutation=mutation):
                self.setUp()
                mutation()
                with self.assertRaises(ValueError):
                    self.measure()

    def test_missing_expensive_attempt_despite_all_accepted(self):
        self.call(self.results[1]["run"], 9000, outcome="failed")
        self.dialogue.pop()
        with self.assertRaises(ValueError):
            self.measure()

    def test_duplicate_client_finish(self):
        self.client.write(self.client.getvalue().splitlines(True)[-1])
        with self.assertRaises(ValueError):
            self.measure()

    def test_order_and_repeat(self):
        rows = list(schedule(dict(self.plan, repeats=2)))
        self.assertEqual(len({r["run"] for r in rows}), 32)
        self.assertEqual([r["variant"] for r in rows[:4]], ["baseline", "candidate", "candidate", "baseline"])
        self.assertEqual(rows[16]["variant"], "candidate")

    def test_cli_separates_controls_from_evidence(self):
        def invoke(*args):
            result = subprocess.run(
                [sys.executable, "-m", "evals.mcp_cost", *args], check=False, capture_output=True, text=True
            )
            self.assertNotEqual(result.returncode, 0)
            return json.loads(result.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "plan.json").write_text(json.dumps(self.plan))
            (directory / "client.jsonl").write_text(self.client.getvalue())
            for name, rows in (("results", self.results), ("dialogue", self.dialogue)):
                (directory / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            control = invoke("report", directory, "--operations-proof", "ops")
            self.assertTrue(control["lower"])
            self.assertFalse(control["verified"])
            (directory / "dialogue.jsonl").unlink()
            missing = invoke("report", directory)
            self.assertFalse(missing["verified"])
            self.assertIn("dialogue.jsonl", missing["issue"])

    def test_usage_and_cache(self):
        run = self.results[1]["run"]
        self.call(run, 0, outcome="interrupted", zero_proof="receipt")
        attempt = self.log.begin(run, "lead", "followup")
        self.log.finish(attempt, "ok", 10, 4, cached=9, reasoning=3)
        self.dialogue.append(
            {
                "id": attempt,
                "run": run,
                "phase": "followup",
                "role": "lead",
                "outcome": "ok",
                "input": 10,
                "output": 4,
            }
        )
        self.assertEqual(self.measure()["total"]["candidate"]["tokens"], 97014)

    def test_trial_identity(self):
        run = self.results[0]["run"]
        for change in ({"mode": "observed"}, {"candidate": "b2"}):
            self.assertNotEqual(run, next(schedule({**self.plan, **change}))["run"])
