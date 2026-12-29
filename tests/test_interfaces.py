"""Both transports operate on the same fixtures, with no background services."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from spydell.core import Reader
from spydell.state import Project

HAS_MCP = importlib.util.find_spec("mcp") is not None


class Interfaces(unittest.TestCase):
    def test_project_review_preview_and_complete_sources(self):
        root = Path(__file__).resolve().parents[1]
        reader = Reader(Project(root))
        path = "openspec/changes/own-agent-workflow/acceptance/spec-review.md"
        args = dict(question="Не проверено", budget=10,
                    paths=[path + "#результат-повторного-ревью"])
        preview = reader.call("ask", args)
        self.assertEqual([h["path"] for h in preview["hits"]], [path])
        self.assertEqual({Path(e["target"]).name for e in preview["deferred_evidence"]},
                         {"tasks.md", "spec-matrix.md"})
        self.assertFalse(preview["complete"])
        expanded = reader.call("ask", dict(args, include_evidence=True, limit=8_000_000))
        self.assertTrue(expanded["complete"], expanded["issues"])
        by_path = {h["path"]: h for h in expanded["hits"]}
        for item in preview["deferred_evidence"]:
            target = item["target"]
            rows = [h for h in expanded["hits"] if h["path"] == target]
            self.assertTrue(all(h["required"] and "evid" in h["link_types"] for h in rows))
            self.assertEqual(" ".join(h["text"] for h in rows).split(),
                             (root / target).read_text(encoding="utf-8").split())
        self.assertEqual(set(by_path), {path, *(i["target"] for i in preview["deferred_evidence"])})
        self.assertNotIn("docs/.spydell/agent-workflow/artifacts/stage-4-evidence.json",
                         reader.indexes[root]._cache)
        self.assertIn("Вложенные", str(expanded["notes"]))

    def test_project_review_keeps_rule_and_all_requested_scenarios(self):
        root = Path(__file__).resolve().parents[1]
        path = "openspec/changes/own-agent-workflow/acceptance/spec-review.md"
        answer = Reader(Project(root)).call("ask", {
            "question": "Итог обсуждения с владельцем",
            "paths": [path + "#итог-обсуждения-с-владельцем"],
            "limit": 100_000,
        })
        self.assertTrue(answer["complete"], answer["issues"])
        rules = [h for h in answer["hits"] if "rule" in h.get("link_types", [])]
        self.assertEqual(" ".join(h["text"] for h in rules).split(),
                         (root / "skills/spydell-grilling/SKILL.md").read_text(encoding="utf-8").split())
        reqs = [h["text"] for h in answer["hits"] if "req" in h.get("link_types", [])]
        self.assertEqual([s.split()[2] for s in reqs if s.startswith("### Requirement:")],
                         ["P5", "P6", "P7"])
        self.assertEqual(sum(s.startswith("#### Scenario:") for s in reqs), 9)
        self.assertEqual(len({h["path"] for h in answer["hits"]}), 3)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.docs = self.root / "docs/.spydell/topic"
        self.docs.mkdir(parents=True)
        self.map = self.docs / "map.md"
        self.map.write_text(
            "# Карта\n\n| R9_Q11 | Владелец, №11 | Нельзя записывать изменения. |\n"
        )
        self.reader = Reader(Project(self.root))

    def test_strict_inputs(self):
        for name, args in [
            ("run", {}),
            ("ask", {"question": "ok", "root": "/"}),
            ("execute", {"operation": "archive", "change": "demo"}),
            ("execute", {"operation": "readiness", "change": "../demo"}),
            ("ask", {"question": "a", "limit": -1}),
            ("ask", {"question": "X", "history": "false"}),
            ("ask", {"question": "hello", "paths": ["../.git/config"]}),
            ("ask", {"question": "a", "action": "verify", "defer_evidence": True}),
            ("ask", {"question": "a", "action": "finish", "defer_evidence": True}),
            ("ask", {"question": "a", "change": "demo", "full": True, "defer_evidence": True}),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.reader.call(name, args)

    def test_deferred_evidence_is_incomplete_in_reader_and_cli(self):
        self.map.write_text('# Карта\nРезультат [отчёт](proof.md "spydell:evid")')
        (self.docs / "proof.md").write_text("Проверено на сборке B1")
        args = {"question": "Результат", "defer_evidence": True}
        answer = self.reader.call("ask", args)
        self.assertFalse(answer["complete"])
        self.assertFalse(answer["authorized"])
        self.assertEqual(len(answer["deferred_evidence"]), 1)
        self.assertFalse(any(h["path"].endswith("proof.md") for h in answer["hits"]))
        cli = self.cli("ask", "Результат", "--defer-evidence")
        self.assertEqual(cli["deferred_evidence"], answer["deferred_evidence"])
        self.assertFalse(cli["complete"])
        normal = self.reader.call("ask", {"question": "Результат"})
        self.assertEqual(normal["deferred_evidence"], answer["deferred_evidence"])

    def test_inspection_bounds_evidence_branch_but_retains_mandatory_links(self):
        self.map.write_text('# Result\n[proof](proof.md "spydell:evid") '
                            '[policy](policy.md "spydell:rule") [old](old.md)')
        (self.docs / "proof.md").write_text("[details](details.md)")
        (self.docs / "details.md").write_text("x" * 8000)
        (self.docs / "policy.md").write_text('[terms](terms.md "spydell:req")')
        (self.docs / "terms.md").write_text("MUST work")
        (self.docs / "old.md").write_text("Legacy restriction")
        args = {"question": "Result", "budget": 200, "paths": [str(self.map.relative_to(self.root))]}
        answer = self.reader.call("ask", args)
        self.assertFalse(answer["complete"])
        self.assertFalse(answer["required_complete"])
        self.assertEqual(len(answer["deferred_evidence"]), 1)
        self.assertNotIn(answer["deferred_evidence"][0]["target"], self.reader.indexes[self.root]._cache)
        self.assertEqual({Path(h["path"]).name for h in answer["hits"]},
                         {"map.md", "policy.md", "terms.md", "old.md"})
        for extra in ({"include_evidence": True}, {"action": "verify"}, {"action": "finish"}):
            full = self.reader.call("ask", {**args, **extra})
            self.assertTrue(full["complete"], full["issues"])
            self.assertNotIn("x" * 8000, str(full["hits"]))
            self.assertIn("[details](details.md)", str(full["hits"]))
            self.assertNotIn(str((self.docs / "details.md").relative_to(self.root)),
                             self.reader.indexes[self.root]._cache)
        with self.assertRaises(ValueError):
            self.reader.call("ask", dict(args, include_evidence=True, defer_evidence=True))

    def test_mandatory_id_must_resolve_once_even_without_a_range(self):
        target = self.docs / "spec.md"
        target.write_text("### Requirement: R5 First\nMUST persist.\n"
                          "### Requirement: R5 Second\nMUST discard.")
        for role in ("rule", "req"):
            for code in ("R4", "R5", "R4–R5"):
                with self.subTest(role=role, code=code):
                    self.map.write_text(f'# Result\n[{code}](spec.md "spydell:{role}")')
                    answer = self.reader.call("ask", {"question": "Result"})
                    self.assertFalse(answer["complete"])
                    self.assertFalse(answer["required_complete"])
                    self.assertIn("spec.md", str(answer["issues"]))
                    self.assertIn("MUST persist", str(answer["hits"]))
                    self.assertIn("MUST discard", str(answer["hits"]))

    def test_ambiguous_mandatory_ranges_cannot_reuse_whole_document_success(self):
        (self.docs / "spec.md").write_text("### Requirement: P1 First\nMUST persist.")
        for label in ("1.2–1.3", "№ 1–№ 3", "R1_Q1–R2_Q3", "P1–P200", "P1–Q2"):
            with self.subTest(label=label):
                self.map.write_text('# Result\n[all](spec.md "spydell:req")\n'
                                    f'[{label}](spec.md "spydell:req")')
                answer = self.reader.call("ask", {"question": "Result"})
                self.assertFalse(answer["complete"])
                self.assertIn("spec.md", str(answer["issues"]))
                self.assertIn("MUST persist", str(answer["hits"]))

    def test_typed_contract_is_not_claimed_complete_after_partial_parsing(self):
        self.map.write_text('# Карта\n[правило](../../../api.yaml "spydell:rule")')
        (self.root / "api.yaml").write_text(
            "openapi: 3.1.0\ninfo: {version: v1}\ncomponents:\n"
            "  schemas:\n    Item:\n      type: object\n      properties:\n"
            "        code: {type: string}\n"
        )
        answer = self.reader.call("ask", {"question": "правило"})
        self.assertFalse(answer["complete"])
        self.assertIn("контракт разобран выборочно", str(answer["issues"]))

    def test_explicit_json_sources_obey_access_size_and_type_checks(self):
        from spydell.index import MAX_EVIDENCE_BYTES
        folder = self.docs / "artifacts"
        folder.mkdir()
        for name, body in (("credentials.json", '{"value":"private"}'),
                           ("token.json", '{"value":"private"}'),
                           ("big.json", '["' + "z" * MAX_EVIDENCE_BYTES + '"]'),
                           ("bad.json", '{"message": NaN}')):
            (folder / name).write_text(body)
            self.map.write_text(f"# Report\n[source](artifacts/{name})")
            answer = self.reader.call("ask", {"question": "Report"})
            self.assertFalse(answer["complete"], name)
            self.assertFalse(any(h["kind"] == "data" for h in answer["hits"]))
        (folder / "api.json").write_text('{"message":"Verified [link](missing.md)"}')
        self.map.write_text('# Report\n[source](artifacts/api.json)')
        answer = self.reader.call("ask", {"question": "Report"})
        self.assertTrue(answer["complete"], answer["issues"])
        self.assertEqual(answer["hits"][1]["kind"], "data")
        (self.docs / "api.json").write_text('{"message":"invalid contract"}')
        self.map.write_text('# Report\n[source](api.json)')
        self.assertFalse(self.reader.call("ask", {"question": "Report"})["complete"])

    def test_linked_data_is_inert_and_contract_detection_stays_strict(self):
        self.map.write_text("# Plan\n[one](plan.json) [two](records.yaml)")
        plan = self.docs / "plan.json"
        plan.write_text('[{"message":"Verified [link](missing.md)"}]')
        (self.docs / "records.yaml").write_text("items: [one, two]")
        args = {"question": "Plan", "paths": [str(self.map.relative_to(self.root))]}
        result = self.reader.call("ask", args)
        self.assertTrue(result["complete"], result["issues"])
        self.assertEqual([h["kind"] for h in result["hits"][1:]], ["data", "data"])
        self.assertNotIn("comparison", result)
        for invalid in ('{"bad":', '{"a":1,"a":2}', '{"openapi":"3.1.0"}'):
            plan.write_text(invalid)
            result = self.reader.call("ask", args)
            self.assertFalse(any(h["kind"] == "data" and h["path"].endswith("plan.json")
                                 for h in result["hits"]))
            self.assertFalse(result["complete"], result)

    def test_changing_link_type_invalidates_previous_context(self):
        self.map.write_text('# Карта\nРезультат [отчёт](proof.md "spydell:evid")')
        (self.docs / "proof.md").write_text("Правило сохранения")
        args = {"question": "Результат", "session": "s", "recipient": "r", "include_evidence": True}
        first = self.reader.call("ask", args)
        old = next(h for h in first["hits"] if h["path"].endswith("proof.md"))
        self.assertEqual(old["link_types"], ["evid"])
        self.map.write_text(self.map.read_text().replace("spydell:evid", "spydell:rule"))
        second = self.reader.call("ask", {**args, "previous": first["version"]})
        self.assertNotEqual(first["version"], second["version"])
        new = next(h for h in second["hits"] if h["path"].endswith("proof.md"))
        self.assertEqual(new["link_types"], ["rule"])
        self.assertTrue(new["required"])

    def test_comparison(self):
        spec = self.root / "openspec/specs/records/spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("# Срок хранения\n\nСрок хранения: 30 дней")
        goal = self.root / "openspec/changes/extend/proposal.md"
        goal.parent.mkdir(parents=True)
        goal.write_text("Согласовано. Срок хранения: 90 дней")
        (self.docs / "report.md").write_text("Проверено. Срок хранения: 7 дней")
        r = self.reader.call("ask", {"question": "Срок хранения"})
        self.assertTrue(r["comparison"]["goal"])
        self.assertEqual(r["comparison"]["deviations"][0]["actual"], "7 дней")
        one_page = self.reader.call("ask", {"question": "Срок хранения", "limit": 1000000})
        self.assertEqual(one_page["comparison"], r["comparison"])

    def test_large_ask_pages_without_exposing_unpaged_comparison(self):
        from spydell.context import AUTO_PAGE_CHARS

        (self.root / "AGENTS.md").write_text(
            "# Ограничение\nНельзя изменять архив. " + "x" * (AUTO_PAGE_CHARS + 100),
            encoding="utf-8",
        )
        args = {"question": "ограничение", "budget": 1}
        first = self.reader.call("ask", args)
        self.assertEqual(first["page_limit"], AUTO_PAGE_CHARS)
        self.assertFalse(first["complete"])
        self.assertNotIn("comparison", first)
        self.assertTrue(first.get("cursor"))
        second = self.reader.call("ask", {
            **args, "limit": first["page_limit"], "cursor": first["cursor"]
        })
        self.assertNotIn("comparison", second)
        self.assertTrue(second["complete"])
        self.assertEqual(
            "".join(h["text"] for h in first["hits"] + second["hits"]),
            (self.root / "AGENTS.md").read_text(encoding="utf-8").rstrip(),
        )

    def test_api_rule(self):
        for name, value in [("api.yaml", "string"), ("copy.openapi.yaml", "integer")]:
            (self.root / name).write_text(
                "openapi: 3.1.0\ninfo: {version: v1}\ncomponents:\n  schemas:\n    Item:\n      properties:\n        code: {type: "
                + value
                + "}\n"
            )
        args = {"question": "Item.code"}
        self.assertTrue(self.reader.call("ask", args)["issues"])
        (self.root / "AGENTS.md").write_text("Источник API v1: api.yaml")
        after = self.reader.call("ask", args)
        self.assertEqual(after["comparison"]["differences"][0]["expected"], "string")
        self.assertFalse(after["issues"])
        (self.root / "AGENTS.md").write_text(
            "Источник API v1: api.yaml\nИсточник API v1: copy.openapi.yaml"
        )
        self.assertTrue(self.reader.call("ask", args)["issues"])

    def cli(self, *args):
        d = subprocess.run(
            [sys.executable, "-m", "spydell", "--root", str(self.root), *args],
            check=False,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(d.returncode, 0, d.stderr)
        return json.loads(d.stdout)

    @unittest.skipUnless(HAS_MCP, "MCP SDK")
    def test_stdio(self):
        import asyncio
        import tomllib

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        root = Path(__file__).resolve().parents[1]
        with (root / "pyproject.toml").open("rb") as stream:
            version = tomllib.load(stream)["project"]["version"]
        running = self.cli("doctor")["running"]
        self.assertEqual(running["version"], version)
        self.assertRegex(running["build"], r"^[0-9a-f]{64}$")

        async def run():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "spydell", "--root", str(self.root), "mcp"],
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
                server = (await client.initialize()).serverInfo
                self.assertEqual(server.version, f"{version}+{running['build']}")
                from evals.check_codex_mcp import REQUIRED

                tools = {t.name: t for t in (await client.list_tools()).tools}
                self.assertEqual(set(tools), {"ask", "execute", "show_interview", "test_run"})
                self.assertEqual(set(tools), REQUIRED)
                self.assertTrue(tools["ask"].annotations.readOnlyHint)
                self.assertFalse(tools["execute"].annotations.readOnlyHint)
                self.assertFalse(tools["execute"].annotations.openWorldHint)
                self.assertTrue(tools["test_run"].annotations.openWorldHint)
                for tool in tools.values():
                    self.assertTrue(tool.description)
                    self.assertNotRegex(tool.description, r"[А-Яа-яЁё]")
                card = tools["show_interview"]
                self.assertTrue(card.annotations.readOnlyHint)
                self.assertIn("native questions", card.description)
                self.assertEqual(card.meta["openai/ui"]["preferredModelDisplayMode"], "inline")
                uri = card.meta["ui"]["resourceUri"]
                self.assertEqual([str(r.uri) for r in (await client.list_resources()).resources], [uri])
                html = (await client.read_resource(uri)).contents[0]
                self.assertEqual(html.mimeType, "text/html;profile=mcp-app")
                payload = {"title": "Сценарий 72819", "questions": [
                    {"number": 17, "id": "Q17", "text": "Какая схема?", "options": [
                        {"label": "Общая", "diagram": {"steps": ["Пуск", ["А", "Б"], "Итог"]}},
                        {"label": "По очереди", "diagram": {"links": [{"from": "А", "to": "Б", "label": "акт"}]}}]},
                    {"text": "Что учесть?"}]}
                before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
                shown = await client.call_tool("show_interview", payload)
                self.assertFalse(shown.isError, shown)
                self.assertEqual(shown.structuredContent, {"interview": payload})
                for value in ("№17", "одновременно", "А — акт → Б", "Что учесть?"):
                    self.assertIn(value, shown.content[0].text)
                self.assertNotIn(payload["title"], (await client.read_resource(uri)).contents[0].text)
                for question in (
                    {"text": "Что учесть?"},
                    {"text": "Как поступить?", "options": [{"label": "А"}, {"label": "Б"}]},
                ):
                    plain = {"title": "Без графики", "questions": [question, {"text": "Почему?"}]}
                    refused = await client.call_tool("show_interview", plain)
                    self.assertTrue(refused.isError)
                    self.assertIsNone(refused.structuredContent)
                    self.assertIn("стандартную форму", refused.content[0].text)
                diagram = {"links": [{"from": "А", "to": "Б"}]}
                for visual in ({"diagram": diagram}, {"questions": [{"text": "Порядок?", "diagram": diagram}]}):
                    shown = await client.call_tool("show_interview", {**plain, **visual})
                    self.assertFalse(shown.isError, shown)
                for bad in [
                    {"questions": []}, {"path": "report.md"},
                    {"diagram": {"html": "bad"}}, {"diagram": {"steps": ["А"]}},
                    {"diagram": {"steps": ["a","b"], "links": [{"from":"a","to":"b"}]}},
                    {"questions": [{"text": " "}]}, {"questions": [{"text": "X", "multiple": True}]},
                    {"questions": [{"text": "X", "options": [{"label": "a"}, {"label": "A "}]}]},
                    {"questions": [{"text": "X", "number": 1}, {"text": "Y", "number": 1}]},
                    {"questions": [{"text": "X", "id": "a"}, {"text": "Y", "id": "a"}]},
                ]:
                    self.assertTrue((await client.call_tool("show_interview", {**payload, **bad})).isError, bad)
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

                plan = {"groups": [{"count": 8, "difficulty": "medium", "presentation": "shared",
                                    "visual_id": "floor"}], "visible_limit": 3}
                result = await client.call_tool(
                    "execute", {"operation": "question_plan", "arguments": {"plan": plan}}
                )
                self.assertFalse(result.isError, result)
                self.assertEqual(result.structuredContent, {"sizes": [3, 3, 2], "answer": "3, 3, 2"})
                self.assertEqual(json.loads(result.content[0].text), result.structuredContent)
                self.assertEqual(json.loads(result.content[0].text),
                                 self.cli("check", "question_plan", "--plan", json.dumps(plan)))

                review = {"review": {"draft": "Павел отмечает, что данные не утекают."}}
                checked = await client.call_tool(
                    "execute", {"operation": "question_plan", "arguments": {"plan": review}}
                )
                self.assertFalse(checked.isError, checked)
                checked_json = json.loads(checked.content[0].text)
                self.assertEqual([x["text"] for x in checked_json["review"]["signals"]],
                                 ["Павел отмечает", "не утекают"])
                self.assertEqual(checked_json,
                                 self.cli("check", "question_plan", "--plan", json.dumps(review)))
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

                async def ask(**options):
                    answer = await client.call_tool(
                        "ask", {"question": "№11", **options}
                    )
                    self.assertFalse(answer.isError, answer)
                    return json.loads(answer.content[0].text)

                self.assertEqual(await ask(), self.cli("ask", "№11"))
                # Q26: a partial copy can omit the map that owns this reference.
                foreign = self.root / "openspec/specs/other/spec.md"
                foreign.parent.mkdir(parents=True)
                foreign.write_text("### Requirement: F1 Export\nSee R9_Q11.\n")
                path = self.map.relative_to(self.root).as_posix()
                scoped = await ask(paths=[path])
                self.assertEqual(scoped, self.cli("ask", "№11", "--path", path))
                self.assertTrue(scoped["complete"])
                self.assertEqual([path], [h["path"] for h in scoped["hits"]])
                self.assertTrue(
                    (
                        await client.call_tool(
                            "execute", {"operation": "write", "arguments": {"change": "demo"}}
                        )
                    ).isError
                )
                self.assertTrue(
                    (
                        await client.call_tool("ask", {"question": "№11", "root": "/"})
                    ).isError
                )
                self.map.write_text(
                    self.map.read_text().replace("Нельзя", "Можно" * 80)
                )
                page = await ask(limit=80)
                self.map.write_text(self.map.read_text().replace("Можно", "Запрет"))
                updated = await ask(limit=80, cursor=page["cursor"])
                self.assertTrue(updated["restart"])
                self.assertFalse(updated["complete"])

                self.map.write_text('# Карта\nРезультат [отчёт](proof.md "spydell:evid")')
                (self.docs / "proof.md").write_text("Проверено на сборке B1")
                deferred = await client.call_tool(
                    "ask", {"question": "Результат", "defer_evidence": True}
                )
                self.assertFalse(deferred.isError, deferred)
                data = json.loads(deferred.content[0].text)
                self.assertEqual(data, self.cli("ask", "Результат", "--defer-evidence"))
                self.assertFalse(data["complete"])
                self.assertEqual(len(data["deferred_evidence"]), 1)

        asyncio.run(run())
