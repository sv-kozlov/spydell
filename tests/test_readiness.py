import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.readiness import assess, declared_gaps, qa_issues, revision
from spydell.state import Snapshot


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = self.root / "acceptance"
        self.a.mkdir()
        self.qa = self.a / "qa-plan.md"
        self.qa.write_text(
            "QA неприменим — фоновая проверка без взаимодействия с человеком."
        )
        self.review = self.a / "spec-review.md"
        self.data = {
            "state": "ready",
            "taskTrackingConfigured": True,
            "tasks": [
                {
                    "line": i,
                    "description": desc,
                    "done": (i == 1),
                    "sourcePath": str(self.root / "tasks.md"),
                }
                for i, desc in enumerate(
                    [
                        "1.1 Core. Зависит от — нет.",
                        "1.2 Feature. Зависит от 1.1.",
                        "1.3 Metrics. Зависит от — нет.",
                    ],
                    1,
                )
            ],
        }
        self.state = Snapshot(self.root, "spydell", {"artifacts": []}, self.data, True)
        self.sign()
        stub = patch("spydell.trace.inspect", return_value=[])
        stub.start()
        self.addCleanup(stub.stop)

    def sign(self):
        self.review.write_text(
            f"Независимое ревью: готово\nПроверенная редакция: {revision(self.root)}\n"
        )

    def test_typed_required_spec_links_cannot_hide_missing_deltas(self):
        proposal = self.root / "proposal.md"
        for title in ('', ' "spydell:rule"', ' "spydell:req"', ' "other"'):
            with self.subTest(title=title):
                proposal.write_text(f'[спека](specs/missing/spec.md{title})')
                self.assertEqual(declared_gaps(self.root), ["specs/missing/spec.md"])
        for title in (' "spydell:nav"', ' "spydell:evid"'):
            proposal.write_text(f'[спека](specs/missing/spec.md{title})')
            self.assertEqual(declared_gaps(self.root), [])
            proposal.write_text(f'### New Capabilities\n- `missing`\n[спека](specs/missing/spec.md{title})')
            self.assertEqual(declared_gaps(self.root), ["specs/missing/spec.md"])

    def test_scoped_evidence(self):
        result = assess(self.state)
        self.assertIn("1.2", result["ready"])
        self.assertNotIn("1.2", result["candidates"])
        self.assertIn("1.3", result["candidates"])
        self.assertFalse(result["authorized"])

    def test_review_and_predecessor_evidence_use_one_revision_across_languages(self):
        version = revision(self.root)
        english = f"Independent review: pass\nReviewed revision: {version}\n"
        legacy = self.review.read_text()
        for verdict, marker in ((english, "Verified"), (english, "Проверено"), (legacy, "Verified")):
            with self.subTest(verdict=verdict, marker=marker):
                source = verdict + f"{marker} 1.1: {version} [proof](proof.md)\n"
                self.review.write_text(source)
                self.assertIn("1.2", assess(self.state)["candidates"])
                self.assertEqual(self.review.read_text(), source)
        for proof in ("Verified 1.1: stale proof.md", f"Verified 1.1: {version}",
                      f"~~~\nVerified 1.1: {version} proof.md\n~~~"):
            self.review.write_text(english + proof)
            self.assertEqual(assess(self.state)["candidates"], ["1.3"])

    def test_mixed_review_history_keeps_latest_record_and_rejects_empty_corrections(self):
        version = revision(self.root)
        english = f"Independent review: pass\nReviewed revision: {version}\n"
        legacy = self.review.read_text()
        for report in (
            english + "Независимое ревью: открыто",
            legacy + "Independent review: open",
            english + "Проверенная редакция: ",
            legacy + "Reviewed revision: ",
            legacy + "Independent review: pass",
            english + "Независимое ревью: ",
            english.replace("pass", "`not` pass"),
            english.replace("pass", "готово"),
            "Независимое ревью: открыто\n~~~\n" + english + "~~~",
        ):
            with self.subTest(report=report):
                self.review.write_text(report)
                self.assertFalse(assess(self.state)["candidates"])
        self.review.write_text("Независимое ревью: открыто\n" + english)
        self.assertEqual(assess(self.state)["candidates"], ["1.3"])

    def test_english_single_spec_scope_needs_rationale_and_cannot_override_rejection(self):
        spec = self.root / "specs/log/spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("Debug label")
        report = ("Review scope: single spec without risk, request or project requirements\n"
                  "Rationale: поправка опечатки\n"
                  f"Reviewed revision: {revision(self.root)}\n")
        self.review.write_text(report)
        self.assertEqual(assess(self.state)["candidates"], ["1.3"])
        for reason in ("", "TBD", "unknown", "none", "нет", "неизвестно"):
            with self.subTest(reason=reason):
                self.review.write_text(report.replace("поправка опечатки", reason))
                self.assertFalse(assess(self.state)["candidates"])
        for pending in ("Независимое ревью: замечания", "Independent review: open"):
            self.review.write_text(pending + "\n" + report)
            self.assertFalse(assess(self.state)["candidates"])

    def test_incomplete_or_untracked(self):
        self.data["unavailableTrackingFiles"] = ["lost.md"]
        self.assertEqual(assess(self.state)["ready"], [])
        self.data.pop("unavailableTrackingFiles")
        self.data["taskTrackingConfigured"] = False
        self.assertEqual(assess(self.state)["mode"], "not_applicable")

    def test_qa_and_review(self):
        self.qa.write_text("# Plan\n<!-- TODO -->")
        self.sign()
        self.assertFalse(assess(self.state)["candidates"])
        self.qa.unlink()
        self.assertIn("qa-plan", str(assess(self.state)["issues"]))
        self.qa.write_text("QA неприменим — нет пользовательского пути.")
        self.sign()
        self.assertTrue(assess(self.state)["candidates"])
        (self.root / "design.md").write_text("new")
        self.assertFalse(assess(self.state)["candidates"])
        self.review.unlink()
        self.assertIn("spec-review", str(assess(self.state)["issues"]))

    def test_qa_case_requires_the_complete_template_and_unique_ids(self):
        header = "| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |\n"
        separator = "|---|---|---|---|---|---|---|---|\n"
        row = "| Q01 | user | ready | run | shown | screen | valid | agent |\n"
        self.assertEqual(qa_issues(header + separator + row), [])
        for body in (
            header.replace("Role | ", "") + separator + row,
            header + separator + row.replace("| agent |", "| — |"),
            header + separator + row.replace("| agent |", "| <!-- executor --> |"),
            header + separator + row.replace("| agent |", "| `TODO` |"),
            header + separator + row.replace("| Q01 |", "| Q-01 |"),
            header + separator + row.replace("| Q01 |", "| q01 |"),
            header + separator + row + row,
            header + row,
            header + separator + row.replace("| shown |", "| shown | extra |"),
            "QA неприменим — фоновая операция без интерфейса.\n" + header + separator + row,
            "User QA not applicable: TODO explain why",
        ):
            with self.subTest(body=body):
                self.assertTrue(qa_issues(body))

    def test_example_only_qa_does_not_allow_implementation(self):
        plan = ("| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |\n"
                "|---|---|---|---|---|---|---|---|\n"
                "| Q01 | user | ready | run | shown | screen | valid | agent |\n")
        for marker in ("1. ", "- "):
            example = marker + "~~~md\n" + "".join(
                " " * len(marker) + line for line in (plan + "~~~\n").splitlines(True)
            )
            self.assertTrue(qa_issues(example))
            self.assertEqual(qa_issues(example + "\n" + plan), [])
        for example in ("~~~md\n" + plan + "~~~\n",
                        "".join("    " + line for line in plan.splitlines(True)),
                        "    QA not applicable: isolated batch job."):
            with self.subTest(example=example):
                self.qa.write_text(example)
                self.sign()
                self.assertFalse(assess(self.state)["candidates"])
        self.qa.write_text(plan + "\n~~~md\n" + plan + "~~~\n")
        self.sign()
        self.assertEqual(assess(self.state)["candidates"], ["1.3"])

    def test_qa_header_aliases_cannot_create_duplicate_columns(self):
        header = "| ID | Роль | Предусловие | Действия | Ожидаемый результат | Наблюдение | Сценарий | Исполнитель |"
        row = "| Q01 | user | ready | run | shown | screen | valid | agent |"
        self.assertEqual(qa_issues(f"{header}\n{'|---' * 8}|\n{row}"), [])
        self.assertTrue(qa_issues(f"{header} Role |\n{'|---' * 9}|\n{row} user |"))
        for title in ("Пользовательская QA неприменима", "User QA not applicable", "QA does not apply"):
            with self.subTest(title=title):
                self.assertEqual(qa_issues(title + ": фоновая операция"), [])
                self.assertTrue(qa_issues(title + ": TODO describe"))

    def test_low_risk_single_spec_requires_current_scope_and_reason(self):
        spec = self.root / "specs/log/spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("Correct a debug label")
        scope = "Объём ревью: одиночная спека без риска, запроса и требований проекта"
        reason = "Обоснование: исправлена опечатка в отладочном тексте"
        stamp = f"Проверенная редакция: {revision(self.root)}"
        for text in [
            f"{scope}\n{stamp}",
            f"{reason}\n{stamp}",
            f"{scope}\n{reason}",
            f"Независимое ревью: замечания\n{scope}\n{reason}\n{stamp}",
            f"  Независимое ревью: замечания\n{scope}\n{reason}\n{stamp}",
            f"{scope}\nОбоснование: ?\n{stamp}",
            f"{scope}\nОбоснование: TBD\n{stamp}",
            f"{scope}\n{reason}\n{stamp}\n Проверенная редакция: ",
            f"Независимое ревью: готово\n{stamp}\n Независимое ревью: ",
        ]:
            self.review.write_text(text)
            self.assertFalse(assess(self.state)["candidates"])
        self.review.write_text(f"{scope}\n{reason}\n{stamp}\n")
        result = assess(self.state)
        self.assertEqual(result["candidates"], ["1.3"])
        self.assertFalse(result["authorized"])
        spec.write_text("Changed")
        self.assertFalse(assess(self.state)["candidates"])
        other = self.root / "specs/export/spec.md"
        other.parent.mkdir()
        other.write_text("Export")
        self.review.write_text(
            f"{scope}\n{reason}\nПроверенная редакция: {revision(self.root)}"
        )
        self.assertFalse(assess(self.state)["candidates"])

    def test_verdict_belongs_to_its_review_record(self):
        for name in ("log", "export"):
            spec = self.root / f"specs/{name}/spec.md"
            spec.parent.mkdir(parents=True)
            spec.write_text(name)
        stamp = f"Проверенная редакция: {revision(self.root)}"
        old = "Независимое ревью: готово\nПроверенная редакция: old\n"
        scope = (
            "Объём ревью: одиночная спека без риска, запроса и требований проекта\n"
            "Обоснование: правка в отладочном тексте\n"
        )
        for tail in (stamp, scope + stamp, stamp + "\nНезависимое ревью: готово"):
            with self.subTest(tail=tail):
                self.review.write_text(old + tail)
                self.assertFalse(assess(self.state)["candidates"])
        self.review.write_text(old + scope + stamp + "\nНезависимое ревью: готово\n" + stamp)
        self.assertEqual(assess(self.state)["candidates"], ["1.3"])

    def test_example_does_not_confirm_or_revoke_review(self):
        version = revision(self.root)
        ready = f"Независимое ревью: готово\nПроверенная редакция: {version}\n"
        pending = "Независимое ревью: открыто\n"
        self.review.write_text(pending + f"Пример <!--\n{ready}-->\n")
        self.assertFalse(assess(self.state)["candidates"])
        self.review.write_text(ready.replace("готово", "`не` готово"))
        self.assertFalse(assess(self.state)["candidates"])
        for indent in ("    ", "\t"):
            example = "".join(indent + line for line in ready.splitlines(True))
            self.review.write_text(pending + "\n" + example)
            self.assertFalse(assess(self.state)["candidates"])
        for fence in ("```", "~~~"):
            with self.subTest(fence=fence):
                self.review.write_text(pending + f"{fence}md\n{ready}{fence}\n")
                self.assertFalse(assess(self.state)["candidates"])
                self.review.write_text(ready + f"{fence}\n{pending}{fence}\n")
                self.assertEqual(assess(self.state)["candidates"], ["1.3"])

    def test_examples_in_lists_neither_approve_nor_revoke(self):
        from textwrap import indent

        ready = f"Независимое ревью: готово\nПроверенная редакция: {revision(self.root)}\n"
        pending = "Независимое ревью: открыто\n"
        self.review.write_text(ready + "\n- ```inline```\n\n" + pending)
        self.assertFalse(assess(self.state)["candidates"])
        self.review.write_text(ready + "\n- ```md\n  example\n\n" + pending)
        self.assertFalse(assess(self.state)["candidates"])
        for marker in ("- ", "* ", "+ ", "1. ", "2) ", "10. ", "- 1. "):
            for fence in ("```", "~~~"):
                with self.subTest(marker=marker, fence=fence):
                    def example(body):
                        return marker + fence + "md\n" + indent(body + fence + "\n", " " * len(marker))

                    self.review.write_text(pending + "\n" + example(ready))
                    self.assertFalse(assess(self.state)["candidates"])
                    self.review.write_text(ready + "\n" + example(pending))
                    self.assertEqual(assess(self.state)["candidates"], ["1.3"])
                    self.review.write_text(example(ready) + "\n" + pending)
                    self.assertFalse(assess(self.state)["candidates"])
                    self.review.write_text(example(pending) + "\n" + ready)
                    self.assertEqual(assess(self.state)["candidates"], ["1.3"])

    def test_fence_on_list_continuation_has_list_margin(self):
        from textwrap import indent

        ready = f"Независимое ревью: готово\nПроверенная редакция: {revision(self.root)}\n"
        pending = "Независимое ревью: открыто\n"
        for item, margin in (("- Example", 2), ("1. Example", 3), ("- A\n  - B", 4)):
            pad = " " * margin
            for extra in range(4):
                with self.subTest(item=item, extra=extra):
                    fence = pad + " " * extra + "~~~"
                    start = "\n" + item + "\n\n" + fence + "md\n"
                    self.review.write_text(pending + start + indent(ready, pad) + fence)
                    self.assertFalse(assess(self.state)["candidates"])
                    for close in (pad + "  ~~~", ""):
                        self.review.write_text(ready + start + pad + "example\n" + close + "\n\n" + pending)
                        self.assertFalse(assess(self.state)["candidates"])
        # At document level four spaces do not close a fence.
        self.review.write_text(pending + "\n  ~~~md\n    ~~~\n" + ready + "~~~\n")
        self.assertFalse(assess(self.state)["candidates"])

    def test_thematic_break_is_not_a_nested_list(self):
        from textwrap import indent

        ready = f"Независимое ревью: готово\nПроверенная редакция: {revision(self.root)}\n"
        pending = "Независимое ревью: открыто\n"
        for rule in ("* * *", "- - -", "- - --", "* * * *", "- * * *"):
            with self.subTest(rule=rule):
                self.review.write_text(pending + "\n" + rule + "\n\n" + indent(ready, "    "))
                self.assertFalse(assess(self.state)["candidates"])

    def test_cli_blocked(self):
        self.data["state"] = "blocked"
        self.assertFalse(assess(self.state)["candidates"])

    def test_specific_decision(self):
        (self.root / "design.md").write_text(
            "## Open Questions\n- [ ] 1.3 R1_Q2 — срок?\n"
        )
        self.sign()
        result = assess(self.state, task="1.3")
        self.assertIn("R1_Q2", str(result))
        self.assertFalse(result["candidates"])

    def test_open_question_aliases_preserve_the_original_text_and_line_number(self):
        path = self.root / "design.md"
        for heading, empty in (("Open Questions", "none"), ("Открытые вопросы", "нет"),
                               ("Нерешённые вопросы", "Нет.")):
            with self.subTest(heading=heading):
                question = "1.3 Нет данных о сроке"
                source = f"## {heading}\n- {empty}\n{question}\n## Next\nUnrelated"
                path.write_text(source)
                self.sign()
                result = assess(self.state)
                self.assertEqual(result["blockers"]["1.3"], [f"design.md:3 — {question}"])
                self.assertEqual(result["issues"], [])
                self.assertEqual(path.read_text(), source)
