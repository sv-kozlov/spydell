"""Read-only live dashboard, from document discovery through HTTP responses."""

import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from spydell import dashboard
from spydell.dashboard_markdown import render
from spydell.dashboard_usage import summarize
from spydell.state import Project

PLAN = """# Tasks
Главный эпик: E1

## Инициатива I1 — Оплата
### Эпик E1 — Первая покупка
MVP: 1.1
Приёмка: 1.2
#### Задача G1 — Корзина
- [ ] 1.1 Добавление. Зависит от — нет.
- [ ] 1.2 Покупка. Зависит от 1.1.

```md
- [x] 99.1 Пример
```
"""


class LiveDashboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "docs/.spydell/shop"
        self.package = self.root / "openspec/changes/cart"
        self.folder.mkdir(parents=True)
        self.package.mkdir(parents=True)
        self.tasks = self.package / "tasks.md"
        self.tasks.write_text(PLAN)
        (self.folder / "map.md").write_text("# Магазин\n[Корзина](../../../openspec/changes/cart/proposal.md)")
        (self.package / "proposal.md").write_text("# Корзина")
        (self.root / "docs/product-map.md").write_text("# Billing\nProject goal: Покупки")
        self.board = dashboard.Dashboard(Project(self.root))

    def test_package_milestones_archive_and_reused_name(self):
        roadmap = self.folder / "roadmap.md"
        self.tasks.write_text(PLAN.replace("[ ]", "[x]"))
        tag, body = self.board.snapshot()
        project = json.loads(body)["project"]
        self.assertEqual(project["statusCounts"], {"tasks-complete": 1})
        self.assertEqual((project["kpis"]["epics"], project["kpis"]["taskGroups"]), (1, 1))
        self.assertEqual(project["waves"], [])
        for state, expected in (("реализован", "implemented"), ("accepted", "accepted")):
            roadmap.write_text(f"### S1 — Cart\nChange: cart\nСостояние: {state}\nВолна: 1\n")
            new, body = self.board.snapshot()
            self.assertNotEqual(new, tag)
            tag = new
            obj = json.loads(body)
            for entry in (obj["project"], obj["initiatives"][0]):
                self.assertEqual(entry["statusCounts"], {expected: 1})
                self.assertEqual(entry["kpis"][expected], 1)
                self.assertEqual(entry["kpis"]["tasksTotal"], 2)
        archive = self.package.parent / "archive/2026-07-01-cart"
        archive.parent.mkdir()
        self.package.rename(archive)
        obj = json.loads(self.board.snapshot()[1])
        for entry in (obj["project"], obj["initiatives"][0]):
            self.assertEqual(entry["kpis"]["archived"], 1)
            self.assertEqual(entry["kpis"]["accepted"], 0)
            self.assertEqual(entry["kpis"]["tasksTotal"], 0)
            self.assertEqual(entry["packages"], [])
        self.package.mkdir()
        self.tasks.write_text(PLAN.replace("[ ]", "[x]", 1))
        obj = json.loads(self.board.snapshot()[1])
        self.assertEqual(obj["project"]["statusCounts"], {"archived": 1, "in-progress": 1})
        self.assertEqual(obj["project"]["kpis"]["tasksTotal"], 2)
        self.assertEqual(obj["project"]["kpis"]["tasksComplete"], 1)

    def test_structured_results_block_acceptance_and_refresh(self):
        from spydell.readiness import revision

        self.tasks.write_text(PLAN.replace("[ ]", "[x]"))
        (self.folder / "roadmap.md").write_text("### S1 — Cart\nChange: cart\nСостояние: accepted\n")
        report = self.package / "acceptance/results.json"
        report.parent.mkdir()
        result = dict(revision=revision(self.package), build="test",
                      checks=[dict(id="C1", status="blocked", proof="tests/test_checkout.py")])
        report.write_text(json.dumps(result))
        tag, body = self.board.snapshot()
        package = json.loads(body)["project"]["slices"][0]
        self.assertEqual(package["qa"]["blocked"], 1)
        self.assertEqual(package["status"], "implemented")
        result["checks"][0]["status"] = "passed"
        report.write_text(json.dumps(result))
        new, body = self.board.snapshot()
        self.assertNotEqual(new, tag)
        self.assertEqual(json.loads(body)["project"]["kpis"]["accepted"], 1)
        (self.package / "proposal.md").write_text("# Changed")
        self.assertEqual(json.loads(self.board.snapshot()[1])["project"]["kpis"]["accepted"], 0)

    def test_project_aggregates_questions_and_actions_without_counting_examples(self):
        (self.folder / "map.md").write_text(
            "# Shop\n## Открытый фронтир\n| Код | Тип | Вопрос |\n|---|---|---|\n"
            "| R2_Q1 | действие | Отложить |\n| R2_Q2 | вопрос | Срок? |\n"
            "\n- [x] Закрыто\n- Нет.\n```md\n- Пример\n```\n")
        obj = json.loads(self.board.snapshot()[1])
        for entry in (obj["project"], obj["initiatives"][0]):
            self.assertEqual(entry["kpis"]["frontier"], 1)
            self.assertEqual(entry["kpis"]["actions"], 1)
            self.assertEqual(entry["frontier"][0]["code"], "R2_Q2")
            self.assertEqual(entry["actions"][0]["code"], "R2_Q1")

    def test_frontier_columns_in_the_english_template(self):
        (self.folder / "map.md").write_text(
            "# Shop\n## Open frontier\n| Code | Type | Status | Question |\n|---|---|---|---|\n"
            "| R2_Q1 | action | open | Отложить |\n| R2_Q2 | decision | answered | Срок? |\n"
            "\n- None.\n")
        entry = json.loads(self.board.snapshot()[1])["initiatives"][0]
        self.assertEqual(entry["frontier"], [])
        self.assertEqual([a["code"] for a in entry["actions"]], ["R2_Q1"])

    def test_project_to_task_refresh_and_no_files_written(self):
        before = set(self.root.rglob("*"))
        tag, body = self.board.snapshot()
        obj = json.loads(body)
        self.assertEqual(obj["project"]["goal"], "Покупки")
        self.assertEqual(obj["initiatives"][0]["packages"], ["cart"])
        rows = obj["trees"]["cart"]["items"]
        self.assertEqual(len(rows), 2)
        self.assertEqual([n["id"] for n in rows[0]["path"]], ["I1", "E1", "G1"])
        self.assertEqual(rows[1]["waiting"], ["1.1"])
        self.assertEqual(rows[0]["path"][1]["mvp"], "1.1")
        self.assertEqual(rows[0]["path"][1]["acceptance"], "1.2")
        self.assertEqual(self.board.snapshot()[0], tag)
        self.tasks.write_text(PLAN.replace("[ ] 1.1", "[x] 1.1"))
        new, body = self.board.snapshot()
        self.assertNotEqual(tag, new)
        self.assertEqual(json.loads(body)["project"]["kpis"]["tasksPct"], 50)
        self.assertEqual(set(self.root.rglob("*")), before)

    def test_branch_and_removals(self):
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        git("init", "-b", "first")
        tag, body = self.board.snapshot()
        self.assertEqual(json.loads(body)["branch"], "first")
        git("symbolic-ref", "HEAD", "refs/heads/second")
        self.tasks.unlink()
        (self.folder / "map.md").unlink()
        new, body = self.board.snapshot()
        self.assertNotEqual(new, tag)
        obj = json.loads(body)
        self.assertEqual(obj["branch"], "second")
        self.assertFalse(obj["initiatives"])
        self.assertFalse(obj["trees"]["cart"]["items"])

    def test_legacy_and_conflicting_links(self):
        self.tasks.write_text("## Первая группа\n- [x] 1.1 Готово")
        other = self.folder.with_name("second")
        other.mkdir()
        (other / "map.md").write_text((self.folder / "map.md").read_text())
        obj = json.loads(self.board.snapshot()[1])
        tree = obj["trees"]["cart"]
        self.assertEqual(tree["owners"], [])
        self.assertEqual(tree["items"][0]["section"], "Первая группа")
        self.assertFalse(tree["items"][0]["path"])
        self.assertEqual(obj["project"]["kpis"]["tasksComplete"], 1)

    def test_local_usage_and_omissions(self):
        path = self.folder / "usage.jsonl"
        path.write_text('{"id":"a","input":13,"output":5,"cached":3,"model":"m","agent":"lead",'
                        '"duration_ms":122,"prompt":"PRIVATE"}\n')
        tag, raw = self.board.snapshot()
        self.assertNotIn(b"PRIVATE", raw)
        row = json.loads(raw)["initiatives"][0]["usage"]["groups"][0]
        self.assertEqual((row["input"], row["output"], row["duration_ms"]), (13, 5, 122))
        with path.open("a") as out:
            out.write(path.read_text()+'{"id":"b","agent":"qa","input":10,"output":9}\n{"id":')
        new, raw = self.board.snapshot()
        self.assertNotEqual(new, tag)
        report = json.loads(raw)["initiatives"][0]["usage"]
        self.assertTrue(report["partial"])
        self.assertEqual(report["skipped"], 1)
        self.assertEqual(report["groups"][1]["timed"], 0)
        self.assertEqual(report["groups"][1]["model"], "")
        path.write_text('{"id":"a","input":3,"output":5}\n{"id":"a","input":1,"output":2}\n')
        self.assertFalse(summarize(path)["groups"])

    def test_exports(self):
        path = self.root / "data.jsonl"
        path.write_text('{"type":"turn.completed","turn_id":"t","usage":{"input_tokens":42,"output_tokens":5}}')
        self.assertEqual(summarize(path)["groups"][0]["input"], 42)
        path.write_text('{"type":"result","session_id":"c","usage":'
                        '{"input_tokens":42,"cache_read_input_tokens":9,"output_tokens":5}}')
        self.assertEqual(summarize(path)["groups"][0]["input"], 51)
        path.write_text('{"request":"k","model":"m","input":5,"output":3,"seconds":0.55}')
        self.assertEqual(summarize(path)["groups"][0]["duration_ms"], 550)

    def test_question_cards_exclude_resolved_answers_and_references(self):
        (self.folder / "map.md").write_text(
            "# Shop\n## Открытые вопросы\n### R1_Q1\n**Статус:** отвечен. Да.\n"
            "### R1_Q2\n**Статус:** подготовлен к показу\n**№2.** Когда?\n- [Ссылка](map.md)\n")
        project = json.loads(self.board.snapshot()[1])["project"]
        self.assertEqual([q["code"] for q in project["frontier"]], ["R1_Q2"])

    def test_usage_rounds_after_aggregation(self):
        path = self.root / "data.jsonl"
        path.write_text("".join(json.dumps(dict(id=str(i), input=1, output=1, seconds=0.0004)) + "\n"
                                for i in range(3)))
        self.assertEqual(summarize(path)["duration_ms"], 1)

    def test_document_types(self):
        example = """# Артефакты

[Ограничение](a.md "spydell:rule") [Путь](b.md 'spydell:nav')
[Условие](c.md (spydell:req)) [Отчёт](d.md "spydell:evid")

| ID | Q |
|---|---|
| A | B |

<!-- spydell:resource:foo -->
- [x] 1.1 <a id="task-1-1"></a>**Оплата**

```mermaid
graph LR
A --> B
```
<script>alert(1)</script>
![hidden](https://example.org/a.png)
"""
        doc = render(example)
        html = doc["html"]
        for text in ("spydell:rule", "spydell:nav", "spydell:req", "spydell:evid", "<table",
                     "language-mermaid", 'class="check done"', "<strong>Оплата</strong>"):
            self.assertIn(text, html)
        self.assertIn("task-1-1", doc["anchors"])
        for text in ("<script>", "<img ", "spydell:resource"):
            self.assertNotIn(text, html)

    def test_http_routes(self):
        (self.folder / "figure.mmd").write_text("graph LR\nA-->B")
        (self.folder / "view.svg").write_text("<svg/>")
        (self.folder / "private.md").write_text("PRIVATE")
        http = dashboard.server(self.board)
        self.addCleanup(http.server_close)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(http.shutdown)

        def get(target, headers=None):
            client = HTTPConnection(*http.server_address, timeout=5)
            try:
                client.request("GET", target, headers=headers or {})
                response = client.getresponse()
                return response.status, response.read(), response.headers
            finally:
                client.close()

        self.assertEqual(get("/")[0], 200)
        status, body, headers = get("/dashboard.json")
        self.assertEqual(status, 200)
        self.assertNotIn(b"PRIVATE", body)
        self.assertEqual(get("/dashboard.json", {"If-None-Match": headers["ETag"]})[0], 304)
        self.assertEqual(get("/", {"Host": "example.org"})[0], 403)
        self.assertEqual(get("/dashboard.json", {"Origin": "https://example.org"})[0], 403)
        self.assertEqual(get("/document?path=../../README.md")[0], 404)
        self.assertEqual(get("/document?path=docs/.spydell/shop/private.md")[0], 404)
        self.assertIn("html", json.loads(get("/document?path=docs/product-map.md")[1]))
        self.assertIn("mermaid", json.loads(get("/document?path=docs/.spydell/shop/figure.mmd")[1]))
        self.assertIn("sandbox", get("/image?path=docs/.spydell/shop/view.svg")[2]["Content-Security-Policy"])
        self.assertEqual(get("/mermaid.js")[0], 200)
        self.tasks.unlink()
        self.tasks.symlink_to(self.folder / "private.md")
        self.assertEqual(get("/document?path=openspec/changes/cart/tasks.md")[0], 404)
        self.assertEqual(get("/dashboard.json")[0], 503)

    def test_launcher(self):
        with patch.dict(os.environ, {"CODEX_THREAD_ID": "a" * 36}):
            self.assertEqual(dashboard._client("cursor")["thread"], "a" * 36)
        with self.assertRaises(ValueError):
            dashboard.Dashboard(Project(self.root), "../outside.jsonl")
        with patch.object(dashboard.webbrowser, "open") as start, patch.object(
            dashboard.ThreadingHTTPServer, "serve_forever", side_effect=KeyboardInterrupt
        ):
            self.assertEqual(dashboard.run(Project(self.root), 0, False, None, "auto"), 0)
            self.assertTrue(start.call_args.args[0].startswith("http://127.0.0.1:"))
