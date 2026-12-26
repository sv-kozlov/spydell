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
from spydell.state import Project, StateError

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

    def test_custom_schema_without_tracking(self):
        target = self.root / "openspec/schemas/qa-design"
        shutil.copytree(ROOT / "openspec/schemas/spydell-design", target)
        schema = target / "schema.yaml"
        schema.write_text(schema.read_text().replace("  tracks: tasks.md\n", "")
                          .replace("name: spydell-design", "name: qa-design"))
        self.write(".openspec.yaml", "schema: qa-design\nskip_specs: true\n")
        shutil.rmtree(self.path / "specs")
        versions = []
        for mark in ("x", " "):
            self.write("tasks.md", f"- [{mark}] 1.1 Model\n")
            before = snapshot(self.root)
            result = self.reader.call("execute", {
                "operation": "action", "action": "verify", "change": "reader-demo",
            })
            self.assertEqual(result["mode"], "not_applicable")
            self.assertFalse(result["candidates"])
            self.assertFalse(result["authorized"])
            self.assertFalse(result["evidence_complete"])
            self.assertEqual(before, snapshot(self.root))
            versions.append(result["revision"])
            draft = self.reader.call("execute", {"operation": "next"})["draft"]
            self.assertEqual(draft["changes"]["reader-demo"]["total"], 0)
            brief = self.reader.call("execute", {"operation": "next", "brief": "Model"})["brief"]
            self.assertIsNone(brief["match"])
            self.assertNotIn("tasks.md", brief["changes"]["reader-demo"])
            self.assertEqual(before, snapshot(self.root))
        self.assertNotEqual(*versions)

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

    def test_templates_use_real_ids_and_open_spec_tracks_only_written_tasks(self):
        from spydell.resource_writer import write

        (self.root / 'docs/.spydell').mkdir(parents=True)
        templates = ROOT / 'openspec/schemas/spydell/templates'
        self.write('tasks.md', (templates / 'tasks.md').read_text().replace(
            '## 1. <!-- Task Group Name --> — <!-- class/effort -->, group A',
            '## 1. Model — strong/high, group A'))
        self.write('specs/billing/spec.md', (templates / 'spec.md').read_text())
        self.write('acceptance/qa-plan.md', (templates / 'qa-plan.md').read_text())

        def native():
            return json.loads(subprocess.check_output(
                ['openspec', 'instructions', 'apply', '--change', 'reader-demo', '--json'], cwd=self.root))

        self.assertEqual(native().get('tasks', []), [])
        name = 'openspec/changes/reader-demo/'
        req = write(self.reader.project, 'reader-demo', {'kind':'requirement','path':name+'specs/billing/spec.md',
            'section':'ADDED Requirements','title':'Billing','text':'Billing MUST work.',
            'scenario':{'title':'Amount','when':'loaded','then':'total is shown'}})
        task = write(self.reader.project, 'reader-demo', {'kind':'task','path':name+'tasks.md',
            'section':'1. Model — strong/high, group A','text':'Implement billing.', 'dependencies':[],
            'references':[{'label':'Requirement','target':req['link'],'type':'req'}]})
        case = write(self.reader.project, 'reader-demo', {'kind':'qa','path':name+'acceptance/qa-plan.md',
            'section':'Cases','case':{'role':'Tester','preconditions':'Ready','actions':'Use','expected':'Works',
                                     'observed':'Inspect','scenario':'Amount','executor':'Agent'}})
        applied = native()
        self.assertEqual((req['id'], task['id'], case['id']), ('REQ1', '1.1', 'Q01'))
        self.assertEqual(len(applied['tasks']), 1)
        self.assertIn('action=implement', applied['instruction'])
        self.assertIn('source=guide', applied['instruction'])

    def test_apply_returns_lifecycle_actions_and_stops_on_invalid_configuration(self):
        import yaml

        config = {'schema': 'spydell', 'lifecycle': {
            'actions': {'project-check': {'instructions': 'Check project conditions.'}},
            'triggers': [{'on': 'change.apply.before', 'action': 'project-check', 'mode': 'auto'}]}}
        path = self.root / 'openspec/config.yaml'
        path.write_text(yaml.safe_dump(config), encoding='utf-8')
        request = {'operation': 'action', 'action': 'implement', 'change': 'reader-demo'}
        valid = self.reader.call('execute', request)
        self.assertEqual(valid['lifecycle']['before'][0]['id'], 'project-check')
        self.assertFalse(valid['authorized'])
        config['lifecycle']['triggers'][0]['mode'] = 'invalid'
        path.write_text(yaml.safe_dump(config), encoding='utf-8')
        invalid = self.reader.call('execute', request)
        self.assertIn('lifecycle_error', invalid)
        self.assertTrue(any('lifecycle' in item for item in invalid['issues']))
        self.assertIn('СТОП', invalid['next'])

    def test_single_read_ignores_unrelated_nonstandard_name(self):
        shutil.copytree(self.path, self.path.with_name("new idea"))
        self.assertTrue(self.reader.project.read("reader-demo").valid)
        with self.assertRaisesRegex(StateError, "идентификатор"):
            self.reader.call("execute", dict(operation="next"))

    def test_catalog_cannot_cross_projects_or_survive_listing_change(self):
        project = self.reader.project
        catalog = project.catalog()
        other = self.root.parent / "other"
        other.mkdir()
        with self.assertRaisesRegex(StateError, "другого проекта"):
            Project(other).read("reader-demo", catalog=catalog)
        self.path.with_name("new-package").mkdir()
        with self.assertRaisesRegex(StateError, "состав пакетов"):
            project.read("reader-demo", catalog=catalog)

    def test_reject_schema_change_during_native_read(self):
        original = Project._json
        schema = self.root / "openspec/schemas/spydell/schema.yaml"

        def change_tracking(project, *args):
            result = original(project, *args)
            if args[0] == "validate":
                schema.write_text(schema.read_text().replace("tracks: tasks.md", "tracks: other.md"))
            return result

        with patch.object(Project, "_json", change_tracking):
            with self.assertRaises(StateError):
                self.reader.project.read("reader-demo")

    def test_snapshot_expires_on_configuration_change(self):
        state = self.reader.project.read("reader-demo")
        (self.root / "openspec/config.yaml").write_text("schema: spydell\n")
        with self.assertRaises(StateError):
            state.check_current()

    def test_dependencies_use_one_graph(self):
        from spydell import graph

        calls = []
        original = graph.analyze

        def count(*args, **kwargs):
            calls.append(1)
            return original(*args, **kwargs)

        with patch("spydell.readiness.analyze", count), patch.object(graph, "analyze", count):
            result = self.reader.call("execute", dict(operation="dependencies", change="reader-demo"))
        self.assertIn("1.2", result["dependencies"])
        self.assertEqual(len(calls), 1)

    def test_finish_refuses_changes_during_archive_guidance(self):
        original = Project._json
        for name in ('specs/billing/spec.md', 'acceptance.md', 'tasks.md'):
            with self.subTest(file=name):
                def concurrent(project, *args):
                    if args[:2] == ('instructions', 'archive'):
                        path = self.path / name
                        body = path.read_text() if path.exists() else ''
                        self.write(name, body.replace('[x]', '[ ]') + '\nChanged\n')
                    return original(project, *args)
                with patch.object(Project, '_json', concurrent):
                    with self.assertRaisesRegex(StateError, 'Пакет изменился'):
                        self.reader.call('execute', dict(operation='action', action='finish',
                                                         change='reader-demo', build='19'))

    def test_archive_instructions_include_spydell_checks(self):
        shutil.copyfile(ROOT / 'openspec/config.example.yaml', self.root / 'openspec/config.yaml')
        payload = json.loads(subprocess.check_output(
            ['openspec', 'instructions', 'archive', '--change', 'reader-demo', '--json'], cwd=self.root))
        guidance = '\n'.join(payload['operationGuidance'])
        self.assertIn('action=verify', guidance)
        self.assertIn('action=finish', guidance)
        self.assertIn('source=guide', guidance)

    def test_project_guidance_is_delivered_once_per_recipient_and_changes_are_visible(self):
        import yaml

        config = {'schema': 'spydell', 'context': 'Keep the original data.',
                  'operations': {'apply': {'guidance': ['Keep the original data.', 'Run the integration check.']}}}
        path = self.root / 'openspec/config.yaml'
        path.write_text(yaml.safe_dump(config), encoding='utf-8')
        request = {'operation': 'action', 'action': 'implement', 'change': 'reader-demo',
                   'session': 's1', 'recipient': 'lead'}
        first = self.reader.call('execute', request)['project_guidance']
        self.assertTrue(first['complete'], first)
        self.assertEqual(len(first['hits']), 2)
        self.assertEqual(first['hits'][0]['roles'], ['context', 'operationGuidance'])
        repeated = self.reader.call('execute', {**request, 'previous': first['version']})['project_guidance']
        self.assertEqual(repeated['mode'], 'delta')
        self.assertEqual(repeated['hits'], [])
        other = self.reader.call('execute', {**request, 'recipient': 'other', 'previous': first['version']})['project_guidance']
        self.assertEqual(other['mode'], 'full')
        config['operations']['apply']['guidance'][1] = 'Run the updated integration check.'
        path.write_text(yaml.safe_dump(config), encoding='utf-8')
        changed = self.reader.call('execute', {**request, 'previous': first['version']})['project_guidance']
        self.assertIn('Run the updated integration check.', str(changed['hits']))
        self.assertNotIn('Keep the original data.', str(changed['hits']))
        self.assertTrue(changed['replaced'])

    def test_many_project_rules_are_never_silently_truncated(self):
        import yaml
        path = self.root / 'openspec/config.yaml'
        guidance = [f'rule-{i}' for i in range(300)]
        path.write_text(yaml.safe_dump({'schema': 'spydell', 'operations': {'apply': {'guidance': guidance}}}))
        request = {'operation': 'action', 'action': 'implement', 'change': 'reader-demo',
                   'session': 's-many', 'recipient': 'lead'}
        first = self.reader.call('execute', request)['project_guidance']
        self.assertTrue(first['complete'], first)
        self.assertEqual(len(first['hits']), len(guidance))
        again = self.reader.call('execute', {**request, 'previous': first['version']})['project_guidance']
        self.assertTrue(again['complete'], again)
        self.assertEqual(again['hits'], [])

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
                    request = {"operation": operation, "arguments": {"change": "reader-demo"}}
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
                    cmd = [sys.executable, "-m", "spydell", *options]
                    cmd += (
                        ["ask", kwargs["question"]]
                        if name == "ask"
                        else ["check", name]
                    )
                    for k, v in args.items():
                        if k == "question":
                            continue
                        if k == "paths":
                            cmd.extend(["--path", v[0]])
                        elif v is True:
                            cmd.append("--" + k)
                        else:
                            cmd.extend(["--" + k, str(v)])
                    before = snapshot(self.root)
                    request = args if method == "ask" else {"operation": name, "arguments": args}
                    response = await client.call_tool(method, request)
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
                self.assertIn("grants no permission to archive", str(guidance))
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
