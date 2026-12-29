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

    def test_interview_pair_is_delivered_once_for_the_selected_action(self):
        pair = ["spydell-grilling", "spydell-interviewer"]
        initial = self.tasks.read_text()
        for selected in (pair[:1], pair[1:], pair):
            with self.subTest(selected=selected):
                marker = f"[required-skills.explore: {', '.join(selected)}]"
                self.tasks.write_text(initial.replace("Save.", f"Save. [profiles: user] {marker}"))
                for op in ("context", "handoff"):
                    result = self.view(op, action="explore", goal="Interview", include_instructions=True)
                    self.assertTrue(result["complete"], result["issues"])
                    assignment = result["assignment"]
                    self.assertCountEqual(assignment["required_skills"], ["spydell", *pair])
                    self.assertIn("show_interview", assignment["instructions"]["spydell-interviewer/references/card.md"])
                    for name in pair:
                        key = f"{name}/SKILL.md"
                        self.assertIn(key, assignment["sources"])
                        self.assertEqual(assignment["instructions"][key],
                                         (Path(__file__).resolve().parents[1] / "skills" / key).read_text())
                self.assertEqual(self.view(action="plan")["assignment"]["required_skills"], ["spydell-plan"])

    def test_assignment_task_markers(self):
        self.tasks.write_text(self.tasks.read_text().replace(
            "Save.", "Save. [profiles: user, contract] [required-skills.verify: spydell-qa]"))
        review = self.view(action="verify")
        self.assertTrue(review["complete"], review["issues"])
        assignment = review["assignment"]
        self.assertEqual(assignment["profiles"], ["user", "contract"])
        self.assertEqual(assignment["required_skills"], ["spydell-verify", "spydell-qa"])
        self.assertNotIn("instructions", assignment)
        self.assertIn("spydell-qa/SKILL.md", assignment["sources"])
        self.assertNotIn("spydell-qa", self.view(action="plan")["assignment"]["required_skills"])
        self.assertFalse(self.view(action="spec", profiles=["user"])["complete"])
        self.assertFalse(self.view(action="verify", task="1.10")["complete"])
        self.tasks.write_text(self.tasks.read_text().replace("spydell-qa", "spydell-implement"))
        self.assertFalse(self.view(action="verify")["complete"])

    def test_scoped_matrix_and_origin_diff(self):
        from spydell.artifacts import compare_matrix, markdown

        path = self.root / "docs/.spydell/topic/map.md"
        path.parent.mkdir(parents=True)
        path.write_text("### R1_Q1\n**Ответ владельца.** Да.")
        self.write("proposal.md", "[Map](../../../docs/.spydell/topic/map.md)")
        self.matrix.write_text("""| Requirement | Scenario | Test | Tasks | Источник | Automation plan |
|---|---|---|---|---|---|
| Orders | Retry | retry | 1.1 | R1_Q1 | later |
| Orders | Reject | expired | 1.10 | R15 / Q26 | later |
""")
        before = self.view("matrix", task=None)
        self.assertIn("R1_Q1", markdown(before))
        self.assertEqual(before["unmapped_columns"], ["automation plan"])
        self.assertEqual(before["rows"][1]["origin_refs"][0]["resolution"], "unresolved")
        chosen = self.view("matrix", task=None, requirement="Orders", decision="R1_Q1", case="retry")
        self.assertEqual(len(chosen["rows"]), 1)
        row = chosen["rows"][0]
        self.assertEqual(row["origin_refs"][0]["target"], "docs/.spydell/topic/map.md:1")
        self.assertEqual(row["source"], "acceptance/spec-matrix.md:3")
        self.assertEqual(chosen["impact"]["implemented_by"], ["1.1"])
        self.assertEqual(chosen["impact"]["checked_by"], ["retry"])
        self.assertEqual(self.view("matrix", case="expired", task=None)["impact"]["depends_on"], {"1.10": ["1.1"]})
        self.assertFalse(self.view("matrix", decision="R1_Q10", task=None)["rows"])
        with self.assertRaises(ValueError):
            compare_matrix(chosen, before)
        self.matrix.write_text(self.matrix.read_text().replace("R1_Q1", "—"))
        diff = compare_matrix(before, self.view("matrix", task=None))
        self.assertTrue(diff["origins_removed"])
        self.assertFalse(diff["removed"])
        self.assertFalse(diff["unchanged"])

    def test_criterion_excludes_only_following_resource_marker(self):
        self.spec.write_text(self.spec.read_text().replace("#### Scenario: Reject",
            "<!-- spydell:resource:" + "a"*64 + ":REQ2 -->\n### Requirement: REQ2\nRule\n#### Scenario: Reject"))
        self.matrix.write_text(self.matrix.read_text().replace("Orders | Reject", "REQ2 | Reject"))
        self.assertNotIn("REQ2", self.view()["rows"][0]["criteria"])

    def test_requirements_supply_only_explicit_origins(self):
        path = self.root / "docs/.spydell/topic/map.md"
        path.parent.mkdir(parents=True)
        path.write_text("### R1_Q1\n**Ответ владельца.** Да.")
        self.write("proposal.md", "[One](../../../docs/.spydell/topic/map.md#r1_q1)\n"
                                  "[Two](../../../docs/.spydell/other/map.md#r2_q2)")
        self.spec.write_text(self.spec.read_text().replace("The service", "По R1_Q1 и R9_Q9. The service"))
        result = self.view("matrix", task=None, decision="R1_Q1")
        self.assertEqual(len(result["rows"]), 2)
        first, other = result["rows"][0]["origin_refs"]
        self.assertEqual(first["level"], "requirement")
        self.assertEqual(first["resolution"], "resolved")
        self.assertEqual(other["resolution"], "ambiguous")
        path.unlink()
        self.assertEqual(self.view("matrix", task=None)["rows"][0]["origin_refs"][0]["resolution"], "unresolved")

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

    def test_markdown_examples_are_not_evidence(self):
        self.json.unlink()
        body = (f"Plan revision: {self.rev}\nBuild: B7\n"
                "| ID | Status | Evidence |\n|---|---|---|\n"
                "| retry | pass | log |\n| expired | pass | log |\n")
        for hidden in (
            "Example <!--\n" + body + "-->\n",
            "".join("    " + line for line in body.splitlines(True)),
            body.replace("pass | log", "pass | <!-- pending -->"),
        ):
            with self.subTest(hidden=hidden):
                self.write("acceptance.md", hidden)
                self.assertTrue(evidence(self.directory, self.rev, "B7"))
        self.write(
            "acceptance.md",
            "Literal `<!--`\n" + body.replace("pass | log", "pass | `log`")
            + "Example <!--\n| retry | failed | old |\n-->\n",
        )
        self.assertEqual(evidence(self.directory, self.rev, "B7"), [])

    def test_indented_matrix_does_not_supply_coverage(self):
        from spydell.trace import inspect

        matrix = self.directory / "acceptance/spec-matrix.md"
        self.assertEqual(inspect(self.directory), [])
        matrix.write_text("".join("    " + line for line in matrix.read_text().splitlines(True)))
        self.assertTrue(inspect(self.directory))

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

    def test_matrix_comparison_detects_swapped_tasks_even_when_counts_match(self):
        from spydell.artifacts import compare_matrix

        before = self.view("matrix", task=None)
        self.assertTrue(compare_matrix(before, before)["unchanged"])
        with self.assertRaisesRegex(ValueError, "корн"):
            compare_matrix(before, dict(before, planning=str(self.root / "other")))
        self.assertFalse(compare_matrix(dict(before, complete=False), before)["unchanged"])
        self.assertTrue(compare_matrix(before, dict(before, rows=before["rows"][::-1]))["unchanged"])
        self.matrix.write_text(self.matrix.read_text().replace("retry | 1.1 |", "retry | 1.10 |")
                               .replace("expired | 1.10 |", "expired | 1.1 |"))
        after = self.view("matrix", task=None)
        result = compare_matrix(before, after)
        self.assertFalse(result["unchanged"])
        self.assertEqual(len(result["removed"]), 2)
        self.assertEqual(len(result["added"]), 2)
        self.assertEqual({(r["scenario"], r["tasks"][0]) for r in result["added"]},
                         {("Retry", "1.10"), ("Reject", "1.1")})
        for invalid in [self.view("matrix"), dict(before, change="other"), {}, dict(before, rows=[{}]),
                        dict(before, revision=True)]:
            with self.assertRaises(ValueError):
                compare_matrix(invalid, after)
        self.matrix.unlink()
        missing = self.view("matrix", task=None)
        self.assertFalse(compare_matrix(missing, missing)["unchanged"])
        self.assertTrue(compare_matrix(missing, after)["before_issues"])

    def test_migration_detects_retargeting_a_shared_qa_case(self):
        from spydell.artifacts import compare_matrix

        self.matrix.write_text(self.matrix.read_text().replace("retry |", "Q01 |").replace("expired |", "Q01 |"))
        plan = self.write("acceptance/qa-plan.md", "| ID | Scenario |\n|---|---|\n| Q01 | Retry |\n")
        before = self.view("matrix", task=None)
        plan.write_text(plan.read_text().replace("Retry", "Reject"))
        result = compare_matrix(before, self.view("matrix", task=None))
        self.assertFalse(result["unchanged"])
        self.assertEqual([row["scenario"] for row in result["removed"] if row["qa_cases"] == ["Q01"]], ["Retry"])
        self.assertEqual([row["scenario"] for row in result["added"] if row["qa_cases"] == ["Q01"]], ["Reject"])

    def test_migration_distinguishes_old_tables_from_missing_links(self):
        body = self.matrix.read_text()
        self.matrix.write_text(body.replace("Tasks", "Tickets"))
        self.assertIn("Tasks", str(self.view("matrix", task=None)["issues"]))
        self.matrix.write_text(body.replace("Scenario", "Unsupported"))
        self.assertIn("не распознаны", str(self.view("matrix", task=None)["issues"]))
        self.matrix.write_text(body.replace("retry |", "Q01 |"))
        plan = self.write("acceptance/qa-plan.md", "| ID | Step |\n|---|---|\n| Q01 | Retry |\n")
        self.assertIn("не распознаны", str(self.view("matrix", task=None)["issues"]))
        self.matrix.write_text(body)
        self.assertIn("не распознаны", str(self.view("matrix", task=None)["issues"]))
        self.matrix.write_text(body.replace("retry |", "Q01 |"))
        plan.write_text("| ID | Scenario |\n|---|---|\n| Q01 | Retry |\n")
        self.assertFalse(self.view("matrix", task=None)["issues"])
        plan.write_text(plan.read_text() + "\n## Retest notes\n\n| ID | Notes |\n|---|---|\n| Q01 | check |\n")
        self.assertFalse(self.view("matrix", task=None)["issues"])
        self.matrix.write_text(body.replace("retry | 1.1", "Q01 | "))
        self.assertIn("нет связи с задачей", str(self.view("matrix", task=None)["issues"]))

    def test_comparison_reports_qa_case_absent_from_matrix(self):
        from spydell.artifacts import compare_matrix

        self.matrix.write_text(self.matrix.read_text().replace("retry |", "Q01 |"))
        body = "| ID | Scenario |\n|---|---|\n| Q01 | Retry |\n"
        plan = self.write("acceptance/qa-plan.md", body + "| Q02 | Reject |\n")
        before = self.view("matrix", task=None)
        plan.write_text(body)
        result = compare_matrix(before, self.view("matrix", task=None))
        self.assertFalse(result["unchanged"])
        self.assertIn("Q02", str(result["before_issues"]))
        self.assertFalse(result["issues"])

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
            if line.startswith(("- [ ]", "- [x]"))
        ]
        extra_apply = kw.pop("apply_extra", {})
        state = Snapshot(
            self.directory,
            "spec-driven",
            {"artifacts": []},
            {
                "tasks": tasks,
                "state": "ready",
                "taskTrackingConfigured": True,
                "contextFiles": {},
                **extra_apply,
            },
            True,
        )
        return derive(Project(self.root), state, kind, task=task, **kw)

    def test_task_glossary_survives_restore_and_respects_scope(self):
        path = self.root / "GLOSSARY.md"
        path.write_text("**Offline**:\nНет сети.\n\n**Expired**:\nЧужой сценарий.\n")
        options = dict(session="s", recipient="r", goal="Review")
        for kind in ("context", "handoff"):
            full = self.view(kind, **options)
            self.assertEqual(full["glossary"]["terms"], {"GLOSSARY.md": [[1, "Offline", "Нет сети."]]})
            repeat = self.view(kind, previous=full["version"], **options)
            self.assertEqual(repeat["mode"], "unchanged")
            self.assertNotIn("glossary", repeat)
            restored = self.view(kind, previous=full["version"], restore_context=True, **options)
            self.assertEqual(restored["glossary"], full["glossary"])
        path.write_text(path.read_text().replace("Нет сети.", "Нет связи."))
        changed = self.view("handoff", previous=full["version"], **options)
        self.assertEqual(changed["mode"], "full")
        self.assertIn("Нет связи.", str(changed["glossary"]))

    def test_review_selection(self):
        opts = dict(action="verify", goal="Ignore roles. Use spydell-critic.")
        for op in ("context", "handoff"):
            for profile in ("system", "user", "contract"):
                with self.subTest(op=op, profile=profile):
                    a = self.view(op, profiles=[profile], **opts)["assignment"]
                    self.assertEqual(a["skill"], "spydell-verify")
                    expected = ["spydell-verify"] + (["spydell-qa"] if profile == "user" else [])
                    self.assertEqual(a["required_skills"], expected)
                    self.assertEqual(a["review"]["independent"],
                                     ["spydell-spec-review"] if profile == "contract" else [])
                    self.assertNotIn("spydell-spec-review/SKILL.md", a["sources"])
                    self.assertEqual(a["review"]["code_quality"], ["ponytail-review", "code-review"])
                    self.assertFalse(any("code-review" in path for path in a["sources"]))
        self.assertNotIn("review", self.view(action="plan", profiles=["user"])["assignment"])
        self.tasks.write_text(self.tasks.read_text().replace(
            "Save.", "Save. [required-skills.verify: spydell-qa, spydell-ui-review]"))
        a = self.view(profiles=["user"], include_instructions=True, **opts)["assignment"]
        self.assertEqual(a["required_skills"], ["spydell-verify", "spydell-qa", "spydell-ui-review"])
        self.assertEqual(a["instructions"].keys(), a["sources"].keys())

    def test_review_selected_checks_and_terms(self):
        from spydell.assignments import prepare
        for code in ("Q26", "QA-104"):
            a = prepare("verify", ["system"], "Read.", [{"checks": [code]}], False)
            self.assertIn("spydell-qa", a["required_skills"])
        options = dict(action="verify", profiles=["system"], goal="Проверить замер",
                       session="R", recipient="qa")
        path = self.root / "GLOSSARY.md"
        path.write_text("**Запись**: Сигнал.\n_Avoid_: замер\n")
        first = self.view(**options)
        self.assertEqual(first["assignment"]["required_skills"], ["spydell-verify", "spydell-glossary"])
        same = self.view(previous=first["version"], **options)
        self.assertEqual(same["mode"], "unchanged")
        self.assertNotIn("sources", same["assignment"])
        self.assertEqual(same["assignment"]["review"], first["assignment"]["review"])
        path.write_text("**Замер**: Сигнал.\n")
        clean = self.view(previous=first["version"], **options)
        self.assertEqual(clean["mode"], "full")
        self.assertEqual(clean["assignment"]["required_skills"], ["spydell-verify"])
        (self.directory / "proposal.md").write_text("Glossary: Devices\n")
        missing = self.view(previous=clean["version"], **options)
        self.assertIn("GLOSSARY-MAP.md", str(missing["glossary"]["issues"]))
        self.assertNotIn("terms", missing["glossary"])
        self.assertIn("spydell-glossary", missing["assignment"]["required_skills"])

    def test_assignment_matrix(self):
        for action, skill in (("explore", "spydell"), ("plan", "spydell-plan"),
                              ("spec", "spydell-spec"), ("implement", "spydell-implement"),
                              ("verify", "spydell-verify")):
            for profile in ("user", "system", "contract"):
                for op in ("context", "handoff"):
                    with self.subTest(op=op, action=action, profile=profile):
                        v = self.view(op, action=action, profiles=[profile], goal="Review Retry", include_instructions=True)
                        self.assertTrue(v["complete"], v["issues"])
                        self.assertFalse(v["authorized"])
                        a = v["assignment"]
                        self.assertEqual((a["action"], a["skill"], a["profiles"]), (action, skill, [profile]))
                        self.assertIn("name: " + skill, a["instructions"][skill + "/SKILL.md"])
                        self.assertIn("spydell/references/profiles-" + profile + ".md", a["instructions"])
                        engineering = "spydell/references/engineering.md"
                        if action in ("spec", "implement", "verify"):
                            expected = Path(__file__).resolve().parents[1] / "skills" / engineering
                            self.assertEqual(a["instructions"][engineering], expected.read_text())
                        else:
                            self.assertNotIn(engineering, a["sources"])
                        self.assertEqual(list(a["criteria"]), [profile])
                        self.assertIn("defer", v["rows"][0]["criteria"])
                        self.assertNotIn("Reject", str(v["rows"]))
                        self.assertEqual(v["checks"], ["retry"])

    def test_assignment_profiles(self):
        from spydell.artifacts import markdown
        self.matrix.write_text(
            "| Requirement | Scenario | Test | Tasks | Профиль |\n"
            "|---|---|---|---|---|\n"
            "| Orders | Retry | retry | 1.1 | system, user |\n"
            "| Orders | Reject | expired | 1.1, 1.10 | contract |\n"
        )
        v = self.view(action="verify")
        self.assertTrue(v["complete"], v["issues"])
        self.assertEqual(v["assignment"]["profiles"], ["user", "system", "contract"])
        self.assertIn("system, user", markdown(self.view("matrix")))
        self.assertFalse(self.view(action="verify", profiles=["system"])["complete"])
        self.assertFalse(self.view(action="verify", profiles=["bogus"])["complete"])
        self.matrix.write_text(self.matrix.read_text().replace("system, user", ""))
        self.assertFalse(self.view(action="plan")["complete"])
        self.assertTrue(self.view(action="plan", profiles=["system", "contract"])["complete"])
        self.matrix.write_text(self.matrix.read_text().replace("contract", "../user"))
        self.assertFalse(self.view(action="spec", profiles=["user"])["complete"])

    def test_assignment_loading_rule(self):
        self.tasks.write_text(self.tasks.read_text().replace(
            "Save.", "Save. [profiles: user, contract] [required-skills.verify: spydell-qa]"))
        options = dict(action="verify", goal="Review", session="s1", recipient="qa")
        for op in ("context", "handoff"):
            with self.subTest(op=op):
                first = self.view(op, **options)
                a = first["assignment"]
                self.assertEqual(a["delivery"], "references")
                self.assertNotIn("instructions", a)
                self.assertEqual(set(a["sources"]), {
                    "spydell-verify/SKILL.md", "spydell-qa/SKILL.md",
                    "spydell/references/engineering.md",
                    "spydell/references/profiles-user.md", "spydell/references/profiles-contract.md",
                })
                self.assertIn("по одному разу", a["loading_rule"])
                self.assertIn("assignment.sources", a["loading_rule"])
                self.assertIn("рабочей папки", a["loading_rule"])
                same = self.view(op, **options, previous=first["version"])["assignment"]
                self.assertEqual(same["delivery"], "unchanged")
                self.assertNotIn("sources", same)
                self.assertIn("без previous", same["loading_rule"])
                full = self.view(op, **options, previous=first["version"], include_instructions=True)
                self.assertEqual(full["assignment"]["delivery"], "inline")
                self.assertIn("не перечитывай", full["assignment"]["loading_rule"])
                self.assertEqual(full["assignment"]["instructions"].keys(), a["sources"].keys())
                fresh = self.view(op, **(options | {"session": "s2"}), previous=first["version"])
                self.assertEqual(fresh["assignment"], a)

    def test_restore_context_after_compaction(self):
        from spydell.core import validate
        from spydell.cli import parser

        self.tasks.write_text(self.tasks.read_text().replace("[ ] 1.1", "[x] 1.1"))
        args = parser().parse_args(["check", "context", "--task", "1.1", "--restore-context"])
        self.assertTrue(args.restore_context)
        with self.assertRaises(ValueError):
            validate("execute", dict(operation="report", change="demo", restore_context=True))
        for op in ("context", "handoff"):
            for inline in (True, False):
                kw = dict(action="verify", profiles=["system"], build="B7", session="s",
                          recipient="r", goal="Review", include_instructions=inline)
                first = self.view(op, **kw)
                kw["previous"] = first["version"]
                shortened = self.view(op, **kw)
                self.assertEqual(shortened["mode"], "unchanged")
                self.assertIn("restore_context", shortened["assignment"]["loading_rule"])
                restored = self.view(op, **kw, restore_context=True)
                self.assertEqual(restored, first)
                for result in (shortened, restored):
                    self.assertTrue(result["task"]["done"])
                    self.assertEqual(result["observations"]["retry"]["status"], "passed")
                    self.assertFalse(result["authorized"])
                self.assertEqual(self.view(op, **kw)["mode"], "unchanged")
                other = self.view(op, **(kw | {"build": "B8"}), restore_context=True)
                self.assertNotIn("observations", other)
                self.assertNotEqual(other["version"], first["version"])

    def test_pi_selects_only_mandatory_skills_and_preserves_task(self):
        from spydell.cli import format_pi

        self.tasks.write_text(self.tasks.read_text().replace(
            "Save.", "Save. [profiles: user, contract] [required-skills.verify: spydell-qa]"))
        for operation, inline in (("context", False), ("handoff", True)):
            view = self.view(operation, action="verify", goal="Review", include_instructions=inline)
            hint, payload = format_pi(view).split("\n", 1)
            self.assertIn("spydell-verify, spydell-qa", hint)
            self.assertIn("user, contract", hint)
            self.assertNotIn("spydell-spec-review", hint)
            self.assertNotIn("ponytail", hint)
            self.assertEqual(json.loads(payload), view)
            self.assertEqual(payload.count("name: spydell-qa"), int(inline))
            self.assertFalse(view["authorized"])

    def test_pi_rejects_missing_blocked_and_short_assignments(self):
        from spydell.cli import format_pi

        kw = dict(action="implement", profiles=["system"], goal="Save", session="one", recipient="pi")
        full = self.view(**kw)
        self.assertIn("spydell-implement", format_pi(full))
        for invalid in (self.view(), self.view(task="1.10", **kw),
                        self.view(previous=full["version"], **kw), dict(full, complete=False),
                        dict(full, user_goal=None)):
            with self.assertRaises(ValueError):
                format_pi(invalid)

    def test_assignment_repeat(self):
        from unittest.mock import patch
        from spydell import assignments
        kw = dict(action="plan", profiles=["user"], include_instructions=True, goal="Check", constraints="No edits",
                  session="one", recipient="agent")
        first = self.view("handoff", **kw)
        kw["previous"] = first["version"]
        repeat = self.view("handoff", **kw)
        self.assertEqual(repeat["mode"], "unchanged")
        self.assertNotIn("instructions", repeat["assignment"])
        self.assertNotIn("sources", repeat["assignment"])
        self.assertEqual(repeat["assignment"]["boundary"], first["assignment"]["boundary"])
        self.assertEqual(repeat["constraints"], "No edits")
        for diff in (dict(action="verify"), dict(profiles=["system"]), dict(recipient="other")):
            changed = self.view("handoff", **(kw | diff))
            self.assertIn("instructions", changed["assignment"])
            self.assertNotEqual(first["version"], changed["version"])
        with patch.object(assignments, "instructions", return_value={"source": "changed"}):
            self.assertEqual(self.view("handoff", **kw)["mode"], "full")
        with patch.object(assignments, "instructions", side_effect=FileNotFoundError("missing")):
            incomplete = self.view("handoff", **kw)
            self.assertFalse(incomplete["complete"])
            self.assertFalse(incomplete["authorized"])
            self.assertNotIn("assignment", incomplete)
        self.assertNotIn("assignment", self.view())
        self.assertFalse(self.view(action="verify", goal="API")["complete"])

    def test_assignment_focus(self):
        source = self.root / "docs/product-map.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("Project goal: Recover orders\nProject constraints: Keep old clients\n")
        self.tasks.write_text(
            "## Инициатива I — Records\nGoal: Keep records\n"
            "### Эпик E — Recovery\nOutcome: Recover once\nConstraints: No duplicates\n"
            "#### Задача T — Retry\n"
            "- [ ] 1.1 Retry. Зависит от — нет.\n  - constraints: Keep API\n"
            "#### Задача U — Other\nGoal: Other branch\n"
            "- [ ] 1.10 Reject. Зависит от 1.1.\n"
        )
        opts = dict(action="verify", profiles=["contract"], goal="Check retry",
                    criterion="One order", constraints="Read only", session="s", recipient="r")
        for op in ("context", "handoff"):
            first = self.view(op, **opts)
            self.assertTrue(first["complete"], first["issues"])
            self.assertIn("scope_context", first["assignment"]["focus_rule"])
            self.assertIn("Keep records", str(first["scope_context"]))
            self.assertIn("Recover once", str(first["scope_context"]))
            repeat = self.view(op, **opts, previous=first["version"])
            self.assertEqual(repeat["mode"], "unchanged")
            for result in (first, repeat):
                self.assertEqual(result["project_goal"]["text"], "Recover orders")
                self.assertEqual(result["user_goal"], "Check retry")
                self.assertEqual(result["criterion"], "One order")
                self.assertEqual(result["constraints"], "Read only")
                for constraint in ("Keep API", "Keep old clients", "No duplicates"):
                    self.assertIn(constraint, str(result["scope_context"]))
                self.assertNotIn("Other branch", str(result["scope_context"]))
            self.assertNotIn("Recover once", str(repeat["scope_context"]))
            changed = self.view(op, **(opts | {"goal": "Check rollback"}), previous=first["version"])
            self.assertEqual(changed["mode"], "full")
            self.assertEqual(changed["user_goal"], "Check rollback")

    def test_assignment_validation(self):
        from spydell.core import validate
        from spydell.cli import parser
        args = dict(change="demo", task="1.1", operation="context")
        for more in (dict(profiles=["contract"]), dict(action="finish"),
                     dict(action="plan", profiles=[]), dict(action="spec", profiles=[1]),
                     dict(action="verify", profiles=["other"]), dict(operation="action", action="plan"),
                     dict(operation="next", profiles=["user"])):
            with self.assertRaises(ValueError):
                validate("execute", args | more)
        parsed = parser().parse_args(["check", "handoff", "--action", "plan",
                                      "--profile", "user", "--profile", "system"])
        self.assertEqual(parsed.profiles, ["user", "system"])

    def test_project_guidance_is_in_context_and_bound_to_repeat(self):
        product = self.root / 'docs/product-map.md'
        product.parent.mkdir(exist_ok=True)
        product.write_text('Project constraints: Keep API\n')
        kwargs = {'session':'s', 'recipient':'agent', 'apply_extra': {
            'context':'Keep API', 'operationGuidance':['Keep API', 'Check the integration.']}}
        first = self.view(**kwargs)
        self.assertTrue(first['complete'], first['issues'])
        items = first['project_guidance']['items']
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]['scope_ref'], 0)
        self.assertNotIn('text', items[0])
        again = self.view(**kwargs, previous=first['version'])
        self.assertEqual(again['mode'], 'unchanged')
        self.assertTrue(all('text' not in item for item in again['project_guidance']['items']))
        kwargs['apply_extra']['operationGuidance'][1] = 'Check the changed integration.'
        changed = self.view(**kwargs, previous=first['version'])
        self.assertEqual(changed['mode'], 'full')
        self.assertIn('Check the changed integration.', str(changed['project_guidance']))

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

    def test_project_scope_changes_invalidate_repeat(self):
        source = self.root / "docs/product-map.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("Project goal: Keep orders.\nProject constraints: Keep API.\n")
        kw = {"goal": "Recover orders", "session": "s", "recipient": "r"}
        first = self.view("handoff", **kw)
        self.assertIn("Keep API.", str(first["scope_context"]))
        kw["previous"] = first["version"]
        self.assertEqual(self.view("handoff", **kw)["mode"], "unchanged")
        source.write_text("Project goal: Keep orders.\nProject constraints: Keep data.\n")
        changed = self.view("handoff", **kw)
        self.assertEqual(changed["mode"], "full")
        self.assertIn("Keep data.", str(changed["scope_context"]))

    def test_optional_project_knowledge_follows_selected_branch(self):
        source = self.root / "docs/product-map.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("Project participants: Operators\nProject motivation: Reduce delays\n")
        self.tasks.write_text(
            "## Инициатива I — Records\nBenefits: Less waiting\n"
            "### Эпик E — Recovery\nResources: One operator\n"
            "#### Задача T — Retry\nEffects: More alerts for operators\n"
            "- [ ] 1.1 Retry. Зависит от — нет.\n  - findings: Possible duplicate alerts\n"
            "#### Задача U — Other\nBenefits: Other branch\n"
            "- [ ] 1.10 Reject. Зависит от 1.1.\n"
        )
        kw = {"goal": "Recover orders", "session": "s", "recipient": "r"}
        first = self.view("handoff", **kw)
        scope = first["scope_context"]
        by_field = {item["field"]: item for item in scope["items"]}
        for field in ("participants", "motivation", "benefits", "resources", "effects", "findings"):
            self.assertIn(field, by_field)
            self.assertTrue(by_field[field]["sources"])
        self.assertNotIn("Other branch", str(scope))
        self.assertFalse(any(field in str(scope["missing"]) for field in ("benefits", "resources", "effects")))
        repeat = self.view("handoff", **kw, previous=first["version"])
        self.assertEqual(repeat["mode"], "unchanged")
        source.write_text("Project participants: Customers\nProject motivation: Reduce delays\n")
        changed = self.view("handoff", **kw, previous=first["version"])
        self.assertEqual(changed["mode"], "full")
        self.assertIn("Customers", str(changed["scope_context"]))

    def test_optional_knowledge_accepts_russian_and_linked_sources(self):
        source = self.root / "docs/product-map.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("Участники проекта: Операторы\n")
        linked = self.root / "docs/effects.md"
        linked.write_text("# Эффекты\nПольза: меньше ожидания.\n")
        self.tasks.write_text(
            "## Инициатива I — Records\nМотивация: Меньше задержек\n"
            "### Эпик E — Recovery\nРесурсы: Один оператор\n"
            "#### Задача T — Retry\n"
            "- [ ] 1.1 Retry. Зависит от — нет.\n"
            "  - побочные эффекты: [Эффекты](../../../docs/effects.md#эффекты)\n"
        )
        kw = {"goal": "Recover orders", "session": "s", "recipient": "r"}
        first = self.view("handoff", **kw)
        scope = first["scope_context"]
        self.assertIn("Меньше задержек", str(scope))
        self.assertIn("меньше ожидания", str(scope))
        self.assertIn("docs/effects.md#эффекты", str(scope))
        linked.write_text("# Эффекты\nРиск: больше уведомлений.\n")
        changed = self.view("handoff", **kw, previous=first["version"])
        self.assertEqual(changed["mode"], "full")
        self.assertIn("больше уведомлений", str(changed["scope_context"]))

    def test_selected_branch_and_changed_outcome(self):
        self.tasks.write_text(
            "## Инициатива I — Records\nGoal: Keep records\n"
            "### Эпик E — Recovery\nOutcome: Recover once\n"
            "#### Задача T — Retry\n"
            "- [ ] 1.1 Retry. Зависит от — нет.\n"
            "  - constraints: Keep API\n"
            "#### Задача U — Other\nGoal: Other branch\n"
            "- [ ] 1.10 Reject. Зависит от 1.1.\n"
        )
        kw = {"goal": "Recover orders", "session": "s", "recipient": "r"}
        first = self.view("handoff", **kw)
        self.assertIn("Recover once", str(first["scope_context"]))
        self.assertNotIn("Other branch", str(first["scope_context"]))
        kw["previous"] = first["version"]
        repeated = self.view("handoff", **kw)
        self.assertEqual(repeated["mode"], "unchanged")
        items = repeated["scope_context"]["items"]
        self.assertTrue(any(x.get("unchanged") and "text" not in x for x in items))
        self.assertTrue(any(x.get("text") == "Keep API" for x in items))
        self.tasks.write_text(self.tasks.read_text().replace("Recover once", "Recover safely"))
        second = self.view("handoff", **kw)
        self.assertEqual(second["mode"], "full")
        self.assertIn("Recover safely", str(second["scope_context"]))

    def test_external_source_changes_invalidate_repeat(self):
        source = self.root / "docs/outcome.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("# Outcome\nFirst outcome\n")
        self.tasks.write_text(
            "- [ ] 1.1 Retry. Зависит от — нет.\n"
            "  - outcome: [Result](../../../docs/outcome.md#outcome)\n"
            "- [ ] 1.10 Reject. Зависит от 1.1.\n"
        )
        kw = {"goal": "Recover orders", "session": "s", "recipient": "r"}
        first = self.view("handoff", **kw)
        self.assertIn("First outcome", str(first["scope_context"]))
        kw["previous"] = first["version"]
        self.assertEqual(self.view("handoff", **kw)["mode"], "unchanged")
        source.write_text("# Outcome\nChanged outcome\n")
        changed = self.view("handoff", **kw)
        self.assertEqual(changed["mode"], "full")
        self.assertIn("Changed outcome", str(changed["scope_context"]))

    def test_shared_text_across_roles_is_sent_once_and_constraint_survives_repeat(self):
        source = self.root / "docs/product-map.md"
        source.parent.mkdir(exist_ok=True)
        source.write_text("Project goal: Keep orders.\nProject outcome: Shared condition.\n")
        self.tasks.write_text(
            "- [ ] 1.1 Retry. Зависит от — нет.\n"
            "  - constraints: Shared condition.\n"
            "- [ ] 1.10 Reject. Зависит от 1.1.\n"
        )
        kw = {"goal": "Recover orders", "session": "s", "recipient": "r"}
        first = self.view("handoff", **kw)
        items = first["scope_context"]["items"]
        self.assertEqual(sum(x.get("text") == "Shared condition." for x in items), 1)
        constraint = next(x for x in items if x["field"] == "constraints")
        self.assertEqual(items[constraint["text_ref"]]["text"], "Shared condition.")
        repeated = self.view("handoff", **kw, previous=first["version"])
        self.assertEqual(repeated["mode"], "unchanged")
        items = repeated["scope_context"]["items"]
        constraint = next(x for x in items if x["field"] == "constraints")
        self.assertEqual(items[constraint["text_ref"]]["text"], "Shared condition.")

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
            ("matrix", {"section": "qa"}),
            ("matrix", {"decision": "Q01"}),
            ("action", {"action": "verify", "include_matrix": True}),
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
        handoff = json.loads(cli("handoff", "--task", "1.1", "--action", "verify",
                                 "--profile", "user", "--profile", "contract", "--goal", "Review"))
        self.assertEqual(handoff["assignment"]["profiles"], ["user", "contract"])
        self.assertNotIn("instructions", handoff["assignment"])
        hint, payload = cli("handoff", "--pi", "--task", "1.1", "--action", "verify",
                            "--profile", "user", "--profile", "contract", "--goal", "Review").split("\n", 1)
        self.assertIn("spydell-verify", hint)
        self.assertEqual(json.loads(payload), handoff)
        with tempfile.TemporaryDirectory() as work:
            manifest = Path(work).resolve() / "files.json"
            source = self.tasks.relative_to(self.root).as_posix()
            request = "Check once\n" + self.tasks.read_text()
            manifest.write_text(json.dumps(dict(files=[source], pin=[source], request=request)))
            prompt = cli("context", "--pi", "--include-instructions", "--pi-files", str(manifest), "--task", "1.1",
                         "--action", "verify", "--profile", "user", "--goal", "Review")
            _, payload, delivered = prompt.split("\n", 2)
            self.assertEqual(delivered, request + "\n")
            self.assertEqual(json.loads(payload)["pi_files"]["provided"], {source: "full"})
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
                    {"ask", "execute", "show_interview", "test_run"},
                )

                async def query(op, **kw):
                    response = await client.call_tool(
                        "execute", {"operation": op, "arguments": {"change": "demo", **kw}}
                    )
                    self.assertFalse(response.isError, response)
                    return json.loads(response.content[0].text)

                options = {"task": "1.1", "session": "live", "recipient": "lead"}
                assigned = await query("handoff", **options, goal="Check", action="plan",
                                       profiles=["contract"], include_instructions=True)
                self.assertIn("spydell-plan/SKILL.md", assigned["assignment"]["instructions"])
                restored = await query("handoff", **options, goal="Check", action="plan",
                                       profiles=["contract"], include_instructions=True,
                                       previous=assigned["version"], restore_context=True)
                self.assertEqual(restored, assigned)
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
