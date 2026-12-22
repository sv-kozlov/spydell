"""Native OpenSpec compatibility without generated skills or the user's configuration."""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.core import Reader
from spydell.state import Project

ROOT = Path(__file__).resolve().parents[1]


def snapshot(folder):
    return {
        str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*")
        if p.is_file()
    }


@unittest.skipUnless(shutil.which("openspec"), "Requires the OpenSpec CLI")
class NativeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.root = home / "project"
        self.path = self.root / "openspec/changes/reader-demo"
        self.path.mkdir(parents=True)
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        self.write(".openspec.yaml", "schema: spydell\n")
        self.write(
            "proposal.md",
            "# Reader\n\n## Why\nReliable totals.\n\n## What Changes\nRead a total.\n",
        )
        self.write("design.md", "## Context\nRead only\n")
        self.spec = "## ADDED Requirements\n\n### Requirement: Billing\nThe invoice MUST show a total.\n\n#### Scenario: Amount\n- **WHEN** loaded\n- **THEN** total is shown\n"
        self.write("specs/billing/spec.md", self.spec)
        self.write(
            "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test |\n|---|---|---|\n| Billing | Amount | test_amount |\n",
        )
        self.write("tasks.md", "- [x] 1.1 Model\n- [ ] 1.2 Screen\n- [ ] 1.3 Metrics\n")
        self.reader = Reader(Project(self.root))
        env = patch.dict(
            os.environ,
            HOME=str(home),
            XDG_CONFIG_HOME=str(home / "cfg"),
            OPENSPEC_TELEMETRY="0",
            DO_NOT_TRACK="1",
        )
        env.start()
        self.addCleanup(env.stop)

    def write(self, relative, body):
        path = self.path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def test_native_legacy_then_explicit(self):
        for explicit in [False, True]:
            if explicit:
                self.write(
                    "tasks.md",
                    "- [ ] 1.1 Screen. Зависит от 1.3.\n- [ ] 1.2 Metrics. Зависит от — нет.\n- [ ] 1.3 Model. Зависит от — нет.\n",
                )
                self.write(
                    "acceptance/qa-plan.md",
                    "User QA not applicable: isolated batch job.",
                )
            before = snapshot(self.root)
            original = json.loads(
                subprocess.check_output(
                    [
                        "openspec",
                        "instructions",
                        "apply",
                        "--change",
                        "reader-demo",
                        "--json",
                    ],
                    cwd=self.root,
                )
            )
            result = self.reader.call(
                "execute", {"operation": "readiness", "change": "reader-demo"}
            )
            self.assertEqual(result["progress"], original["progress"])
            self.assertEqual(result["cli"], "ready")
            self.assertEqual(result["ready"], ["1.2", "1.3"])
            if not explicit:
                self.assertIn("1.3", result["blockers"])
            self.assertEqual("qa-plan" in str(result["issues"]), not explicit)
            self.assertFalse(result["authorized"])
            self.assertEqual(before, snapshot(self.root))

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP SDK")
    def test_q67_both_transports(self):
        import asyncio

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        self.write(
            "specs/billing/spec.md",
            self.spec
            + "\n#### Scenario: Amount\n- **WHEN** missing\n- **THEN** show error\n",
        )
        before = snapshot(self.root)
        options = ["--root", str(self.root)]

        async def run():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "spydell", *options, "mcp"],
                env=dict(os.environ),
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
                await client.initialize()
                for operation in ("coverage", "readiness"):
                    request = {"operation": operation, "change": "reader-demo"}
                    response = await client.call_tool("execute", request)
                    self.assertFalse(response.isError, response)
                    direct = json.loads(
                        await asyncio.to_thread(
                            subprocess.check_output,
                            [
                                sys.executable,
                                "-m",
                                "spydell",
                                *options,
                                "check",
                                operation,
                                "--change",
                                "reader-demo",
                            ],
                        )
                    )
                    self.assertEqual(json.loads(response.content[0].text), direct)
                    self.assertIn("неоднознач", str(direct["issues"]))
                    self.assertFalse(direct.get("candidates"))

        asyncio.run(run())
        self.assertEqual(before, snapshot(self.root))

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP SDK")
    def test_stage_review_both_transports(self):
        import asyncio

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        from spydell.readiness import revision

        options = ["--root", str(self.root)]
        self.write("openapi.yaml", "openapi: 3.1.0\ninfo: {version: v1}\npaths: {}")
        self.write("../other/proposal.md", "Other confidential document")
        self.write(
            "tasks.md",
            "- [x] 1.1 Model. Зависит от — нет.\n- [ ] 1.2 Screen. Зависит от 1.1.\n- [ ] 1.3 Metrics. Зависит от — нет.\n",
        )
        self.write("design.md", "## Open Questions\n- [ ] 1.1 R1_Q2 — срок?\n")
        self.write(
            "specs/billing/spec.md",
            self.spec
            + "\n#### Scenario: Missing\n- **WHEN** missing\n- **THEN** show error\n",
        )
        self.write(
            "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test |\n|---|---|---|\n| Billing | Amount | Q01 |\n| Billing | Missing | Q02 |\n",
        )
        self.write(
            "acceptance/qa-plan.md",
            "| ID | Role | Scenario | Actions | Preconditions | Expected result | Observed by | Executor |\n|---|---|---|---|---|---|---|---|\n| Q01 | user | Amount | load | present | amount | screen | agent |\n| Q02 | user | Missing | load | absent | error | screen | agent |\n",
        )
        rev = revision(self.path)
        self.write(
            "acceptance/spec-review.md",
            f"Независимое ревью: готово\nПроверенная редакция: {rev}\nПроверено 1.1: {rev} proof.md",
        )

        def qa(version, last):
            self.write(
                "acceptance/qa-report.md",
                f"Редакция плана: {version}\nСборка: 7\n| ID | Статус | Доказательство |\n|---|---|---|\n| Q01 | пройден | shot1 |\n"
                + last,
            )

        async def run():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "spydell", *options, "mcp"],
                env=dict(os.environ),
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
                await client.initialize()

                async def pair(name, **kwargs):
                    method = "ask" if name == "ask" else "execute"
                    args = {"change": "reader-demo", **kwargs}
                    if kwargs.get("source") == "guide":
                        args.pop("change")
                    if method == "execute":
                        args["operation"] = name
                    cmd = [sys.executable, "-m", "spydell", *options]
                    cmd += (
                        ["ask", kwargs["question"]]
                        if name == "ask"
                        else ["check", name]
                    )
                    for k, v in args.items():
                        if k in {"operation", "question"}:
                            continue
                        if k == "paths":
                            cmd.extend(["--path", v[0]])
                        elif v is True:
                            cmd.append("--" + k)
                        else:
                            cmd.extend(["--" + k, str(v)])
                    before = snapshot(self.root)
                    response = await client.call_tool(method, args)
                    self.assertFalse(response.isError, response)
                    direct = json.loads(
                        await asyncio.to_thread(subprocess.check_output, cmd)
                    )
                    self.assertEqual(json.loads(response.content[0].text), direct)
                    self.assertEqual(snapshot(self.root), before)
                    return direct

                wrong = await pair(
                    "ask",
                    question="Other",
                    paths=["./openspec/changes/other/proposal.md"],
                )
                self.assertFalse(wrong["complete"])
                self.assertNotIn("confidential", str(wrong))
                data = await pair("ask", question="all", full=True)
                self.assertIn(
                    "openspec/changes/reader-demo/openapi.yaml",
                    {h["path"] for h in data["hits"]},
                )
                page = await pair("ask", question="all", full=True, limit=10)
                modified = page["cursor"].split(":")[0] + ":87"
                self.assertTrue(
                    (
                        await pair(
                            "ask", question="all", full=True, limit=10, cursor=modified
                        )
                    )["restart"]
                )
                guidance = await pair(
                    "ask", question="синхронизация", source="guide", action="finish"
                )
                self.assertIn("не даёт разрешения на архивирование", str(guidance))
                implementation = await pair("action", action="implement", task="1.3")
                self.assertEqual(implementation["checkpoint"]["task"], "1.3")
                self.assertEqual(implementation["candidates"], ["1.3"])
                self.assertFalse(implementation["authorized"])
                gate = await pair("readiness")
                self.assertEqual(gate["candidates"], ["1.3"])
                self.assertIn("R1_Q2", str(gate["blockers"]["1.2"]))
                success = "| Q02 | пройден | shot2 |\n"
                for version, last, complete in [
                    (rev, "", False),
                    (rev, "| Q02 | не пройден | bug |\n", False),
                    ("old", success, False),
                    (rev, success, True),
                ]:
                    qa(version, last)
                    result = await pair("coverage")
                    self.assertTrue(result["structure_valid"])
                    self.assertEqual(result["evidence_complete"], complete)

        asyncio.run(run())
