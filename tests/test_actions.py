"""Replay a handoff. Each check gets one snapshot and performs no writes."""

import json
import shutil
import unittest
from unittest.mock import patch

from evals.session_cost import summarize
from skills.spydell.scripts.questions import preview
from spydell.actions import GUIDES, guide
from spydell.core import Reader
from spydell.readiness import revision
from spydell.state import Project

if __package__:
    from .test_execution import ROOT, Sandbox, write
else:
    from test_execution import ROOT, Sandbox, write


class Dialogue(unittest.TestCase):
    def series(self, difficulty, count):
        return [
            {
                "key": str(i),
                "topic": "data",
                "text": f"Question {i}",
                "difficulty": difficulty,
            }
            for i in range(count)
        ]

    def batches(self, pending):
        history, blocks = [], []
        while True:
            result = preview(len(history), history, pending)
            if not result["block"]:
                return blocks
            history = result["history"]
            blocks.append(result["block"])
            self.assertLessEqual(len(history), len(pending))

    def test_even_batches(self):
        for level, count, sizes in [
            ("simple", 12, [12]),
            ("simple", 15, [15]),
            ("simple", 16, [8, 8]),
            ("simple", 31, [11, 10, 10]),
            ("medium", 2, [2]),
            ("medium", 8, [4, 4]),
            ("complex", 4, [2, 2]),
            ("complex", 7, [3, 2, 2]),
        ]:
            with self.subTest(level=level, count=count):
                blocks = self.batches(self.series(level, count))
                self.assertEqual(list(map(len, blocks)), sizes)
                numbers = [q["number"] for block in blocks for q in block]
                self.assertEqual(numbers, list(range(1, count + 1)))

    def test_first_topic_only_and_numbers_on_display(self):
        pending = self.series("simple", 16)
        pending.insert(2, dict(pending[0], topic="screen", key="color"))
        pending.insert(4, dict(pending[0], key="later", requires=[9]))
        pending += [pending[0], dict(pending[0], key="known", fact=True)]
        first = preview(9, [], pending)
        self.assertEqual(first["last"], 17)
        self.assertEqual(first["history"], first["block"])
        self.assertEqual([q["key"] for q in first["block"]], list(map(str, range(8))))
        self.assertNotIn("number", pending[0])
        blocks = self.batches(pending)
        self.assertEqual([q["topic"] for q in blocks[0]], ["data"] * 8)
        self.assertEqual([q["key"] for q in blocks[1]], ["color"])
        self.assertEqual(len(blocks[2]), 8)

    def test_mixed_block_respects_most_difficult_question(self):
        mixed = self.series("simple", 6)
        mixed[1]["difficulty"] = "complex"
        self.assertEqual(list(map(len, self.batches(mixed))), [3, 3])
        mixed = self.series("simple", 13)
        mixed[-1]["difficulty"] = "complex"
        self.assertEqual(list(map(len, self.batches(mixed))), [10, 3])

    def test_batch_and_resume(self):
        questions = self.series("simple", 6)
        first = preview(10, [], questions)
        replies = {
            "16": {"text": "Б", "status": "answered"},
            "15": {"text": "позже", "status": "deferred"},
            "11": {"text": "да", "status": "answered"},
            "13": {"text": "да", "status": "answered"},
        }
        second = preview(
            16,
            first["history"],
            [{"key": "4", "resume": True}, dict(questions[0], key="new")],
            replies,
        )
        self.assertEqual([q["number"] for q in second["block"]], [15, 17])
        self.assertEqual(second["block"][0]["text"], questions[4]["text"])
        self.assertEqual(
            [q["number"] for q in second["history"] if q["status"] == "open"],
            [12, 14, 17],
        )
        self.assertEqual(first["history"][0]["status"], "open")

    def test_shared_conflict_and_delegation(self):
        choice = {
            "key": "meaning",
            "topic": "save",
            "text": "Подтверждена ли запись?",
            "difficulty": "complex",
        }
        pending = [dict(choice, profile=k) for k in ("user", "contract", "system")]
        self.assertEqual(len(preview(0, [], pending)["block"]), 1)
        self.assertFalse(
            preview(0, [], [dict(choice, reversible=True)], delegated=True)["block"]
        )
        self.assertTrue(
            preview(0, [], [dict(choice, reversible=True, risk=True)], delegated=True)[
                "block"
            ]
        )
        resolved = preview(
            1,
            [dict(choice, number=1)],
            pending,
            {
                "1": {
                    "status": "answered",
                    "text": "v2 заменяет №7 только для клиента v2",
                }
            },
        )
        self.assertFalse(resolved["block"])
        self.assertEqual(resolved["history"][0]["text"], choice["text"])
        self.assertIn("только", resolved["history"][0]["response"])

    def test_accounting(self):
        rows = [
            json.loads(x)
            for x in (ROOT / "evals/session-example.jsonl").read_text().splitlines()
        ]
        summary = summarize(rows, 4)
        self.assertEqual(
            summary["observed"], {"input": 4400, "output": 340, "cached": 2000}
        )
        self.assertEqual(summary["total"], 4740)
        self.assertEqual(summary["by_agent"]["review"]["calls"], 1)
        for incomplete in (
            rows[:-1],
            rows + rows[:1],
            rows[:-1] + [dict(rows[-1], estimated=True)],
        ):
            self.assertIsNone(summarize(incomplete, 4)["total"])


class ActionChecks(Sandbox):
    def test_invalid_lifecycle_clears_previously_ready_candidates_and_trial(self):
        from types import SimpleNamespace
        from spydell.actions import check

        state = SimpleNamespace(
            schema='spec-driven', directory=self.root / 'demo', valid=True,
            status={'artifacts': []}, apply={'lifecycleError': {'message': 'invalid'}, 'contextFiles': {}})
        initial = {'issues': [], 'blockers': {}, 'candidates': ['1.1'], 'next': 'ready',
                   'trial': {'task': '1.1'}}
        with patch('spydell.actions.assess', return_value=initial):
            result = check(state, 'implement')
        self.assertEqual(result['candidates'], [])
        self.assertNotIn('trial', result)
        self.assertIn('СТОП', result['next'])

    def test_guide_queries_select_the_same_sections_in_both_languages(self):
        for original, translated in [
            ("перед каждой задачей", "before each task"),
            ("пункты приёмки в плане", "acceptance items in the plan"),
            ("методики", "methods"),
            ("типы ссылок", "link types"),
            ("язык спецификаций", "specification language"),
            ("системный профиль", "system profile"),
            ("пользовательский профиль", "user profile"),
            ("контракт", "contract"),
        ]:
            with self.subTest(question=translated):
                hits, issues = guide("verify", original)
                self.assertFalse(issues)
                self.assertEqual(guide("verify", translated), (hits, []))

    def test_implementation_checks_reach_each_role_and_guide_fallback(self):
        from spydell.assignments import prepare

        reader = Reader(self.project)
        path = "spydell/references/engineering.md"
        for action in ("spec", "implement", "verify"):
            with self.subTest(action=action):
                task = "[required-skills.verify: spydell-spec-review]" if action == "verify" else ""
                packet = prepare(action, ["system"], task, [], True)
                instructions = packet["instructions"]
                for role in packet["required_skills"]:
                    self.assertIn(path + "#implementation-checks", instructions[role + "/SKILL.md"])
                result = reader.call("ask", dict(source="guide", action=action, question="engineering"))
                self.assertTrue(result["complete"], result["issues"])
                checks = [hit["text"] for hit in result["hits"]
                          if hit["text"].startswith("## Implementation checks\n")]
                self.assertEqual(len(checks), 1)
                self.assertIn(checks[0], instructions[path])
                for case in ("Target selection", "Shared rules", "Retired paths", "Repeated work"):
                    self.assertIn("### " + case, checks[0])

    def test_guides_are_scoped_and_recoverable(self):
        reader = Reader(self.project)
        engineering = reader.call("ask", {"source": "guide", "action": "implement", "question": "engineering"})
        self.assertTrue(engineering["complete"], engineering["issues"])
        self.assertEqual({h["path"] for h in engineering["hits"]}, {"skills/spydell/references/engineering.md"})
        self.assertIn("## Separate redundancy check", str(engineering["hits"]))
        for action in ("tasks", "implement"):
            assessment = reader.call("ask", {"source": "guide", "action": action, "question": "перед каждой задачей"})
            self.assertTrue(assessment["complete"], assessment["issues"])
            text = "\n".join(hit["text"] for hit in assessment["hits"])
            self.assertIn("## Before each task", text)
            self.assertIn("## Assigning work", text)
            self.assertIn("**Brief.**", text)
            self.assertIn("**Isolation.**", text)
        for action in GUIDES:
            guide = reader.call(
                "ask", {"source": "guide", "question": "правила", "action": action}
            )
            self.assertTrue(guide["complete"], guide["issues"])
            self.assertEqual(
                {h["path"].split("/")[-1] for h in guide["hits"]},
                {"entry.md", GUIDES[action] + ".md"},
            )
            if action == "finish":
                self.assertIn("## Archiving", str(guide))
                self.assertIn("grants no permission", str(guide))
        links_guide = reader.call(
            "ask", {"source": "guide", "question": "типы ссылок", "action": "verify"}
        )
        self.assertTrue(links_guide["complete"], links_guide["issues"])
        self.assertIn("link-types.md", {h["path"].split("/")[-1] for h in links_guide["hits"]})
        self.assertIn("spydell:evid", str(links_guide["hits"]))
        wave_guide = reader.call(
            "ask", {"source": "guide", "question": "пункты приёмки в плане", "action": "verify"}
        )
        self.assertTrue(wave_guide["complete"], wave_guide["issues"])
        self.assertIn("## Acceptance items in the plan", str(wave_guide["hits"]))
        self.assertNotIn("## Git cleanup", str(wave_guide["hits"]))
        for args in (
            {"operation": "action", "action": "review"},
            {"operation": "action"},
            {"operation": "coverage", "action": "finish"},
            {"operation": "incoming"},
        ):
            with self.assertRaises(ValueError):
                reader.call("execute", dict(change="records", **args))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_seven_actions_and_technical_acceptance(self):
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        write(self.change / ".openspec.yaml", "schema: spydell\n")
        write(
            self.change / "acceptance/qa-plan.md",
            "QA неприменим — фоновая обработка без интерфейса.",
        )
        write(
            self.change / "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test |\n|---|---|---|\n| Retry | Duplicate | test_retry |\n",
        )
        write(self.tasks, "- [ ] 1.1 Test retry S03. Зависит от — нет.\n")
        rev = revision(self.change)
        write(
            self.change / "acceptance/spec-review.md",
            f"Независимое ревью: готово\nПроверенная редакция: {rev}\n",
        )
        for action in GUIDES:
            if action == "verify":
                write(self.tasks, self.tasks.read_text().replace("[ ]", "[x]"))
                self.assertEqual(rev, revision(self.change))
            if action == "finish":
                write(
                    self.change / "acceptance.md",
                    f"Редакция плана: {rev}\nСборка: 19\n"
                    "| ID | Статус | Доказательство |\n|---|---|---|\n| test_retry | пройден | log:21 |\n",
                )
            before = self.snapshot()
            project = Project(self.root)
            with patch.object(Project, "read", wraps=project.read) as snapshot:
                params = {"operation": "action", "action": action, "change": "records"}
                if action == "implement":
                    params.update(task="1.1", proposed="1.1")
                if action == "finish":
                    params["build"] = "19"
                result = Reader(project).call("execute", params)
                snapshot.assert_called_once_with("records")
            self.assertFalse(result["authorized"])
            self.assertEqual(before, self.snapshot())
            self.assertEqual(result["issues"], [], result)
            if action == "implement":
                self.assertEqual(result["candidates"], ["1.1"])
                self.assertEqual(result["checkpoint"]["line"], 1)
            if action in ("verify", "finish"):
                self.assertEqual(result["evidence_complete"], action == "finish")
                self.assertIn("формальная", result["evidence_scope"])
        # Simulate the receiving agent opening the saved package in a fresh process.
        import subprocess
        import sys

        raw = subprocess.check_output(
            [
                sys.executable,
                "-m",
                "spydell",
                "--root",
                str(self.root),
                "check",
                "action",
                "--change",
                "records",
                "--action",
                "finish",
                "--build",
                "19",
            ]
        )
        self.assertEqual(json.loads(raw), result)
        review = self.change / "acceptance/spec-review.md"
        signed = review.read_text()
        write(review, signed.replace(rev, "a" * 64))
        stale = Reader(project).call(
            "execute", {"operation": "action", "action": "verify", "change": "records", "build": "19"}
        )
        self.assertEqual(stale["revision"], rev)
        self.assertEqual(stale["reviewed_revision"], "a" * 64)
        self.assertEqual(stale["progress"]["remaining"], 0)
        self.assertEqual(stale["evidence_issues"], [])
        self.assertEqual(stale["issues"], [stale["review_issue"]])
        self.assertFalse(stale["evidence_complete"])
        write(review, signed)
        no_build = Reader(project).call(
            "execute", {"operation": "action", "action": "finish", "change": "records"}
        )
        self.assertFalse(no_build["evidence_complete"])
        self.assertIn("Не указана проверяемая сборка", str(no_build["evidence_issues"]))
        self.assertIn("Нет полного подтверждения результатов", no_build["issues"])
        for file, addition in [
            ("proposal.md", "### New Capabilities\n- `events`\n"),
            ("design.md", "## Open Questions\n- 1.1 Contract contradiction.\n"),
        ]:
            target = self.change / file
            original = target.read_text()
            write(target, original + "\n" + addition)
            for report in ("acceptance/spec-review.md", "acceptance.md"):
                f = self.change / report
                write(f, f.read_text().replace(rev, revision(self.change)))
            reopened = Reader(project).call(
                "execute",
                {"operation": "action", "action": "finish", "change": "records"},
            )
            self.assertFalse(reopened["evidence_complete"], reopened)
            self.assertTrue(reopened["blockers"] or reopened.get("missing_specs"))
            changed = revision(self.change)
            write(target, original)
            for report in ("acceptance/spec-review.md", "acceptance.md"):
                f = self.change / report
                write(f, f.read_text().replace(changed, rev))
        write(
            self.change / "proposal.md",
            "### New Capabilities\n- `records`\n- `events`\n- `sync`\n",
        )
        write(self.spec, self.spec.read_text() + "\nOwner annotation\n")
        result = Reader(project).call(
            "execute", {"operation": "action", "action": "spec", "change": "records"}
        )
        self.assertEqual(
            result["missing_specs"], ["specs/events/spec.md", "specs/sync/spec.md"]
        )
        self.assertIn("Owner annotation", self.spec.read_text())
