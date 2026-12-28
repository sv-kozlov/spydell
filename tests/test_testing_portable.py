import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

from spydell.state import Project
from spydell.testing import portable
from spydell.testing.history import save
from spydell.testing.sync import sync
from tests.test_testing import digest
from tests.test_testing_publish import AcceptanceProject


class Portable(AcceptanceProject):
    def setUp(self):
        super().setUp()
        self.publish(self.publish())
        self.packet = json.loads(self.file.read_text())

    def test_report_parity(self):
        clone = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for args in [
            ["init", "-q"],
            ["add", "."],
            [
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-qm",
                "Acceptance",
            ],
            ["clone", "-q", "--local", ".", str(clone)],
        ]:
            subprocess.run(["git", *args], cwd=self.root, check=True)
        with (
            patch.dict(os.environ, SPYDELL_TEST_HOME=str(clone)),
            patch("socket.socket.connect", side_effect=AssertionError),
        ):
            result = portable.read(Project(clone), self.change)
        self.assertTrue(result["complete"])
        self.assertEqual(
            result["counts"], {"passed": 2, "failed": 0, "blocked": 0, "missing": 0}
        )
        self.assertEqual(result["scenarios"], {"total": 1, "passed": 1})
        self.assertEqual(result["source"], "published")
        self.assertEqual(result["build"], self.build)
        self.assertEqual(result["revision"], self.state["revision"])
        self.assertFalse((clone / "history.sqlite").exists())

    def rewrite(self):
        self.file.write_text(json.dumps(self.packet))

    def test_variant_gap(self):
        self.packet["plan"]["obligations"].pop(0)
        self.packet["selection"].pop()
        run = self.packet["runs"][0]
        run["doc"]["attempts"].pop()
        run["digest"] = digest(run["doc"])
        self.rewrite()
        result = portable.read(self.project, self.change)
        self.assertEqual(result["reason"], "plan_mismatch")
        self.assertFalse(result["complete"])
        self.assertEqual(
            result["counts"], {"passed": 1, "failed": 0, "blocked": 0, "missing": 1}
        )
        self.assertEqual(result["scenarios"], {"total": 1, "passed": 0})
        archived = portable.read_directory(self.archive())
        self.assertEqual(archived["reason"], "plan_mismatch")
        self.assertEqual(archived["counts"], result["counts"])

    def archive(self):
        target = self.package.parent / "archive" / ("2026-01-19-" + self.change)
        target.parent.mkdir()
        return self.package.rename(target)

    def test_archive_snapshot(self):
        folder = self.archive()
        (self.qa / "cases/records.retry.yaml").write_text("replaced")
        (self.qa / "testing.yaml").unlink()
        result = portable.read(self.project, self.change)
        self.assertTrue(result["archived"])
        self.assertEqual(result["cases"][digest(self.card)], self.card)
        self.assertEqual(result["counts"]["passed"], 2)
        self.assertTrue(result["historical_complete"])
        self.assertEqual(result, portable.read_directory(folder))
        self.assertEqual(result, portable.read(self.project, "archive/" + folder.name))

    def test_archive_preserves_coverage_gaps(self):
        self.catalog["rules"]["records/retry"]["risk"] = "unknown"
        self.save()
        self.republish()
        active = self.query("report", build=self.build)
        self.assertEqual(
            active["gaps"], [{"code": "unknown_risk", "rule": "records/retry"}]
        )
        self.assertFalse(active["complete"])
        self.archive()
        (self.qa / "testing.yaml").unlink()
        archived = self.query("report", build=self.build)
        self.assertFalse(archived["complete"])
        self.assertFalse(archived["historical_complete"])
        self.assertEqual(archived["gaps"], active["gaps"])
        self.assertEqual(archived["counts"]["passed"], 2)

    def test_incomplete_archive(self):
        folder = self.archive()
        for filename in (
            "acceptance/testing.yaml",
            "acceptance/spec-matrix.md",
            "specs/notes/spec.md",
            "acceptance/qa-plan.md",
        ):
            path = folder / filename
            original = path.read_bytes()
            path.unlink()
            result = portable.read_directory(folder)
            self.assertTrue(result["historical_complete"])
            self.assertFalse(result["complete"])
            self.assertEqual(result["reason"], "unverifiable_plan")
            path.write_bytes(original)

    def test_unavailable_evidence(self):
        result = portable.read_directory(self.archive())
        self.assertTrue(result["historical_complete"])
        self.assertTrue(result["recheck_required"])
        self.assertFalse(result["recheck_complete"])
        self.assertIn(
            "artifact:" + digest("artifact:last")[7:], result["unavailable_artifacts"]
        )
        self.assertEqual(len(result["unavailable_artifacts"]), 4)

    def test_stale_card(self):
        stored = self.packet["cases"][digest(self.card)]
        stored["steps"][0]["expect"] = "Изменено в протоколе"
        self.rewrite()
        with self.assertRaisesRegex(ValueError, "case_digest"):
            portable.read_directory(self.package)
        with self.assertRaisesRegex(ValueError, "case_digest"):
            portable.read_directory(self.archive())

    def test_conflicting_evidence(self):
        run = self.packet["runs"][0]
        attempt = run["doc"]["attempts"][0]
        attempt["status"] = "failed"
        self.rewrite()
        with self.assertRaisesRegex(ValueError, "run_digest"):
            portable.read_directory(self.package)
        run["digest"] = digest(run["doc"])
        self.rewrite()
        result = portable.read_directory(self.package)
        self.assertEqual(result["counts"]["failed"], 1)
        self.assertFalse(result["complete"])

    def test_validate_full_publication_before_filtering(self):
        for section, key, bad in [
            (self.packet, "versions", {"web": "other"}),
            (self.packet, "build", "other"),
            (self.packet, "project", "other"),
            (self.packet, "change", "other"),
            (self.packet, "unknown", True),
            (self.packet, "findings", "wrong"),
            (self.packet, "selection", []),
            (self.packet["runs"][0], "trusted", "false"),
            (self.packet["runs"][0], "trusted_sources", ["record:any"]),
        ]:
            with self.subTest(key=key):
                before = section.get(key)
                section[key] = bad
                self.rewrite()
                with self.assertRaises(ValueError):
                    portable.read_directory(self.package)
                if before is None:
                    section.pop(key)
                else:
                    section[key] = before

    def test_archive_plan_context(self):
        path = self.archive() / "acceptance/testing.yaml"
        source = path.read_text()
        path.write_text(source.replace("qa/testing.yaml", "other/testing.yaml"))
        result = portable.read(self.project, self.change)
        self.assertEqual(result["reason"], "plan_mismatch")
        self.assertFalse(result["complete"])
        self.assertTrue(result["historical_complete"])

    def test_archive_conflicting_sources(self):
        directory = self.archive()
        (directory / "acceptance.md").touch()
        with self.assertRaisesRegex(ValueError, "mixed_results"):
            portable.read_directory(directory)

    def test_changed_keys_keep_live_denominator(self):
        self.plan["checks"]["Q01"]["stage"] = "release"
        self.save()
        result = portable.read(self.project, self.change)
        self.assertEqual(result["reason"], "plan_mismatch")
        self.assertTrue(result["historical_complete"])
        self.assertEqual(len(result["obligations"]), 2)
        direct = next(r for r in result["obligations"] if r["check_id"] == "Q01")
        self.assertEqual(direct["stage"], "release")
        self.assertEqual(direct["status"], "missing")

    def test_archive_rechecks_plan_and_policy(self):
        for key in ("fingerprint", "scenarios", "case_revision"):
            row = self.packet["plan"]["obligations"][0]
            before = row[key]
            row[key] = [["x", "y", "z"]] if key == "scenarios" else "changed"
            self.rewrite()
            self.assertEqual(
                portable.read_directory(self.package)["reason"], "plan_mismatch"
            )
            row[key] = before
        self.packet["plan"]["exclusions"] = [
            {
                "object": "Q01",
                "reason": "skipped",
                "basis": "owner",
                "revisit": "tomorrow",
            }
        ]
        self.rewrite()
        self.assertEqual(
            portable.read_directory(self.archive())["reason"], "plan_mismatch"
        )

    def test_missing_source_does_not_hide_corrupt_plan(self):
        self.packet["plan"]["checks"]["Q01"]["unknown"] = True
        self.rewrite()
        folder = self.archive()
        (folder / "acceptance/testing.yaml").unlink()
        with self.assertRaisesRegex(ValueError, "unknown"):
            portable.read_directory(folder)

    def republish(self):
        self.state = self.query()
        self.run_doc.update(revision=self.state["revision"], run_id="lab-43")
        for choice in self.selection:
            choice["run_id"] = self.run_doc["run_id"]
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.publish(self.publish())
        self.packet = json.loads(self.file.read_text())

    def test_archive_qa_projection(self):
        args = {"change": self.change}
        token = sync(self.project, args)["revision"]
        sync(self.project, dict(args, revision=token), write=True)
        self.republish()
        directory = self.archive()
        self.assertTrue(portable.read_directory(directory)["complete"])
        path = directory / "acceptance/qa-plan.md"
        path.write_text(path.read_text().replace("Q01 |", "Q01  |"))
        result = portable.read_directory(directory)
        self.assertTrue(result["historical_complete"])
        self.assertFalse(result["complete"])

    def test_archive_document_revision(self):
        (self.package / "design.md").write_text("original")
        self.republish()
        directory = self.archive()
        self.assertTrue(portable.read_directory(directory)["complete"])
        for name in ("design.md", "acceptance/qa-plan.md"):
            path = directory / name
            before = path.read_text()
            path.write_text(before + "\nChanged")
            with self.subTest(name=name):
                result = portable.read_directory(directory)
                self.assertTrue(result["historical_complete"])
                self.assertFalse(result["complete"])
            path.write_text(before)

    def test_archive_task_paths_and_external_glossary(self):
        glossary = self.root / "GLOSSARY.md"
        glossary.write_text("Old glossary")
        schema = self.root / "openspec/schemas/split/schema.yaml"
        schema.parent.mkdir(parents=True)
        schema.write_text(
            "apply: {tracks: '**/tasks.md'}\n"
            "artifacts: [{id: tasks, generates: '**/tasks.md'}]\n"
        )
        (self.package / ".openspec.yaml").write_text("schema: split\n")
        (self.package / "part").mkdir()
        (self.package / "part/tasks.md").write_text("- [ ] 1.1 Observe\n")
        self.republish()
        directory = self.archive()
        glossary.write_text("Current glossary")
        schema.unlink()
        task = directory / "part/tasks.md"
        task.write_text("- [x] 1.1 Observe\n")
        self.assertTrue(portable.read_directory(directory)["complete"])
        task.write_text("- [x] 1.1 Changed\n")
        self.assertFalse(portable.read_directory(directory)["complete"])

    def test_archive_revision_is_bound_to_documents(self):
        self.packet["revision"] = "old"
        run = self.packet["runs"][0]
        run["doc"]["revision"] = "old"
        run["digest"] = digest(run["doc"])
        self.rewrite()
        result = portable.read_directory(self.archive())
        self.assertFalse(result["complete"])
        self.assertEqual(result["reason"], "plan_mismatch")
