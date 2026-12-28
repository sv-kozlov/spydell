"""Public acceptance examples shared by CLI, MCP and the adapter tests."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

from spydell.core import Reader
from spydell.state import Project

FIXTURES = Path(__file__).parent / "fixtures" / "testing"


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode()).hexdigest()


class TestingProject(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.change = "retry-save"
        self.package = self.root / "openspec/changes" / self.change
        self.accept = self.package / "acceptance"
        self.accept.mkdir(parents=True)
        self.qa = self.root / "qa"
        (self.qa / "cases").mkdir(parents=True)
        self.card = yaml.safe_load((FIXTURES / "case.yaml").read_text())
        self.catalog = yaml.safe_load((FIXTURES / "catalog.yaml").read_text())
        self.plan = yaml.safe_load((FIXTURES / "plan.yaml").read_text())
        self.save()
        (self.accept / "spec-matrix.md").write_text(
            "| Capability | Requirement | Scenario | Test |\n|---|---|---|---|\n"
            "| notes | Save | Retry | test_retry_e2e; Q01 |\n"
        )
        self.spec = self.package / "specs/notes/spec.md"
        self.spec.parent.mkdir(parents=True)
        self.spec.write_text(
            "### Requirement: Save\n#### Scenario: Retry\n- **WHEN** retry\n- **THEN** saved\n"
        )
        (self.accept / "qa-plan.md").write_text(
            "| ID | Scenario |\n|---|---|\n| Q01 | Retry |\n"
        )
        self.reader = Reader(Project(self.root))

    def save(self):
        self.plan["pins"] = dict(
            catalog_slice=digest(self.catalog),
            cases={"records.retry": digest(self.card)},
        )
        for path, obj in [
            (self.qa / "cases/records.retry.yaml", self.card),
            (self.qa / "testing.yaml", self.catalog),
            (self.accept / "testing.yaml", self.plan),
        ]:
            path.write_text(yaml.safe_dump(obj, allow_unicode=True))

    def query(self, op="plan", **kwargs):
        return self.reader.call(
            "test_query", dict(change=self.change, operation=op, **kwargs)
        )

    def cli(self, op, *args):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "spydell",
                "--root",
                str(self.root),
                "test",
                op,
                "--change",
                self.change,
                *args,
            ],
            text=True,
            capture_output=True,
        )


class FirstPlan(TestingProject):
    def test_offline_parity(self):
        before = list(self.root.rglob("*"))
        result = self.cli("plan")
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = self.query()
        self.assertEqual(json.loads(result.stdout), plan)
        self.assertEqual(
            {o["check_id"] for o in plan["obligations"]}, {"Q01", "test_retry_e2e"}
        )
        self.assertEqual(before, list(self.root.rglob("*")))

    def test_legacy_read(self):
        (self.accept / "testing.yaml").unlink()
        self.assertEqual(self.query()["mode"], "legacy")
        (self.accept / "results.json").write_text('{"schema":"spydell.acceptance/v2"}')
        with self.assertRaisesRegex(ValueError, "missing_plan"):
            self.query()

    def test_same_card(self):
        plan = self.query()
        row = next(r for r in plan["obligations"] if r["check_id"] == "Q01")
        self.assertEqual(row["case_revision"], digest(self.card))
        self.assertEqual(row["scenarios"], [["specs/notes/spec.md", "Save", "Retry"]])

    def test_legacy_mixed(self):
        (self.accept / "testing.yaml").unlink()
        (self.accept / "results.json").write_text(
            '{"revision":"r","build":"b","checks":[]}'
        )
        self.assertEqual(self.query()["mode"], "legacy")
        (self.accept / "qa-report.md").touch()
        with self.assertRaisesRegex(ValueError, "mixed_results"):
            self.query()

    def test_existing_reports(self):
        for value in (
            "null",
            "",
            '{"revision":"r","build":"b","checks":[]}',
            '{"schema":"spydell.acceptance/v3"}',
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                (self.accept / "results.json").write_text(value)
                self.query()


class PlanInputs(TestingProject):
    def test_strict_yaml(self):
        path = self.accept / "testing.yaml"
        source = path.read_text()
        for bad in [
            "checks: {}",
            "abc: &x [1]",
            "z: !!int 1",
            "x: .nan",
            "x: yes",
            "x: " + "[" * 80 + "]" * 80,
            "---\n{}",
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path.write_text(source + bad + "\n")
                self.query()

    def test_stale_card(self):
        path = self.qa / "cases/records.retry.yaml"
        self.card["steps"].reverse()
        path.write_text(yaml.safe_dump(self.card))
        with self.assertRaisesRegex(ValueError, "stale_inputs"):
            self.query()

    def test_suite_dedup(self):
        for check in self.plan["checks"].values():
            check["environments"] = ["lab-chromium", "lab-chromium", "lab-firefox"]
        self.catalog["environments"]["lab-firefox"] = {
            "target": "lab",
            "browser": "firefox",
        }
        self.save()
        self.assertEqual(len(self.query()["obligations"]), 4)
        self.catalog["components"]["unrelated"] = {"paths": ["else/**"]}
        (self.qa / "testing.yaml").write_text(yaml.safe_dump(self.catalog))
        self.assertEqual(len(self.query()["obligations"]), 4)

    def test_scenario_scope(self):
        def fingerprints():
            return {
                r["check_id"]: r["fingerprint"] for r in self.query()["obligations"]
            }

        before = fingerprints()
        self.catalog["bindings"]["retry.flow"]["test"] = "changed"
        self.save()
        after = fingerprints()
        self.assertEqual(before["Q01"], after["Q01"])
        self.assertNotEqual(before["test_retry_e2e"], after["test_retry_e2e"])
        self.spec.write_text(self.spec.read_text().replace("saved", "lost"))
        self.assertNotEqual(after["Q01"], fingerprints()["Q01"])
        with (self.accept / "spec-matrix.md").open("a") as out:
            out.write("| notes | Save | Retry | |\n")
        with self.assertRaises(ValueError):
            self.query()

    def test_fixture_scope(self):
        before = self.query()["obligations"][0]
        self.catalog["fixtures"]["empty_author"]["setup"] = "new"
        self.save()
        self.assertNotEqual(
            before["fingerprint"], self.query()["obligations"][0]["fingerprint"]
        )
        self.catalog["environments"]["other"] = {"target": "lab"}
        self.card["environment"] = "other"
        self.save()
        with self.assertRaisesRegex(ValueError, "environment"):
            self.query()


class RenderTransport(TestingProject):
    def test_render_transport(self):
        human = self.cli("render", "--check", "Q01", "--recipient", "human")
        self.assertEqual(human.returncode, 0, human.stderr)
        self.assertIn("reopen", human.stdout)
        agent = self.query("render", case="Q01", recipient="agent")
        self.assertEqual(agent["cards"][0]["case_revision"], digest(self.card))
