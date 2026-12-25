"""Plan activation, projection and recovery on real project files."""

import yaml

from spydell import readiness, trace, transaction
from spydell.state import Project
from spydell.testing.sync import sync
from tests.test_testing import TestingProject


class SyncTests(TestingProject):
    def setUp(self):
        super().setUp()
        self.project = Project(self.root)
        self.conditions = self.accept / "testing.yaml"
        self.cases = self.accept / "qa-plan.md"
        self.matrix = self.accept / "spec-matrix.md"
        self.draft = self.root / "draft.yaml"
        self.conditions.rename(self.draft)
        self.args = {"change": self.change, "path": self.draft.name}

    def test_legacy_read(self):
        for name in (
            "acceptance.md",
            "acceptance/qa-report.md",
            "acceptance/results.json",
        ):
            with self.subTest(name=name):
                report = self.package / name
                report.touch()
                for write in (False, True):
                    with self.assertRaisesRegex(ValueError, "legacy_results_present"):
                        sync(
                            self.project, dict(self.args, revision="stale"), write=write
                        )
                self.assertFalse(self.conditions.exists())
                self.assertEqual(report.read_bytes(), b"")
                report.unlink()

    def test_same_card(self):
        prefix = "# Стратегия  \r\n\r\n## Cases\r\n\r\n".encode()
        suffix = "\r\n## Regression\r\nТекст без завершающего перевода".encode()
        self.cases.write_bytes(prefix + self.cases.read_bytes() + suffix)
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        result = sync(self.project, self.args)
        self.assertEqual(
            before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        )
        self.assertIn("records.retry.yaml", result["diff"])
        written = sync(
            self.project, dict(self.args, revision=result["revision"]), write=True
        )
        self.assertEqual(result["changed"], written["changed"])
        self.assertTrue(self.cases.read_bytes().startswith(prefix))
        self.assertTrue(self.cases.read_bytes().endswith(suffix))
        self.assertIn('id="qa-q01"', self.cases.read_text())
        self.assertFalse(readiness.qa_plan_issues(self.package))
        self.assertFalse(trace.inspect(self.package))
        plan = yaml.safe_load(self.conditions.read_text())
        self.assertIn(plan["pins"]["cases"]["records.retry"], self.cases.read_text())
        self.assertIn("projection_digest", plan)
        self.assertEqual(self.query()["revision"], written["package_revision"])
        again = sync(self.project, {"change": self.change})
        self.assertEqual(again["changed"], [])
        self.assertEqual(again["diff"], "")

    def test_empty_preconditions_read_legacy_and_write_english(self):
        from spydell.testing.plan import digest

        self.card["preconditions"] = []
        self.save()
        self.conditions.replace(self.draft)
        preview = sync(self.project, self.args)
        sync(self.project, dict(self.args, revision=preview["revision"]), write=True)
        self.assertIn("| None |", self.cases.read_text())
        old = self.cases.read_text().replace("| None |", "| Нет |")
        self.cases.write_text(old)
        plan = yaml.safe_load(self.conditions.read_text())
        plan["projection_digest"] = digest(old)
        self.conditions.write_text(yaml.safe_dump(plan))
        self.assertTrue(self.query()["revision"])
        self.assertEqual(self.cases.read_text(), old)
        self.assertIn("| None |", sync(self.project, {"change": self.change})["diff"])

    def test_interrupted_activation(self):
        from unittest.mock import patch

        before = self.cases.read_bytes()
        revision = sync(self.project, self.args)["revision"]
        with (
            patch.object(transaction, "_atomic", side_effect=OSError("interrupted")),
            self.assertRaisesRegex(OSError, "interrupted"),
        ):
            sync(self.project, dict(self.args, revision=revision), write=True)
        self.assertTrue(self.conditions.is_file())
        with self.assertRaisesRegex(ValueError, "transaction_recover"):
            readiness.revision(self.package)
        with self.assertRaisesRegex(ValueError, "transaction_recover"):
            self.query()
        created = self.conditions.read_bytes()
        self.conditions.write_bytes(b"manual")
        with self.assertRaisesRegex(ValueError, "измен"):
            transaction.recover(self.project)
        self.assertEqual(self.conditions.read_bytes(), b"manual")
        self.conditions.write_bytes(created)
        self.assertTrue(transaction.recover(self.project)["complete"])
        self.assertFalse(self.conditions.exists())
        self.assertEqual(self.cases.read_bytes(), before)
        self.assertEqual(self.query()["mode"], "legacy")

    def activate(self):
        token = sync(self.project, self.args)["revision"]
        sync(self.project, dict(self.args, revision=token), write=True)
        self.args = {"change": self.change}

    def test_stale_card(self):
        self.activate()
        source = self.qa / "cases/records.retry.yaml"
        source.write_text(source.read_text().replace("role: author", "role: reader", 1))
        with self.assertRaisesRegex(ValueError, "stale_inputs"):
            self.query()
        token = sync(self.project, self.args)["revision"]
        source.write_text(source.read_text().replace("reader", "editor", 1))
        with self.assertRaisesRegex(ValueError, "revision_mismatch"):
            sync(self.project, dict(self.args, revision=token), write=True)
        self.activate()
        self.assertIn("editor", self.cases.read_text())
        self.cases.write_text(self.cases.read_text().replace("editor", "manual"))
        for operation in (self.query, lambda: sync(self.project, self.args)):
            with self.assertRaisesRegex(ValueError, "projection_conflict"):
                operation()
        self.assertIn("manual", self.cases.read_text())

    def test_unmapped_old_case(self):
        with self.cases.open("a") as out:
            out.write("| Q02 | Retry |\n")
        with self.assertRaisesRegex(ValueError, "Q02"):
            sync(self.project, self.args)
        self.assertFalse(self.conditions.exists())

    def test_new_case_maps_to_one_explicit_scenario(self):
        self.plan["checks"]["Q02"] = self.plan["checks"]["Q01"].copy()
        self.plan["checks"]["Q02"]["environments"] = ["lab-chromium"]
        self.plan["checks"]["Q02"]["independent_from"] = ["test_retry_e2e"]
        self.plan["links"] = {"Q02": [["specs/notes/spec.md", "Save", "Retry"]]}
        self.draft.write_text(yaml.safe_dump(self.plan))
        old = self.matrix.read_bytes()
        preview = sync(self.project, self.args)
        self.assertIn("spec-matrix.md", preview["diff"])
        self.assertEqual(self.matrix.read_bytes(), old)
        self.activate()
        self.assertEqual(self.matrix.read_bytes(), old.replace(b"; Q01", b"; Q01; Q02"))
        self.assertIn('id="qa-q02"', self.cases.read_text())
        self.assertFalse(trace.inspect(self.package))
        self.assertEqual(len(self.query()["obligations"]), 3)
        again = sync(self.project, dict(self.args, path=self.draft.name))
        self.assertEqual(again["changed"], [])

    def test_resource_edits_point_to_source(self):
        from spydell import resource_editor, resource_writer

        self.activate()
        resource = {"kind": "qa", "path": self.cases.relative_to(self.root).as_posix()}
        row = dict(resource, id="Q01", mode="read")
        record = resource_editor.edit(self.project, self.change, row)
        self.assertIn("qa-q01", record["link"])
        with self.assertRaisesRegex(
            ValueError, "testing.yaml.*checks.Q01.*qa/cases/records.retry.yaml"
        ):
            resource_editor.edit(
                self.project,
                self.change,
                dict(row, mode="update", revision=record["revision"]),
            )
        with self.assertRaisesRegex(ValueError, "testing.yaml.*checks"):
            resource_writer.write(
                self.project, self.change, dict(resource, section="Cases")
            )

    def test_refuse_arbitrary_table_and_extra_anchor(self):
        for text in (
            "## Statistics\n\n| ID | Scenario |\n|---|---|\n| Q01 | Retry |\n",
            self.cases.read_text() + '\n<a id="qa-q01"></a>\n',
        ):
            with self.subTest(text=text):
                self.cases.write_text(text)
                with self.assertRaisesRegex(ValueError, "Cases"):
                    sync(self.project, self.args)

    def test_ambiguous_titles_use_a_unique_scenario(self):
        self.spec.write_text(
            self.spec.read_text() + "\n### Requirement: Second\n"
            "#### Scenario: Retry\n- **WHEN** retry\n- **THEN** saved\n"
            "#### Scenario: Verify\n- **WHEN** verify\n- **THEN** done\n"
        )
        with self.matrix.open("a") as out:
            out.write(
                "| notes | Second | Retry | Q01 |\n| notes | Second | Verify | Q01 |\n"
            )
        self.cases.write_text(self.cases.read_text().replace("Retry", "Verify"))
        self.activate()
        self.assertIn("| Verify |", self.cases.read_text())
        self.assertEqual(len(self.query()["obligations"][0]["scenarios"]), 3)

    def test_process_interruption_after_plan_creation(self):
        import subprocess
        import sys

        revision = sync(self.project, self.args)["revision"]
        script = """
import os, sys
from pathlib import Path
from spydell import transaction
from spydell.state import Project
from spydell.testing.sync import sync
create = transaction._create
def stop(*args):
    create(*args)
    os._exit(79)
transaction._create = stop
sync(Project(Path(sys.argv[1])), dict(change=sys.argv[2], path=sys.argv[3], revision=sys.argv[4]), write=True)
"""
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                script,
                str(self.root),
                self.change,
                self.draft.name,
                revision,
            ],
            check=False,
        )
        self.assertEqual(result.returncode, 79)
        self.assertTrue(self.conditions.exists())
        self.assertTrue(transaction.recover(self.project)["complete"])
        self.assertFalse(self.conditions.exists())

    def test_editing_conditions_requires_resync(self):
        self.activate()
        plan = yaml.safe_load(self.conditions.read_text())
        plan["checks"]["Q01"]["executor"] = "agent"
        self.conditions.write_text(yaml.safe_dump(plan))
        with self.assertRaisesRegex(ValueError, "stale_inputs"):
            self.query()
        self.activate()
        self.assertIn("| agent <", self.cases.read_text())

    def test_qa_exemption_is_author_text(self):
        self.cases.write_bytes(b"QA not applicable: isolated batch job\r\n")
        self.matrix.write_text(self.matrix.read_text().replace("; Q01", ""))
        del self.plan["checks"]["Q01"]
        self.draft.write_text(yaml.safe_dump(self.plan))
        self.activate()
        self.assertEqual(
            self.cases.read_bytes(), b"QA not applicable: isolated batch job\r\n"
        )
        self.assertEqual(len(self.query()["obligations"]), 1)

    def test_preview_anchors_draft_and_noop_keeps_yaml(self):
        token = sync(self.project, self.args)["revision"]
        self.draft.write_text("# Author\n" + self.draft.read_text())
        with self.assertRaisesRegex(ValueError, "revision_mismatch"):
            sync(self.project, dict(self.args, revision=token), write=True)
        self.activate()
        self.conditions.write_text("# Author\n" + self.conditions.read_text())
        self.assertEqual(sync(self.project, self.args)["changed"], [])

    def test_creation_only_for_testing_plan(self):
        for name in ("config.yaml", "acceptance/other.yaml", "acceptance/new.md"):
            path = (self.package / name).relative_to(self.root).as_posix()
            with self.subTest(path=path), self.assertRaises(ValueError):
                transaction.commit(self.root, [(path, None, "file")])
            self.assertFalse((self.root / path).exists())
