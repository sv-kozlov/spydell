import ast
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from spydell.experience.replay import compare, fingerprint

ROOT = Path(__file__).resolve().parents[1]


class ReplayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "sample"
        self.folder.mkdir()
        original = ROOT / "evals/experience/ev14-a1"
        self.plan = json.loads((original / "plan.json").read_text())
        self.rows = [
            json.loads(x) for x in (original / "results.jsonl").read_text().splitlines()
        ]

    def replay(self, rows=None, rebind=True):
        if self.plan:
            (self.folder / "plan.json").write_text(json.dumps(self.plan))
        if rebind and self.plan and "schema" in self.plan:
            for r in self.rows:
                r["plan_digest"] = fingerprint(self.plan)
        (self.folder / "results.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in (self.rows if rows is None else rows))
        )
        return compare(self.root, "sample")

    def test_policies(self):
        first = self.replay()
        second = compare(ROOT, "evals/experience/ev14-sessions")
        self.assertEqual(first["completed"], 6)
        self.assertTrue(first["groups"][0]["decision"]["saving_condition"])
        self.assertAlmostEqual(
            first["groups"][0]["decision"]["median_reduction_pct"], 6.363636, 5
        )
        self.assertFalse(second["groups"][0]["decision"]["saving_condition"])
        self.assertIsNone(first["recommendation"])
        self.plan["method"]["rule"] = "changed"
        self.assertIsNone(self.replay()["groups"][0]["decision"])
        del self.plan["scope"]
        self.assertIn("unknown_method", self.replay()["issues"])

    def test_threshold(self):
        for amount, expected in [(99, False), (95, True)]:
            for row in self.rows:
                v = 100 if row["arm"] == "base" else amount
                row["runs"][0]["usage"]["input_tokens"] = v - 1
                row["ledger"][1]["input"] = v - 1
            self.assertEqual(
                self.replay()["groups"][0]["decision"]["saving_condition"], expected
            )
        self.rows[1]["checks"]["required"] = False
        group = self.replay()["groups"][0]
        self.assertIsNone(group["decision"])
        self.assertEqual(group["rejected"], 1)

    def test_no_plan(self):
        self.plan = None
        (self.folder / "manifest.json").write_text(
            '{"starts":{"handoff":1},"trees":{}}'
        )
        (self.folder / "handoff-1-base.json").write_text(json.dumps(self.rows[0]))
        r = self.replay([])
        self.assertEqual(r["observed_tokens"], 100)
        self.assertIsNone(r["expected"])
        self.assertEqual(r["issues"], ["no_plan"])

    def test_substitution(self):
        self.rows[0]["ledger"][1]["id"] = "other"
        r = self.replay()
        self.assertIsNone(r["groups"][0]["decision"])
        self.assertIn("ledger_mismatch", r["pairs"][0]["base"]["issues"])
        self.rows[0]["ledger"] = self.rows[1]["ledger"]
        self.assertIn(
            "duplicate_call", self.replay()["pairs"][0]["candidate"]["issues"]
        )

    def test_crossed(self):
        self.plan["plan"] = self.plan["plan"][:2]
        self.plan["plan"][1].update(case="B", repeat=1)
        a, b, c, d = self.rows[:4]
        for r in (c, d):
            r.update(case="B", repeat=1)
        r = self.replay([a, c])
        self.assertEqual((r["complete_pairs"], r["missing"]), (0, 2))
        self.assertEqual(self.replay([a, c, b])["complete_pairs"], 1)
        full = self.replay([a, b, c, d])
        self.assertEqual(full["complete_pairs"], 2)
        self.assertEqual(full["pairs"], self.replay([c, d, b, a, a])["pairs"])
        self.assertEqual(self.replay([a, dict(c, pair=a["pair"])])["complete_pairs"], 0)
        self.assertEqual(
            self.replay([a, b, c, d, dict(c, build="other")])["complete_pairs"], 1
        )

    def test_scope_and_versions(self):
        for k in ("selection", "inputs", "case", "build", "profile", "plan_digest"):
            rows = deepcopy(self.rows)
            rows[1][k] = "wrong"
            r = self.replay(rows, rebind=False)
            self.assertEqual(r["complete_pairs"], 2)
            self.assertIn(k + "_mismatch", r["pairs"][0]["candidate"]["issues"])
            self.assertIsNone(r["groups"][0]["decision"])

    def test_profiles(self):
        first = deepcopy(self.plan["plan"])
        for n in range(4):
            self.plan["plan"].extend(
                dict(p, id=str(n) + p["id"], profile=str(n)) for p in first
            )
        r = self.replay()
        self.assertEqual((r["expected"], r["completed"], r["missing"]), (30, 6, 24))
        for entry in self.plan["plan"][:3]:
            entry["continuation"] = "if_scope"
        self.assertIn("condition_unknown", self.replay()["pairs"][0]["base"]["issues"])
        self.rows[0]["checks"]["scope"] = True
        self.assertIn(
            "continuation_mismatch", self.replay()["pairs"][0]["base"]["issues"]
        )

    def test_timing_and_partial(self):
        self.rows[0]["timing"] = {
            "elapsed_ms": 100,
            "observer_ms": 12,
            "included": True,
        }
        self.rows[1]["timing"] = {
            "elapsed_ms": 80,
            "observer_ms": 20,
            "included": False,
        }
        self.assertEqual(self.replay()["pairs"][0]["delta_ms"], 0)
        with (self.folder / "results.jsonl").open("a") as out:
            out.write('{"case":')
        r = compare(self.root, "sample")
        self.assertIsNone(r["groups"][0]["decision"])
        self.assertIn("partial_tail", r["issues"])
        self.rows[1]["runs"][0]["exit"] = 1
        self.assertEqual(self.replay()["complete_pairs"], 2)
        self.rows[1].pop("ledger")
        self.assertIn(
            "missing_ledger", self.replay()["pairs"][0]["candidate"]["issues"]
        )

    def test_sessions(self):
        src = ast.parse((ROOT / "evals/compare_sessions.py").read_text())
        policy = next(
            ast.literal_eval(s.value)
            for s in src.body
            if isinstance(s, ast.Assign)
            and getattr(s.targets[0], "id", None) == "POLICY"
        )
        self.plan = {
            "model": "M",
            "timeout": 10,
            "policy": policy,
            "skills": {"baseline": "old", "candidate": "new"},
            "code": "v",
            "cases": {"A": ["question", "answer"]},
            "launcher": "cli",
            "plan": [["A", 1, v] for v in ("baseline", "candidate")],
        }
        self.rows = [
            {"case": "A", "repeat": 1, "variant": v, "turns": r["runs"]}
            for (_, _, v), r in zip(self.plan["plan"], self.rows)
        ]
        r = self.replay()
        self.assertEqual(r["complete_pairs"], 1)
        self.assertEqual(r["method"], "sessions-A")
        self.assertIsNone(r["groups"][0]["decision"])
        self.plan["plan"].append(["A", 1, "baseline"])
        self.assertEqual(self.replay()["mode"], "descriptive")

    def test_no_decision_when_profile_missing(self):
        self.plan["plan"].append(
            dict(self.plan["plan"][0], id="extra", profile="other")
        )
        r = self.replay()
        self.assertIsNone(r["groups"][0]["decision"])
        self.assertIn("incomplete_plan", r["issues"])

    def test_method_type_and_observed_context(self):
        for k in ("model", "environment", "proof"):
            with self.subTest(field=k):
                rows = deepcopy(self.rows)
                rows[0][k] = " " if k == "proof" else "unexpected"
                self.assertIsNone(self.replay(rows)["groups"][0]["decision"])
        self.plan["method"]["version"] = True
        self.assertIn("unknown_method", self.replay()["issues"])

    def test_inconsistent_totals_and_partial_usage(self):
        call = self.rows[0]["ledger"][1]
        call["input"] -= 1
        call["output"] += 1
        self.assertIsNone(self.replay()["groups"][0]["decision"])
        self.rows[0]["runs"].append({"exit": 1})
        r = self.replay()
        self.assertEqual(r["unknown_usage"], 1)

    def test_scheduled_series(self):
        from spydell.experience.cli import run

        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        state = Path(private.name)
        opts = {
            "max_files": 10,
            "max_bytes": 100000,
            "max_ms": 5000,
            "full": False,
            "state": state,
            "files": [],
            "series": ["sample"],
            "trigger": "schedule",
        }
        expected = self.replay()
        r = run(self.root, "sync", **opts)
        self.assertEqual(next(iter(r["comparisons"].values())), expected)
        self.assertEqual(run(self.root, "sync", **opts)["metrics"]["read_bytes"], 0)
        self.replay(self.rows[:-1])
        r = run(self.root, "sync", **opts)
        self.assertEqual(next(iter(r["comparisons"].values()))["missing"], 1)
        self.assertTrue(r["changed"])
        self.assertFalse(run(self.root, "sync", **opts)["changed"])
        self.assertNotIn("synthetic-check", next(state.glob("*.json")).read_text())

    def scheduled(self, **params):
        from spydell.experience.cli import run

        if not hasattr(self, "state"):
            private = tempfile.TemporaryDirectory()
            self.addCleanup(private.cleanup)
            self.state = Path(private.name)
        opts = {
            "max_files": 10,
            "max_bytes": 100000,
            "max_ms": 5000,
            "full": False,
            "state": self.state,
            "files": [],
            "series": ["sample"],
            "trigger": "schedule",
            "interval": 5,
        }
        return run(self.root, "sync", **(opts | params))

    def test_schedule_detects_replaced_plan(self):
        self.replay()
        self.scheduled()
        initial = deepcopy(self.plan)
        self.plan["model"] = "replaced"
        self.replay()
        for full in (False, True):
            r = next(iter(self.scheduled(full=full)["comparisons"].values()))
            self.assertIsNone(r["groups"][0]["decision"])
            self.assertIn("plan_changed", r["issues"])
        self.plan = initial
        self.replay()
        self.assertEqual(self.scheduled()["assessment"], "observed")

    def test_version_and_run_conflicts(self):
        for target, change in (
            ("row", {"schema": "future/v10"}),
            ("run", {"case": "X"}),
            ("run", {"selection": "subset"}),
            ("run", {"pair": "other"}),
        ):
            with self.subTest(change=change):
                rows = deepcopy(self.rows)
                (rows[0] if target == "row" else rows[0]["runs"][0]).update(change)
                self.assertIsNone(self.replay(rows)["groups"][0]["decision"])

    def test_short_series_and_quality_issues(self):
        self.rows[0]["checks"]["required"] = False
        self.assertIn("quality_failed", self.replay()["issues"])
        self.rows[0]["checks"]["required"] = True
        self.plan["plan"] = self.plan["plan"][:1]
        r = self.replay(self.rows[:2])
        self.assertEqual(r["assessment"], "partial")
        self.assertIn("insufficient_repeats", r["issues"])

    def test_temporary_read_error_does_not_poison_cache(self):
        from unittest.mock import patch

        self.replay()
        with patch("spydell.experience.sync.time.time", return_value=10) as clock:
            with patch("spydell.experience.sources.read", side_effect=OSError):
                failed = self.scheduled()
                self.assertIn("unavailable", {p["code"] for p in failed["exceptions"]})
            self.assertEqual(self.scheduled()["metrics"]["scanned"], 0)
            clock.return_value = 16
            retried = self.scheduled()
            self.assertEqual(retried["assessment"], "observed")
            self.assertEqual(retried["metrics"]["scanned"], 2)

    def test_series_delivery_does_not_repeat_work(self):
        self.replay()
        self.scheduled()
        self.replay(list(reversed(self.rows)) + self.rows)
        self.assertFalse(self.scheduled()["changed"])

    def test_series_identity_and_unplanned_comparison(self):
        self.rows[0]["series"] = "other"
        self.assertIsNone(self.replay()["groups"][0]["decision"])
        del self.rows[0]["series"]
        self.rows[0]["ledger"][1]["method_digest"] = "different"
        self.assertIsNone(self.replay()["groups"][0]["decision"])

    def test_concurrent_versions_have_no_arbitrary_winner(self):
        import shutil

        self.replay()
        shutil.copytree(self.folder, self.root / "old")
        self.plan["model"] = "replaced"
        self.replay()
        for series in (["sample", "old"], ["old", "sample"]):
            r = self.scheduled(series=series)
            self.assertTrue(
                all(
                    "plan_changed" in c["issues"] and c["groups"][0]["decision"] is None
                    for c in r["comparisons"].values()
                )
            )
        self.assertEqual(self.scheduled()["assessment"], "observed")
