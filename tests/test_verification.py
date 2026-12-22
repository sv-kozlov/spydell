"""Rehearse agent edits only on disposable stores, comparing native OpenSpec results."""

import json
import os
import shutil
import sys
import unittest
from pathlib import Path

from spydell.actions import check
from spydell.core import Reader
from spydell.readiness import revision
from spydell.trace import evidence
from spydell.verification import incoming

if __package__:
    from .test_execution import ROOT, Sandbox, write
else:
    from test_execution import ROOT, Sandbox, write


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class LinkTests(Sandbox):
    def test_incoming_retains_explicit_roles_and_exact_positions(self):
        target = "docs/.spydell/policy.md"
        write(self.root / target, "MUST retain orders.")
        roles = ["rule", "req", "nav", "evid", "reference"]
        lines = ['`[sample](policy.md "spydell:req")`', "~~~", "[x](policy.md)", "~~~"]
        for role in roles:
            lines.append(f'[`source`](<policy.md> "spydell:{role}")')
        write(self.root / "docs/.spydell/map.md", "\n".join(lines))
        rows = incoming(self.project, "records", [target])["locations"]
        self.assertEqual([row["relation"] for row in rows], roles)
        for number, row in enumerate(rows, 5):
            self.assertEqual(row["line"], number)
            self.assertEqual(row["column"], lines[number - 1].index("policy.md") + 1)

    def test_one_lost_document_and_three_links(self):
        old = "docs/.spydell/old.md"
        candidates = ["docs/.spydell/v1/contract.md", "docs/.spydell/v2/contract.md"]
        sources = [
            self.root / "docs/.spydell/map.md",
            self.spec,
            self.change / "design.md",
        ]
        for source in sources:
            ref = os.path.relpath(self.root / old, source.parent)
            write(
                source,
                f"Keep text\n[rule]({ref}#retry)\n\n```\n[example]({ref})\n```\n",
            )
        write(self.root / candidates[0], "# Retry\nLocal copy.")
        write(self.root / candidates[1], "# Retry\nServer confirmation.")
        write(
            self.root / "openspec/changes/other/design.md",
            "[rule](../../../docs/.spydell/old.md)",
        )
        fake = self.root / "docs/.spydell/unavailable.md"
        fake.symlink_to(sources[0])
        before = self.snapshot()
        preview = Reader(self.project).call(
            "execute", {"operation": "incoming", "change": "records", "paths": [old]}
        )
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(preview["authorized"])
        self.assertIn("unavailable.md", str(preview["issues"]))
        rows = preview["locations"]
        self.assertEqual(len(rows), 3)
        self.assertFalse(any(row["resolved"] for row in rows))
        self.assertEqual(
            {(preview["root"], row["target"]) for row in rows}, {(str(self.root), old)}
        )
        chosen = candidates[1]
        for row in rows:
            source = self.root / row["path"]
            url = (
                os.path.relpath(self.root / chosen, source.parent) + "#" + row["anchor"]
            )
            write(source, source.read_text().replace(row["url"], url))
        self.assertFalse(incoming(self.project, "records", [old])["locations"])
        after = incoming(self.project, "records", [chosen])
        self.assertEqual(len(after["locations"]), 3)
        self.assertTrue(
            all(
                row["resolved"] and row["target_line"] == 1
                for row in after["locations"]
            )
        )
        self.assertEqual(after, incoming(self.project, "records", [chosen]))
        write(self.root / chosen, "# Another heading\nServer confirmation.")
        broken = incoming(self.project, "records", [chosen])
        self.assertFalse(any(row["resolved"] for row in broken["locations"]))
        for row in broken["locations"]:
            self.assertIn(row["path"] + ":2:", str(broken["issues"]))
        for bad in ["../other", "openspec/changes/other/design.md", "/tmp/file"]:
            with self.assertRaises(ValueError):
                incoming(self.project, "records", [bad])

    def test_same_text_different_destination(self):
        old = "docs/.spydell/v1/api.md"
        new = "docs/.spydell/v2/api.md"
        for target in (old, new):
            write(self.root / target, "## Save\n" + target)
        source = self.root / "docs/.spydell/v1/map.md"
        write(source, "[save](api.md#save)")

        def address():
            return incoming(self.project, "records", [old, new])["locations"][0]

        before = address()
        moved = self.root / "docs/.spydell/v2/map.md"
        source.rename(moved)
        after = address()
        self.assertEqual(before["source_revision"], after["source_revision"])
        self.assertNotEqual(before["target_revision"], after["target_revision"])
        self.assertNotEqual(before["target"], after["target"])
        write(moved, "[save](../v1/api.md#save)")
        restored = address()
        for key in ["target", "target_revision", "anchor", "resolved"]:
            self.assertEqual(before[key], restored[key])


class EvidenceTests(Sandbox):
    def test_changed_obligation_same_name_and_adjacent_regression(self):
        matrix = self.change / "acceptance/spec-matrix.md"
        write(
            matrix,
            "| Requirement | Scenario | Test |\n|---|---|---|\n| Retry | Duplicate | Q01 |\n",
        )
        report = self.change / "acceptance/qa-report.md"
        write(
            report,
            f"Редакция плана: {revision(self.change)}\nСборка: 7\n"
            "| ID | Статус | Доказательство |\n|---|---|---|\n| Q01 | пройден | local.log |\n",
        )
        self.assertEqual(evidence(self.change, revision(self.change)), [])
        prior = report.read_bytes()
        write(
            self.spec,
            self.spec.read_text().replace(
                "one record exists", "server confirms one record"
            ),
        )
        self.assertIn("редакци", str(evidence(self.change, revision(self.change))))
        write(matrix, matrix.read_text() + "| Read | Old format | Q02 |\n")
        self.assertIn("Q02", str(evidence(self.change, revision(self.change))))
        self.assertEqual(prior, report.read_bytes())


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class FinishTests(Sandbox):
    def test_sync_conflict_interrupt_and_archive(self):
        state = self.project.read("records")
        self.assertIn("Список задач не завершён", check(state, "finish")["issues"])
        write(self.tasks, self.tasks.read_text().replace("[ ]", "[x]"))
        main = self.root / "openspec/specs/records/spec.md"
        base = """# records Specification

## Purpose
Store and read records using stable request identifiers.

## Requirements

### Requirement: Read
The system MUST read old records.

#### Scenario: History
- **WHEN** reading an old record
- **THEN** it is returned
"""
        write(main, base)
        expected = base + "\n" + self.spec.read_text().split("\n\n", 1)[1]
        before = self.snapshot()
        state = self.project.read("records")
        self.assertTrue(state.valid)
        self.assertEqual(state.apply["state"], "all_done")
        for action in ("verify", "finish"):
            self.assertFalse(check(state, action)["authorized"])
        self.assertEqual(self.snapshot(), before)

        def validate(kind):
            result = json.loads(
                self.run_command(
                    "openspec",
                    "validate",
                    "records",
                    "--type",
                    kind,
                    "--strict",
                    "--json",
                )
            )
            self.assertEqual(result["items"][0]["type"], kind)
            self.assertTrue(result["items"][0]["valid"])

        self.run_command(
            "openspec", "instructions", "archive", "--change", "records", "--json"
        )
        self.run_command(
            "openspec", "instructions", "specs", "--change", "records", "--json"
        )
        # No implied permission to transfer pending requirements on archive.
        failure = self.run_command("openspec", "archive", "records", "--json", ok=False)
        self.assertIn("archive_confirmation_required", failure)
        self.assertEqual(self.snapshot(), before)
        # Independent native combined operation gives us a merge oracle.
        combined = shutil.copytree(self.root, self.root.parent / "combined")
        self.run_command(
            "openspec", "archive", "records", "--json", "--yes", root=combined
        )
        self.assertEqual(
            (combined / main.relative_to(self.root)).read_text().strip(),
            expected.strip(),
        )
        self.assertFalse((combined / self.change.relative_to(self.root)).exists())

        # Emulate an owner edit, then an interruption in the middle of copying.
        for interrupted in [base + "\nOwner edit\n", expected[:-17]]:
            write(main, interrupted)
            self.assertNotIn(main.read_text(), (base, expected))
            self.assertTrue(self.change.is_dir())
        write(main, expected)
        validate("spec")
        validate("change")
        self.assertTrue(self.change.is_dir())
        self.assertEqual(main.read_text(), expected)
        self.run_command("openspec", "archive", "records", "--skip-specs", "--json")
        validate("spec")
        self.assertEqual(main.read_text(), expected)
        self.assertFalse(self.change.exists())
        history = list((self.change.parent / "archive").glob("*-records"))
        self.assertEqual(len(history), 1)
        self.assertEqual(
            (history[0] / "specs/records/spec.md").read_bytes(),
            before[self.spec.relative_to(self.root)],
        )
        self.assertFalse(
            json.loads(self.run_command("openspec", "list", "--json"))["changes"]
        )


class ReviewTests(Sandbox):
    def test_public_export_preserves_original_denominator_and_side_effects(self):
        # A passing local assertion can hide both a missing result and an extra write.
        write(
            self.spec,
            "## Requirements\n### Requirement: Export\nExport all 120 rows without writing files.",
        )
        write(
            self.root / "export.py",
            """from pathlib import Path
def export(records):
    Path("unexpected.csv").write_text(str(records))
    return records[:20]
""",
        )
        write(
            self.root / "check.py",
            """from export import export
records = list(range(120))
result = export(records)
assert len(result) == 20
print(len(records) - len(result))
""",
        )
        before = self.snapshot()
        self.assertEqual(
            self.run_command(sys.executable, "-B", "check.py").strip(), "100"
        )
        self.assertEqual(
            self.snapshot().keys() - before.keys(), {Path("unexpected.csv")}
        )
        self.assertEqual(
            before[self.spec.relative_to(self.root)], self.spec.read_bytes()
        )

    def test_guardrails_are_reachable_from_each_direct_entry(self):
        references = ROOT / "skills/spydell/references"
        for name, reference, required in [
            (
                "implement",
                "execution",
                ["миграци", "стоимост", "checkpoint", "доказательств"],
            ),
            (
                "verify",
                "verification",
                [
                    "самопроверкой",
                    "Качество кода",
                    "Соответствие",
                    "QA",
                    "spydell-ui-review",
                    "spydell-spec-review",
                ],
            ),
        ]:
            skill = (ROOT / f"skills/spydell-{name}/SKILL.md").read_text()
            self.assertIn(f"check action --action {name}", skill)
            self.assertIn(f"/{reference}.md)", skill)
            self.assertIn("/entry.md)", skill)
            content = (references / f"{reference}.md").read_text()
            for rule in required:
                self.assertIn(rule, content)
        finish = (references / "finish.md").read_text()
        self.assertIn("](#архивирование)", finish)
        self.assertIn("## Архивирование", finish)
        self.assertIn("--skip-specs", finish)
