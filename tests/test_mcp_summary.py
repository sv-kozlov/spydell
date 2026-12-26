"""One snapshot, complete failure visibility and bounded detail pages."""

import json
import shutil
import unittest
from unittest.mock import patch

from spydell.core import Reader
from spydell.readiness import revision
from spydell.mcp_adapter import dispatch

if __package__:
    from .test_execution import Sandbox, ROOT, write
else:
    from test_execution import Sandbox, ROOT, write


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class Summary(Sandbox):
    def setUp(self):
        super().setUp()
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        write(self.change / ".openspec.yaml", "schema: spydell\n")
        write(
            self.tasks,
            "".join(f"- [x] 1.{i} Save. Depends on none.\n" for i in range(1, 62)),
        )
        write(
            self.change / "acceptance/qa-plan.md",
            "QA неприменим — фоновая операция без интерфейса.",
        )
        ids = "; ".join(f"case{i}" for i in range(1, 101))
        write(
            self.change / "acceptance/spec-matrix.md",
            f"| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n| Retry | Duplicate | {ids} | 1.1 |\n",
        )
        self.rev = revision(self.change)
        write(
            self.change / "acceptance/spec-review.md",
            f"Independent review: pass\nReviewed revision: {self.rev}\n",
        )
        self.reader = Reader(self.project)

    def publish(self, *errors):
        checks = [
            dict(
                id=f"case{i}",
                status="fail" if i in errors else "pass",
                proof=f"proof-{i}",
            )
            for i in range(1, 101)
        ]
        write(
            self.change / "acceptance/results.json",
            json.dumps(dict(revision=self.rev, build="red", checks=checks)),
        )

    def summary(self, **args):
        return dispatch(
            self.reader,
            "execute",
            dict(
                operation="summary",
                arguments=dict(change="records", build="red", limit=5, **args),
            ),
        )

    def test_summary_respects_verify_compatibility(self):
        self.publish()
        current = self.summary()
        self.assertTrue(current["evidence_complete"])
        for unavailable in (
            patch.dict("os.environ", SPYDELL_SKILLS_DIR=str(self.root / "missing")),
            patch("spydell.compat.LOADED", ()),
        ):
            with self.subTest(unavailable=unavailable), unavailable:
                verify = dispatch(self.reader, "execute", dict(
                    operation="action",
                    arguments=dict(action="verify", change="records", build="red"),
                ))
                self.assertTrue(verify["issues"])
                summary = self.summary()
                self.assertFalse(summary["evidence_complete"])
                self.assertEqual(summary["issues"], verify["issues"])
                self.assertFalse(summary["authorized"])
                self.assertFalse(summary["items"])
                with self.assertRaisesRegex(ValueError, "stale_cursor"):
                    self.summary(cursor=current["cursor"])

    def test_summary_failure(self):
        self.publish(52, 100)
        data = self.summary()
        self.assertTrue(data["strict_valid"])
        self.assertFalse(data["evidence_complete"])
        self.assertEqual(data["progress"]["complete"], 61)
        self.assertEqual([x["id"] for x in data["failures"]], ["case52", "case100"])
        self.assertEqual(data["failures"][1]["reason"], "proof-100")
        self.assertFalse(data["authorized"])
        self.publish()
        self.assertTrue(self.summary()["evidence_complete"])

    def test_page_omission(self):
        self.publish(100)
        data = self.summary()
        self.assertEqual(data["total"], 100)
        self.assertEqual(data["remaining"], 95)
        self.assertEqual(data["failures"][0]["id"], "case100")
        self.assertEqual(self.summary(cursor=data["cursor"])["offset"], 5)
        write(self.tasks, self.tasks.read_text() + "\nChanged\n")
        with self.assertRaisesRegex(ValueError, "stale_cursor"):
            self.summary(cursor=data["cursor"])

    def test_cursor_tracks_evidence_and_recipient(self):
        self.publish()
        result = self.summary(recipient="anna")
        with self.assertRaisesRegex(ValueError, "stale_cursor"):
            self.summary(recipient="bob", cursor=result["cursor"])
        file = self.change / "acceptance/results.json"
        write(file, file.read_text().replace("proof-93", "same status, new proof"))
        with self.assertRaisesRegex(ValueError, "stale_cursor"):
            self.summary(recipient="anna", cursor=result["cursor"])
        fresh = self.summary()
        self.reader = Reader(self.project)
        with self.assertRaisesRegex(ValueError, "stale_cursor"):
            self.summary(cursor=fresh["cursor"])
