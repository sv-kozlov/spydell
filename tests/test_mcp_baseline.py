"""Frozen stdio reference for compact-mcp-interface."""

import hashlib
import json
import unittest
from pathlib import Path

REFERENCE = Path(__file__).parent / "mcp_baseline"


class Baseline(unittest.TestCase):
    def test_exact_list(self):
        pages = json.loads((REFERENCE / "pages.json").read_text(encoding="utf-8"))
        self.assertFalse(pages[-1].get("nextCursor"))
        tools = [tool for page in pages for tool in page["tools"]]
        self.assertEqual(len(tools), 14)
        self.assertCountEqual(
            [tool["name"] for tool in tools],
            [
                "ask",
                "execute",
                "show_interview",
                "test_run",
                "test_query",
                "test_record",
                "init",
                "config_check",
                "ids_export",
                "ids_compare",
                "move_preview",
                "move_apply",
                "bundle_create",
                "transaction_recover",
            ],
        )
        array = json.dumps(tools, ensure_ascii=False, separators=(",", ":")).encode()
        self.assertEqual(len(array), 19950)
        self.assertEqual(
            hashlib.sha256(array).hexdigest(),
            "b6225ff5e613166945f9dc5629541c86d7b75c987252a27c51df209b97a3d783",
        )

    def test_examples_cover_every_wire_operation(self):
        pages = json.loads((REFERENCE / "pages.json").read_text(encoding="utf-8"))
        expected = []
        for page in pages:
            for tool in page["tools"]:
                operation = tool["inputSchema"]["properties"].get("operation")
                for variant in operation["enum"] if operation else [None]:
                    expected.append(tool["name"] + ("." + variant if variant else ""))
        self.assertEqual(len(set(expected)), 39)
        cases = json.loads((REFERENCE / "cases.json").read_text(encoding="utf-8"))
        self.assertCountEqual([row["call"] for row in cases], expected)
        for row in cases:
            with self.subTest(call=row["call"]):
                self.assertNotEqual(row["args"], row["reject"])
                self.assertTrue(row["error"])
                self.assertTrue(row["expect"])
                self.assertIn(row["effect"], {"read", "write", "run"})
                self.assertTrue(row["verify"])

    def test_examples_follow_the_migration_table(self):
        import re

        changes = REFERENCE.parents[1] / "openspec/changes"
        table = changes / "compact-mcp-interface/operations.md"
        if not table.exists():
            (table,) = (changes / "archive").glob(
                "*-compact-mcp-interface/operations.md"
            )
        mapping = re.findall(
            r"^\| `([a-z_.]+)` \| `([a-z_.]+)`", table.read_text(), re.MULTILINE
        )
        cases = json.loads((REFERENCE / "cases.json").read_text())
        self.assertCountEqual(
            [(row["call"], row["key"]) for row in cases],
            [pair for pair in mapping if pair[0] != "execute"],
        )
        self.assertEqual(len({row["key"] for row in cases}), 39)
        self.assertCountEqual(
            [row["call"] for row in cases if row["effect"] == "write"],
            [
                "execute.questions",
                "execute.resource",
                "execute.resource_edit",
                "init",
                "bundle_create",
                "transaction_recover",
                "move_apply",
                "test_record.publish",
                "test_record.sync",
                "test_record.reconcile",
                "test_record.record",
                "test_record.import",
            ],
        )
        self.assertEqual(
            [row["call"] for row in cases if row["effect"] == "run"], ["test_run"]
        )

    def test_collection_selects_the_subject_route(self):
        from tests.mcp_baseline.replay import request

        for row in json.loads((REFERENCE / "cases.json").read_text()):
            with self.subTest(call=row["call"]):
                tool, _, op = row["call"].partition(".")
                for args in (row["args"], row["reject"]):
                    old = request(row, args, compact=False)
                    new = request(row, args, compact=True)
                    self.assertEqual(
                        old, (tool, {**args, **({"operation": op} if op else {})})
                    )
                    if tool in ("ask", "test_run", "show_interview"):
                        self.assertEqual(new, old)
                    else:
                        self.assertEqual(
                            new,
                            ("execute", {"operation": row["key"], "arguments": args}),
                        )
