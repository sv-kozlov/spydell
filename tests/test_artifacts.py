"""Task slices and derived evidence on local OpenSpec packages."""

import json
import tempfile
import unittest
from pathlib import Path

from spydell.readiness import revision
from spydell.trace import evidence


class Artifacts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.directory = self.root / "openspec/changes/demo"
        self.spec = self.write(
            "specs/orders/spec.md",
            """## ADDED Requirements
### Requirement: Orders
The service MUST retry safely.
#### Scenario: Retry
- **WHEN** offline
- **THEN** defer
#### Scenario: Reject
- **WHEN** expired
- **THEN** reject
""",
        )
        self.tasks = self.write(
            "tasks.md",
            "- [ ] 1.1 Save. Зависит от — нет.\n- [ ] 1.10 Queue. Зависит от 1.1.\n",
        )
        self.matrix = self.write(
            "acceptance/spec-matrix.md",
            """| Requirement | Scenario | Test | Tasks |
|---|---|---|---|
| Orders | Retry | retry | 1.1 |
| Orders | Reject | expired | 1.10 |
""",
        )
        self.rev = revision(self.directory)
        self.records = {
            "revision": self.rev,
            "build": "B7",
            "checks": [
                {"id": k, "status": "passed", "proof": f"logs/{k}"}
                for k in ("retry", "expired")
            ],
        }
        self.json = self.write("acceptance/results.json", json.dumps(self.records))

    def write(self, name, data):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
        return path

    def test_build_and_plan(self):
        self.assertEqual(self.rev, revision(self.directory))
        self.assertEqual(evidence(self.directory, self.rev, "B7"), [])
        self.assertTrue(evidence(self.directory, self.rev, "B8"))
        self.spec.write_text(self.spec.read_text().replace("defer", "cancel"))
        self.assertTrue(evidence(self.directory, revision(self.directory), "B7"))

    def test_ambiguous_evidence_is_never_complete(self):
        good = self.json.read_text()
        for bad in [
            good.replace('"checks":', '"build":"B7","checks":'),
            good.replace("expired", "retry"),
            good.replace("logs/expired", ""),
            good.replace("passed", "failed"),
            "[]",
            "{",
        ]:
            self.json.write_text(bad)
            self.assertTrue(evidence(self.directory, self.rev, "B7"))
        self.json.write_text(good)
        self.write("acceptance.md", "old")
        self.assertTrue(evidence(self.directory, self.rev, "B7"))

    def test_legacy_build_and_duplicate(self):
        self.json.unlink()
        report = self.write(
            "acceptance.md",
            f"Plan revision: {self.rev}\nBuild: B7\n"
            "| ID | Status | Evidence |\n|---|---|---|\n| retry | pass | log |\n| expired | pass | log |\n",
        )
        self.assertEqual(evidence(self.directory, self.rev, "B7"), [])
        self.assertTrue(evidence(self.directory, self.rev, "B8"))
        report.write_text(report.read_text() + "| retry | pass | newer |\n")
        self.assertTrue(evidence(self.directory, self.rev, "B7"))

    def test_legacy_statuses_are_normalized_and_original_is_retained(self):
        from spydell.trace import results

        self.json.unlink()
        self.write("acceptance.md", f"Редакция плана: {self.rev}\nСборка: B7\n"
                   "| ID | Статус | Доказательство |\n|---|---|---|\n"
                   "| retry | пройден | log |\n| expired | заблокирован | |\n")
        _, records, issues = results(self.directory, self.rev,
                                    {"retry": "acceptance.md", "expired": "acceptance.md"}, "B7")
        self.assertEqual((records["retry"]["status"], records["retry"]["reported_status"]),
                         ("passed", "пройден"))
        self.assertEqual((records["expired"]["status"], records["expired"]["reported_status"]),
                         ("blocked", "заблокирован"))
        self.assertTrue(issues)

    def test_explicit_mixed_ids_and_shared_references(self):
        self.matrix.write_text(
            self.matrix.read_text()
            .replace("| retry |", "| retry; Q01 |")
            .replace("| expired |", "| expired; Q01 |")
        )
        rev = self.records["revision"] = revision(self.directory)
        self.json.write_text(json.dumps(self.records))
        self.assertIn("Q01", str(evidence(self.directory, rev)))
        self.records["checks"].append(
            {"id": "Q01", "status": "pass", "proof": "ok.log"}
        )
        self.json.write_text(json.dumps(self.records))
        self.assertEqual(evidence(self.directory, rev), [])
        self.records["checks"].pop(0)
        self.json.write_text(json.dumps(self.records))
        self.assertIn("retry", str(evidence(self.directory, rev)))

    def test_build_matrix_draft_and_scope(self):
        from spydell.artifacts import matrix

        rows, issues = matrix(self.directory, {"1.1", "1.10"})
        self.assertFalse(issues)
        self.assertEqual([x["tasks"] for x in rows], [["1.1"], ["1.10"]])
        self.assertEqual(rows[0]["spec"], "specs/orders/spec.md:4")
        self.spec.write_text(
            self.spec.read_text()
            + "#### Scenario: New\n- **WHEN** now\n- **THEN** stop\n"
        )
        rows, issues = matrix(self.directory, {"1.1", "1.10"})
        self.assertTrue(issues)
        self.assertEqual(rows[-1]["scenario"], "New")
        self.assertFalse(rows[-1]["checks"])
        self.assertEqual(rows[0]["checks"], ["retry"])
        self.matrix.unlink()
        self.assertEqual(len(matrix(self.directory, set())[0]), 3)

    def test_english_matrix_template_round_trips_into_the_validator(self):
        from spydell.artifacts import markdown, matrix
        from spydell.trace import inspect

        rows, issues = matrix(self.directory, {"1.1", "1.10"})
        self.assertFalse(issues)
        body = markdown({"operation": "matrix", "change": "demo", "issues": [], "rows": rows})
        self.assertIn("| Capability | Requirement | Scenario | Implementation | Test | Tasks |", body)
        self.matrix.write_text(body)
        self.assertEqual(inspect(self.directory), [])

    def test_report_filter_keeps_errors_outside_slice(self):
        from spydell.artifacts import matrix, report

        self.records["checks"][1]["status"] = "failed"
        self.json.write_text(json.dumps(self.records))
        rows, _ = matrix(self.directory, {"1.1", "1.10"})
        r = report(self.directory, self.rev, rows, rows[:1], "B7")
        self.assertEqual(list(r["results"]), ["retry"])
        self.assertIn("expired", str(r["evidence_issues"]))
        self.assertFalse(r["evidence_complete"])
        self.assertFalse(
            report(self.directory, self.rev, rows, rows, "B7", "unknown")["results"]
        )

    def test_mixed_label_cannot_borrow_a_matching_technical_id(self):
        from spydell import artifacts, trace

        self.matrix.write_text(
            self.matrix.read_text().replace("| expired |", "| retry, Q01 |")
        )
        self.write(
            "acceptance/qa-plan.md", "| ID | Scenario |\n|---|---|\n| Q01 | Reject |\n"
        )
        rev = revision(self.directory)
        self.records["revision"] = rev
        self.records["checks"].append({"id": "Q01", "status": "passed", "proof": "ok"})
        self.json.write_text(json.dumps(self.records))
        rows, issues = artifacts.matrix(self.directory, {"1.1", "1.10"})
        self.assertTrue(any("точкой с запятой" in msg for msg in issues))
        self.assertEqual(rows[1]["checks"], ["Q01"])
        self.assertTrue(
            artifacts.report(self.directory, rev, rows, rows, "B7")["unresolved_links"]
        )
        for build in (None, "B7"):
            self.assertTrue(
                any(
                    "смешанную" in msg
                    for msg in trace.evidence(self.directory, rev, build)
                )
            )

    def test_qa_combinations(self):
        from spydell.trace import check_ids

        self.assertEqual(check_ids("Q01 и Q17")[1], [])
        self.assertEqual(check_ids("Q01 и проверка прав")[1], ["Q01 и проверка прав"])

    def test_return_to_markdown_without_overwriting_manual_content(self):
        from spydell.artifacts import markdown, matrix, report

        self.matrix.write_text(
            self.matrix.read_text().replace("| expired |", "| Q01 |")
        )
        self.write(
            "acceptance/qa-plan.md", "| ID | Scenario |\n|---|---|\n| Q01 | Reject |\n"
        )
        rev = self.records["revision"] = revision(self.directory)
        self.records["checks"][1]["id"] = "Q01"
        self.records["checks"][0]["proof"] = "logs/one | two"
        self.json.write_text(json.dumps(self.records))
        rows, issues = matrix(self.directory, {"1.1", "1.10"})
        self.assertFalse(issues)
        outputs = {}
        for section in ("technical", "qa"):
            view = report(self.directory, rev, rows, rows, "B7", section=section)
            self.assertTrue(view["evidence_complete"])
            outputs[section] = markdown(
                dict(operation="report", change="demo", issues=[], **view)
            )
        self.assertFalse((self.directory / "acceptance.md").exists())
        self.json.rename(self.root / "backup.json")
        self.write("acceptance.md", "Manual introduction\n" + outputs["technical"])
        self.write("acceptance/qa-report.md", outputs["qa"])
        self.assertEqual(rev, revision(self.directory))
        self.assertEqual(evidence(self.directory, rev, "B7"), [])
        self.assertIn(
            "Manual introduction", (self.directory / "acceptance.md").read_text()
        )

    def test_stale_report_preserves_original_revision(self):
        from spydell.artifacts import markdown, matrix, report

        rows, _ = matrix(self.directory, {"1.1", "1.10"})
        view = report(self.directory, "new", rows, rows, "B8")
        self.assertFalse(view["current"])
        out = markdown(dict(operation="report", change="demo", issues=[], **view))
        self.assertIn(self.rev, out)
        self.assertIn("Plan revision:", out)
        self.assertIn("| ID | Status | Evidence | Source |", out)
        self.assertNotIn("Build: B8", out)

    def test_partial_mapping_remains_visible(self):
        from spydell.artifacts import matrix

        self.matrix.write_text(self.matrix.read_text().replace("| 1.10 |", "|  |"))
        rows, issues = matrix(self.directory, {"1.1", "1.10"})
        self.assertIn("spec-matrix.md:4", str(issues))
        self.assertEqual(len(rows), 2)

    def view(self, kind="context", task="1.1", **kw):

        from spydell.artifacts import derive
        from spydell.state import Project, Snapshot

        tasks = [
            {
                "sourcePath": str(self.tasks),
                "line": i,
                "description": line[6:],
                "done": line[3] == "x",
            }
            for i, line in enumerate(self.tasks.read_text().splitlines(), 1)
        ]
        state = Snapshot(
            self.directory,
            "spec-driven",
            {"artifacts": []},
            {
                "tasks": tasks,
                "state": "ready",
                "taskTrackingConfigured": True,
                "contextFiles": {},
            },
            True,
        )
        return derive(Project(self.root), state, kind, task=task, **kw)

    def test_scoped_context_and_handoff(self):
        r = self.view(build="B7")
        self.assertTrue(r["complete"], r["issues"])
        self.assertEqual(len(r["rows"]), 1)
        self.assertIn("defer", str(r["rows"]))
        self.assertNotIn("Reject", str(r["rows"]))
        self.assertFalse(r["authorized"])
        h = self.view("handoff", "1.10")
        self.assertFalse(h["complete"])
        self.assertIn("--goal", str(h["issues"]))
        self.assertEqual(h["blocked"], {"1.10": ["1.1"]})
        self.assertEqual(h["dependencies"][0]["id"], "1.1")
        self.assertFalse(h["authorized"])
        self.assertNotIn("rows", h)
        self.assertFalse(self.view(task="7")["complete"])

    def test_goal_is_separate_from_task_and_bound_to_repeat(self):
        source = self.root / "docs/product-map.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("~~~\nProject goal: Example\n~~~\nProject goal: Keep orders safe.\n")
        intent = dict(goal="Recover offline orders", criterion="Once after reconnect",
                      constraints="Keep old clients", session="s", recipient="r")
        for operation in ("context", "handoff"):
            first = self.view(operation, **intent)
            self.assertEqual(first["project_goal"]["text"], "Keep orders safe.")
            self.assertEqual(first["project_goal"]["sources"], ["docs/product-map.md:4"])
            again = dict(intent, previous=first["version"])
            repeat = self.view(operation, **again)
            self.assertEqual(repeat["mode"], "unchanged")
            for key in ("goal", "criterion", "constraints"):
                self.assertEqual(repeat["user_goal" if key == "goal" else key], intent[key])
                self.assertEqual(self.view(operation, **{**again, key: "Changed"})["mode"], "full")
            self.assertIsNone(self.view(operation)["user_goal"])
            self.assertFalse(repeat["authorized"])
        source.write_text("Цель проекта: Another outcome.\n")
        self.assertEqual(self.view("handoff", **again)["mode"], "full")
        source.write_text("Цель проекта: One\nProject goal: Two\n")
        conflict = self.view("handoff")
        self.assertEqual(conflict["project_goal"]["status"], "conflict")
        self.assertFalse(conflict["complete"])

    def test_repeat_and_scope(self):
        kw = {"session": "one", "recipient": "lead", "build": "B7"}
        first = self.view(**kw)
        kw["previous"] = first["version"]
        delta = self.view(**kw)
        self.assertEqual(delta["mode"], "unchanged")
        self.assertNotIn("rows", delta)
        self.assertEqual(delta["task"], first["task"])
        for key in ("session", "recipient", "build"):
            self.assertEqual(self.view(**{**kw, key: "other"})["mode"], "full")
        self.assertEqual(self.view("handoff", **kw)["mode"], "full")
        self.assertEqual(self.view(task="1.10", **kw)["mode"], "full")
        for path in (
            self.json,
            self.tasks,
            self.write("acceptance/spec-review.md", "before"),
            self.root / "AGENTS.md",
        ):
            kw.pop("previous", None)
            kw["previous"] = self.view(**kw)["version"]
            if path == self.tasks:
                path.write_text(path.read_text().replace("[ ]", "[x]", 1))
            elif path == self.json:
                path.write_text(path.read_text().replace("passed", "failed"))
            else:
                path.write_text("changed")
            self.assertEqual(self.view(**kw)["mode"], "full")

    def test_global_error_is_not_hidden_by_filter(self):
        self.matrix.write_text(self.matrix.read_text().replace("Reject", "Wrong"))
        self.assertFalse(self.view()["complete"])
        self.assertFalse(self.view("report", build="B7")["evidence_complete"])
        self.tasks.write_text(self.tasks.read_text().replace("от 1.1", "от — 1.1"))
        r = self.view()
        self.assertFalse(r["complete"])
        self.assertFalse(r["candidates"])

    def test_no_mapping_and_open_question(self):
        self.matrix.write_text(self.matrix.read_text().replace("1.1 |", "1.10 |"))
        self.assertFalse(self.view()["complete"])
        self.write("design.md", "## Open Questions\n- 1.1 Keep retry?\n")
        self.assertIn("Keep retry", str(self.view("handoff")["blockers"]))

    def test_requirements_once_and_real_evidence_source(self):
        r = self.view(build="B7")
        self.assertIn("MUST retry safely", str(r["requirements"]))
        self.assertEqual(
            r["observations"]["retry"]["source"], "acceptance/results.json#/checks/0"
        )
        self.assertTrue(r["evidence_complete"])
        self.assertFalse(self.view(build="other")["current"])
        for operation in ("handoff", "context"):
            for build in ("other", None):
                result = self.view(operation, build=build, goal="Recover orders")
                self.assertFalse(result["current"])
                self.assertNotIn("observations", result)
                self.assertIn("retry", result["checks"])
        self.assertIn("retry", self.view("report", build="other")["results"])

    def test_legacy_dependencies_and_change_in_review(self):
        self.tasks.write_text("- [ ] 1.1 First\n- [ ] 1.10 Second\n")
        r = self.view("handoff", "1.10")
        self.assertFalse(r["blocked"])
        self.assertFalse(r["dependencies"])
        self.assertIn("1.10", r["blockers"])
        self.assertFalse(r["candidates"])
        self.assertFalse(r["authorized"])
        self.assertFalse(self.view("handoff", "1.1")["current"])

    def test_bad_selectors(self):
        from spydell.core import validate

        for op, opts in [
            ("context", {}),
            ("handoff", {"task": "../bad"}),
            ("report", {"proposed": "1"}),
            ("matrix", {"case": "Q01"}),
            ("matrix", {"build": "abc"}),
            ("report", {"session": "x"}),
            ("context", {"task": "1.1", "previous": "old"}),
            ("readiness", {"section": "qa"}),
            ("action", {"action": "implement", "build": "B7"}),
            ("handoff", {"task": "1.1", "proposed": "1.1"}),
        ]:
            with self.subTest(op=op, opts=opts), self.assertRaises(ValueError):
                validate("execute", dict(operation=op, change="demo", **opts))

    def test_report_and_criteria(self):
        self.assertFalse(self.view("report", case="unknown")["complete"])
        self.assertIn("\n", self.view()["rows"][0]["criteria"])
        self.assertNotIn("\\n", self.view()["rows"][0]["criteria"])

    def test_real_cli_and_reader(self):
        import shutil
        import subprocess
        import sys

        from spydell.core import Reader
        from spydell.state import Project

        if not shutil.which("openspec"):
            self.skipTest("OpenSpec CLI")
        self.write(".openspec.yaml", "schema: spec-driven\n")
        self.write("proposal.md", "## Why\nRetry.\n## What Changes\nStore data.\n")
        self.write("design.md", "# Details\nOne record.")
        self.records["revision"] = revision(self.directory)
        self.json.write_text(json.dumps(self.records))
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        reader = Reader(Project(self.root))

        def cli(*args):
            return subprocess.check_output(
                [
                    sys.executable,
                    "-m",
                    "spydell",
                    "--root",
                    str(self.root),
                    "check",
                    *args,
                    "--change",
                    "demo",
                ],
                text=True,
            )

        for op, opts in [
            ("context", {"task": "1.1"}),
            ("handoff", {"task": "1.10", "goal": "Recover orders", "criterion": "Once"}),
            ("report", {"case": "retry", "build": "B7"}),
            ("matrix", {"task": "1.1"}),
        ]:
            args = [v for k, t in opts.items() for v in ("--" + k, t)]
            expected = reader.call("execute", dict(operation=op, change="demo", **opts))
            self.assertEqual(json.loads(cli(op, *args)), expected)
            self.assertTrue(expected["complete"], expected)
            if op != "matrix":
                self.assertIn("формальная", expected["evidence_scope"])
        self.assertIn("logs/retry", cli("report", "--markdown", "--build", "B7"))
        self.assertIn("формальная", cli("report", "--markdown", "--build", "B7"))
        self.assertIn("Retry", cli("matrix", "--markdown"))
        self.assertTrue(
            json.loads(cli("coverage", "--build", "B7"))["evidence_complete"]
        )
        self.assertIn("формальная", json.loads(cli("coverage"))["evidence_scope"])
        self.assertFalse(
            json.loads(cli("coverage", "--build", "B8"))["evidence_complete"]
        )
        self.assertEqual(
            before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        )

    def test_build_verification_in_both_actions(self):
        from unittest.mock import patch

        from spydell.actions import check
        from spydell.state import Snapshot

        state = Snapshot(
            self.directory,
            "spydell",
            {"artifacts": []},
            {"taskTrackingConfigured": True},
            True,
        )
        with patch(
            "spydell.actions.assess",
            side_effect=lambda *a, **kw: {
                "cli": "all_done",
                "issues": [],
                "blockers": {},
                "revision": self.rev,
            },
        ):
            for action in ("verify", "finish"):
                self.assertTrue(check(state, action, build="B7")["evidence_complete"])
                self.assertFalse(check(state, action, build="B8")["evidence_complete"])
                no_build = check(state, action)
                self.assertFalse(no_build["evidence_complete"])
                self.assertIn("Не указана проверяемая сборка", str(no_build["evidence_issues"]))

    def test_real_stdio_operations(self):
        import asyncio
        import os
        import shutil
        import sys

        if not shutil.which("openspec"):
            self.skipTest("OpenSpec CLI")
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError:
            self.skipTest("MCP SDK")
        self.write(".openspec.yaml", "schema: spec-driven\n")
        self.write("proposal.md", "## Why\nRetry.\n## What Changes\nStore data.\n")
        self.write("design.md", "# Details\nOne record.")
        self.records["revision"] = revision(self.directory)
        self.json.write_text(json.dumps(self.records))
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        async def run():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "spydell", "--root", str(self.root), "mcp"],
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
                await client.initialize()
                self.assertEqual(
                    {t.name for t in (await client.list_tools()).tools},
                    {"ask", "execute"},
                )

                async def query(op, **kw):
                    response = await client.call_tool(
                        "execute", dict(change="demo", operation=op, **kw)
                    )
                    self.assertFalse(response.isError, response)
                    return json.loads(response.content[0].text)

                options = {"task": "1.1", "session": "live", "recipient": "lead"}
                first = await query("context", **options)
                self.assertTrue(first["complete"])
                again = await query("context", previous=first["version"], **options)
                self.assertEqual(again["mode"], "unchanged")
                self.assertFalse((await query("handoff", task="1.10"))["authorized"])
                self.assertEqual(len((await query("matrix"))["rows"]), 2)
                self.assertTrue(
                    (await query("report", build="B7"))["evidence_complete"]
                )
                self.assertFalse(
                    (await query("coverage", build="old"))["evidence_complete"]
                )

        asyncio.run(run())
        self.assertEqual(
            before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        )

    def test_code_example_in_scenario_is_preserved(self):
        self.spec.write_text(
            self.spec.read_text().replace(
                "defer", "defer\n```\n#### Scenario: Fake\nresult=42\n```"
            )
        )
        r = self.view()
        self.assertIn("result=42", r["rows"][0]["criteria"])
        self.assertEqual(len(r["rows"]), 1)
