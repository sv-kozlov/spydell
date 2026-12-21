import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from spydell.experience import observations as obs
from spydell.experience import sync

ROOT = Path(__file__).resolve().parents[1]
LEDGER = [
    json.loads(x)
    for x in (ROOT / "evals/session-example.jsonl").read_text().splitlines()
]


def event(kind, **fields):
    return dict(schema=obs.SCHEMA, kind=kind, **fields)


class ObservationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "project"
        self.root.mkdir()
        self.state = self.root.parent / "private"
        self.write("calls", LEDGER)
        self.write("sent", [event("dispatch", ids=list("abcd"))])

    def write(self, name, rows):
        (self.root / name).write_text("".join(json.dumps(r) + "\n" for r in rows))

    def cycle(self, *files, action="sync", **kw):
        opts = {"max_files": 100, "max_bytes": 100000, "max_ms": 5000, "full": False}
        return sync.run(
            self.root,
            action,
            self.state,
            list(files or ("calls", "sent")),
            **(opts | kw),
        )

    def cost(self, **kw):
        return next(iter(self.cycle(**kw)["jobs"].values()))

    def test_cost(self):
        self.assertEqual(self.cost()["total"], 4740)
        self.write("calls", LEDGER * 2)
        self.assertEqual(self.cost()["total"], 4740)
        self.write("calls", LEDGER[:3] + [dict(LEDGER[3], id="extra")])
        r = self.cost()
        self.assertEqual(r["missing"], [obs.ident("d")])
        self.assertEqual(r["foreign"], [obs.ident("extra")])
        self.assertEqual(r["observed"]["input"] + r["observed"]["output"], 3150)
        self.assertIsNone(r["total"])
        self.write("calls", LEDGER + [dict(LEDGER[2], output=98)])
        self.assertIsNone(self.cost()["total"])
        self.write("calls", LEDGER + [dict(LEDGER[2], rev=1, replaces=0, output=98)])
        self.assertEqual(self.cost()["total"], 4788)
        self.write(
            "calls",
            list(reversed(LEDGER + [dict(LEDGER[2], rev=1, replaces=0, output=98)])),
        )
        self.assertEqual(self.cost()["total"], 4788)

    def test_resume(self):
        first = self.cycle(max_files=1)
        self.assertEqual(first["metrics"]["deferred"], 1)
        second = self.cycle(max_files=1, trigger="schedule")
        self.assertEqual(second["assessment"], "observed")
        self.assertEqual(self.cycle(full=True)["jobs"], second["jobs"])
        empty = self.cycle(trigger="event")
        self.assertEqual(empty["metrics"]["read_bytes"], 0)
        self.assertFalse(empty["changed"])
        with (self.root / "calls").open("a") as out:
            out.write('{"id":"')
        self.assertIsNone(self.cost()["total"])
        self.write("calls", LEDGER[:3])
        self.assertIsNone(self.cost()["total"])
        self.write("calls", LEDGER)
        self.assertEqual(self.cycle()["jobs"], second["jobs"])
        self.assertEqual(self.cycle(max_bytes=2)["assessment"], "partial")
        self.assertEqual(self.cost()["total"], 4740)

    def test_scope_and_repeat(self):
        self.cycle()
        first = self.cycle("sent")
        self.assertIn("outside_scope", {e["code"] for e in first["exceptions"]})
        self.assertFalse(self.cycle("sent")["changed"])
        self.assertEqual(self.cost()["total"], 4740)

    def test_concurrent_and_crash(self):
        with ThreadPoolExecutor(2) as pool:
            result = list(pool.map(lambda _: self.cycle(), range(2)))
        self.assertEqual(sum(r["changed"] for r in result), 1)
        saved = sync.state_path(self.root, self.state)
        before = saved.read_bytes()
        with (
            patch("spydell.experience.sync.os.replace", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            self.cycle()
        self.assertEqual(saved.read_bytes(), before)
        self.assertFalse(self.cycle()["changed"])

    def test_no_write_privacy_and_removal(self):
        self.write("calls", [dict(row, prompt="secret_value") for row in LEDGER])
        self.assertFalse(self.state.exists())
        self.cycle(action="preview")
        self.assertFalse(self.state.exists())
        with self.assertRaises(ValueError):
            sync.state_path(self.root, self.root / "cache")
        r = self.cycle()
        self.assertNotIn("secret_value", json.dumps(r))
        self.assertNotIn(
            "secret_value", sync.state_path(self.root, self.state).read_text()
        )
        self.write("derived", [r])
        again = self.cycle("sent", "calls", "derived")
        self.assertFalse(again["changed"])
        self.assertEqual(again["metrics"]["ignored"], 1)
        sync.run(self.root, "forget", self.state, ["calls"])
        self.assertIsNone(self.cost()["total"])
        self.assertNotIn(
            '"input":1000', sync.state_path(self.root, self.state).read_text()
        )
        other = self.root.parent / "other"
        other.mkdir()
        self.assertEqual(sync.run(other, "status", self.state)["health"], "never")

    def test_health(self):
        self.cycle()
        path = sync.state_path(self.root, self.state)
        self.assertEqual(sync.status(path, 10**11, 20)["health"], "overdue")
        (self.root / "sent").unlink()
        r = self.cycle()
        self.assertEqual(r["assessment"], "partial")
        self.assertIn("unavailable", {p["code"] for p in r["exceptions"]})
        self.assertEqual(sync.run(self.root, "status", self.state)["health"], "current")

    def test_report(self):
        query = {
            "operation": "report",
            "case": None,
            "section": None,
            "task": None,
            "change": "demo",
            "build": "b",
        }
        proof = {"status": "pass", "source": "src", "proof": "private proof"}
        result = {
            "operation": "report",
            "change": "demo",
            "revision": "r",
            "expected_build": "b",
            "results": {"Q01": proof, "Q02": proof},
            "sources": {},
            "current": True,
            "complete": True,
            "evidence_complete": False,
        }
        one = obs.bind(self.root, query, result)
        self.assertNotIn("private proof", json.dumps(one))
        two = obs.bind(
            self.root, dict(query, case="Q01"), dict(result, results={"Q01": proof})
        )
        for item in one, two:
            item["run"] = "run1"
        self.write("proof", [one, two, dict(two, run="run2"), dict(two, run=None)])
        r = self.cycle("proof")
        self.assertEqual(r["observed_checks"], 3)
        self.assertEqual({q["scope"] for q in r["reports"]}, {"selected", "full"})
        self.assertNotIn("private proof", json.dumps(r))
        self.assertTrue(all(not q["evidence_complete"] for q in r["reports"]))
        two["query"]["case"] = None
        self.write("proof", [two])
        self.assertEqual(self.cycle("proof")["reports"][0]["scope"], "unknown")

    def test_outcomes(self):
        rows = [
            event("outcome", id=k, dimension=k, result=v, evidence="log", run="one")
            for k, v in (("route", "pass"), ("explanation", "fail"), ("action", "fail"))
        ]
        rows[-1].pop("evidence")
        self.write("proof", rows)
        self.write(
            "calls",
            [
                dict(row, build=str(i % 2), attempt=str(i % 2), declared_build="1")
                for i, row in enumerate(LEDGER)
            ],
        )
        r = self.cycle("proof", "calls", "sent")
        self.assertEqual(
            {e["dimension"]: e["result"] for e in r["outcomes"]},
            {"route": "pass", "explanation": "fail", "action": "unknown"},
        )
        j = next(iter(r["jobs"].values()))
        self.assertEqual(j["attempts"], 2)
        self.assertEqual(len({v["build"] for v in j["provenance"].values()}), 2)
        self.assertIn("cost_units", j["unknown"])

    def test_clients(self):
        self.write(
            "a",
            [
                {
                    "type": "turn.completed",
                    "turn_id": "t",
                    "usage": {"input_tokens": 2, "output_tokens": 1},
                }
            ],
        )
        self.write(
            "b",
            [
                {
                    "type": "result",
                    "session_id": "s",
                    "usage": {
                        "input_tokens": 2,
                        "output_tokens": 1,
                        "cache_read_input_tokens": 8,
                    },
                }
            ],
        )
        r = self.cycle("a", "b", "sent", "calls")
        self.assertEqual(sorted(a["input"] for a in r["aggregates"]), [2, 10])
        self.assertEqual(next(iter(r["jobs"].values()))["total"], 4740)

    def test_autonomy(self):
        jobs = [
            {
                "job": str(i),
                "inputs": ["in"],
                "operations": ["op"],
                "failures": ["retry"] if i in (1, 2) else [],
            }
            for i in range(4)
        ]
        rows = [event("cohort", jobs=jobs)]
        for i, j in enumerate(jobs):
            for stage in obs.STAGES:
                for key in j[stage]:
                    assisted = (i, stage) in ((0, "inputs"), (1, "failures"))
                    rows.append(
                        event(
                            "step",
                            id=key,
                            job=str(i),
                            stage=stage,
                            done=True,
                            assisted=assisted,
                            evidence="log",
                            on_time=True,
                        )
                    )
        self.write("steps", rows)
        a = self.cycle("steps")["autonomy"]
        self.assertEqual([v["ratio"] for v in a.values()], [0.75, 1, 0.5, 0.5])
        for j in jobs:
            j["failures"] = []
        rows = [dict(r, assisted=False) for r in rows if r.get("stage") != "failures"]
        self.write("steps", rows)
        a = self.cycle("steps")["autonomy"]
        self.assertIsNone(a["failures"]["ratio"])
        self.assertEqual(a["jobs"]["ratio"], 1)
        rows[-1].pop("assisted")
        self.write("steps", rows)
        self.assertEqual(self.cycle("steps")["autonomy"]["jobs"]["unknown"], 1)

    def test_one_call_two_jobs(self):
        self.write(
            "ambiguous",
            [
                r
                for job in ("a", "b")
                for r in (
                    event("dispatch", job=job, ids=["a"]),
                    event("call", job=job, **LEDGER[0]),
                )
            ],
        )
        r = self.cycle("ambiguous")
        self.assertTrue(all(j["total"] is None for j in r["jobs"].values()))
        self.assertIn("call_owner_conflict", {e["code"] for e in r["exceptions"]})

    def test_late_run_and_revision(self):
        query = {
            "operation": "report",
            "case": None,
            "section": None,
            "task": None,
            "change": "demo",
            "build": "b",
        }
        answer = {
            "operation": "report",
            "change": "demo",
            "revision": "r1",
            "expected_build": "b",
            "results": {"Q01": {"status": "pass", "proof": "ok"}},
            "sources": {},
            "current": True,
            "complete": True,
            "evidence_complete": True,
        }
        original = obs.bind(self.root, query, answer)
        corrected = obs.bind(self.root, query, dict(answer, revision="r2"))
        self.write("p", [original])
        self.assertEqual(self.cycle("p")["observed_checks"], 0)
        self.write("link", [event("run_link", binding=original["binding"], run="one")])
        r = self.cycle("p", "link")
        self.assertEqual(r["observed_checks"], 1)
        self.write(
            "p",
            [dict(original, run="one"), dict(corrected, run="one", rev=1, replaces=0)],
        )
        self.assertEqual(self.cycle("p", "link")["observed_checks"], 1)
        self.write("p", [dict(original, run="one"), dict(corrected, run="one")])
        self.assertLessEqual(self.cycle("p", "link")["observed_checks"], 1)

    def test_derived_and_invalid_do_not_starve_queue(self):
        for n in ("one", "two"):
            self.write(n, [{"schema": sync.OUTPUT}])
        for _ in range(3):
            r = self.cycle("one", "two", max_files=1)
        self.assertEqual(r["metrics"]["deferred"], 0)
        self.assertFalse(r["changed"])
        self.write("one", [{"unknown": True}])
        self.assertEqual(self.cycle("one", "two", max_files=1)["assessment"], "partial")
        self.write("one", LEDGER)
        r = self.cycle("one", "two", max_files=1)
        self.assertEqual(len(r["jobs"]), 1)

    def test_permission_and_retry(self):
        with patch("spydell.experience.sync.read_source", side_effect=PermissionError):
            r = self.cycle()
            self.assertIn("access_denied", {e["code"] for e in r["exceptions"]})
        self.assertEqual(self.cost(full=True)["total"], 4740)
        with patch("spydell.experience.sync.read_source", side_effect=OSError) as read:
            self.cycle(full=True)
            self.cycle()
            self.assertEqual(read.call_count, 2)
        self.assertEqual(self.cost(full=True)["total"], 4740)

    def test_split_utf8(self):
        with (self.root / "calls").open("ab") as out:
            out.write(b'{"id":"\xd0')
        r = self.cycle()
        self.assertIn("partial_tail", {e["code"] for e in r["exceptions"]})
        self.assertEqual(len(next(iter(r["jobs"].values()))["matched"]), 4)

    def test_unknown_step_and_extra_failure(self):
        rows = [
            event(
                "cohort",
                jobs=[
                    {"job": "j", "inputs": ["i"], "operations": ["p"], "failures": []}
                ],
            )
        ]
        rows.extend(
            event(
                "step",
                job="j",
                stage=stage,
                id=name,
                done=True,
                assisted=False,
                evidence="log",
            )
            for stage, name in (("inputs", "i"), ("operations", "p"))
        )
        rows.append(
            event(
                "step",
                job="j",
                stage="failures",
                id="new",
                done=False,
                assisted=True,
                evidence="log",
            )
        )
        self.write("steps", rows)
        a = self.cycle("steps")["autonomy"]
        self.assertEqual(a["failures"]["expected"], 1)
        self.assertEqual(a["jobs"]["automatic"], 0)

    def test_sender_resolves_foreign_call_once(self):
        self.write("calls", LEDGER + [dict(LEDGER[3], id="extra"), LEDGER[3]])
        self.assertIsNone(self.cost()["total"])
        self.write("other", [event("dispatch", job="other", ids=["extra"])])
        r = self.cycle("sent", "calls", "other")
        self.assertEqual(r["jobs"][obs.ident("default")]["total"], 4740)
        self.assertEqual(r["jobs"][obs.ident("other")]["total"], 1590)

    def test_idle_heartbeat_and_retries(self):
        self.cycle(trigger="schedule")
        path = sync.state_path(self.root, self.state)
        before = sync.signature(path)
        self.cycle(trigger="schedule")
        self.assertEqual(sync.signature(path), before)
        self.assertIsNotNone(sync.run(self.root, "status", self.state)["next_due"])
        with (
            patch("spydell.experience.sync.reconcile", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.cycle()
        self.assertEqual(
            sync.run(self.root, "status", self.state)["health"], "unfinished"
        )
        self.assertFalse(self.cycle()["changed"])
        with (
            patch("spydell.experience.sync.read_source", side_effect=OSError) as read,
            patch("spydell.experience.sync.time.time", return_value=10) as clock,
        ):
            self.cycle(full=True, interval=2)
            for now in (13, 16, 19):
                clock.return_value = now
                r = self.cycle(interval=2)
            self.assertEqual(read.call_count, 6)
            self.assertTrue(all(e["decision_required"] for e in r["exceptions"]))
        self.assertEqual(self.cost(full=True)["total"], 4740)

    def test_isolate_failed_series_and_forget(self):
        import shutil

        series = "sample"
        r = self.cycle(series=[series])
        self.assertEqual(next(iter(r["jobs"].values()))["total"], 4740)
        shutil.copytree(ROOT / "evals/experience/ev14-a1", self.root / series)
        self.assertEqual(self.cycle(series=[series])["assessment"], "observed")
        sync.run(self.root, "forget", self.state, ["sample/results.jsonl"])
        path = sync.state_path(self.root, self.state)
        self.assertNotIn("saving_condition", path.read_text())
        r = self.cycle(series=[series])
        self.assertFalse(r["comparisons"])
        self.assertEqual(next(iter(r["jobs"].values()))["total"], 4740)
        self.assertEqual(self.cost()["total"], 4740)

    def test_unavailable_preview(self):
        r = self.cycle()
        self.assertEqual(r["assessment"], "observed")
        with patch("spydell.experience.sync.signature", side_effect=PermissionError):
            r = self.cycle(action="preview")
        self.assertEqual(r["assessment"], "partial")
        self.assertIn("access_denied", {e["code"] for e in r["exceptions"]})

    def test_native_report_and_compact_context(self):
        report = {
            "schema": "spydell",
            "operation": "report",
            "change": "demo",
            "revision": "r",
            "sources": {},
            "results": {},
            "complete": True,
            "current": True,
            "evidence_complete": True,
        }
        self.write("raw", [report])
        self.write(
            "short",
            [
                {
                    "schema": "spec-driven",
                    "operation": "context",
                    "change": "demo",
                    "mode": "unchanged",
                }
            ],
        )
        r = self.cycle("raw", "short", "calls", "sent")
        self.assertIn("report_required", {e["code"] for e in r["exceptions"]})
        self.assertEqual(next(iter(r["jobs"].values()))["total"], 4740)
        self.assertFalse(r["reports"][0]["current"])
        self.assertFalse(r["reports"][0]["evidence_complete"])
        self.assertEqual(r["observed_checks"], 0)

    def test_extra_failure_conflict_stays_in_denominator(self):
        plan = event(
            "cohort",
            jobs=[{"job": "j", "inputs": ["i"], "operations": ["p"], "failures": []}],
        )
        steps = [
            event(
                "step",
                job="j",
                stage=k,
                id=v,
                done=True,
                assisted=False,
                evidence="log",
            )
            for k, v in (("inputs", "i"), ("operations", "p"))
        ]
        incident = event(
            "step",
            job="j",
            stage="failures",
            id="new",
            done=True,
            assisted=False,
            on_time=True,
            evidence="log",
        )
        self.write("steps", [plan, *steps, incident, dict(incident, done=False)])
        a = self.cycle("steps")["autonomy"]
        self.assertEqual(a["failures"]["expected"], 1)
        self.assertEqual(a["failures"]["unknown"], 1)
        self.assertEqual(a["jobs"]["automatic"], 0)

    def test_content_not_delivery_drives_action(self):
        initial = self.cycle()
        self.write("calls", list(reversed(LEDGER)) + LEDGER)
        repeated = self.cycle(trigger="event")
        self.assertFalse(repeated["changed"])
        self.assertNotEqual(initial["scope"], repeated["scope"])
        self.write("own", [initial, repeated])
        mixed = self.cycle("calls", "sent", "own", trigger="event")
        self.assertFalse(mixed["changed"])
        self.assertEqual(mixed["assessment"], "observed")
        self.write("calls", LEDGER + [dict(LEDGER[2], output=98, rev=1, replaces=0)])
        self.assertTrue(self.cycle("calls", "sent", "own")["changed"])

    def test_overdue_first_attempt(self):
        with (
            patch("spydell.experience.sync.reconcile", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.cycle(trigger="schedule", interval=60)
        path = sync.state_path(self.root, self.state)
        self.assertEqual(sync.status(path, 10**11, None)["health"], "overdue")
        self.assertIsNone(sync.status(path, 10**11, None)["last_finish"])

    def test_link_before_revision_resolution(self):
        query = {
            "operation": "report",
            "case": None,
            "section": None,
            "task": None,
            "change": "demo",
            "build": "b",
        }
        answer = {
            "operation": "report",
            "change": "demo",
            "revision": "r1",
            "expected_build": "b",
            "results": {"Q01": {"status": "pass", "proof": "ok"}},
            "sources": {},
            "current": True,
            "complete": True,
            "evidence_complete": True,
        }
        original = obs.bind(self.root, query, answer)
        fixed = obs.bind(self.root, query, dict(answer, revision="r2"))
        self.write("reports", [original, dict(fixed, rev=1, replaces=0)])
        self.write(
            "links",
            [
                event("run_link", binding=r["binding"], run="one")
                for r in (original, fixed)
            ],
        )
        result = self.cycle("reports", "links")
        self.assertEqual(result["conflicts"], 0)
        self.assertEqual(result["observed_checks"], 1)
        self.assertEqual(result["reports"][0]["revision"], obs.fingerprint("r2"))

    def test_correction_after_owner_assignment(self):
        self.write(
            "calls",
            [LEDGER[0], dict(LEDGER[0], job="other", output=100, rev=1, replaces=0)],
        )
        self.write("sent", [event("dispatch", job="other", ids=["a"])])
        self.assertEqual(self.cost()["total"], 1100)
