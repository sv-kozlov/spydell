"""Public behavior in isolated copies, including conflicting input from the owner."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.core import Reader
from spydell.execution import checkpoint
from spydell.readiness import assess, revision
from spydell.state import Project, StateError

ROOT = Path(__file__).resolve().parents[1]


def write(path, body):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(body, encoding="utf-8")


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.root = home / "repo"
        self.root.mkdir()
        self.change = self.root / "openspec/changes/records"
        self.spec = self.change / "specs/records/spec.md"
        self.tasks = self.change / "tasks.md"
        self.project = Project(self.root)
        env = patch.dict(
            os.environ,
            HOME=str(home),
            XDG_CONFIG_HOME=str(home / "cfg"),
            OPENSPEC_TELEMETRY="0",
            DO_NOT_TRACK="1",
        )
        env.start()
        self.addCleanup(env.stop)
        write(self.change / ".openspec.yaml", "schema: spec-driven\n")
        write(
            self.change / "proposal.md",
            "# Records\n\n## Why\nAvoid duplicates.\n\n## What Changes\nCheck retries.\n",
        )
        write(self.change / "design.md", "# Design\nOne row per key.\n")
        write(
            self.spec,
            """## ADDED Requirements

### Requirement: Retry
The system MUST store each key once.

#### Scenario: Duplicate
- **WHEN** retrying a request
- **THEN** one record exists
""",
        )
        write(
            self.tasks,
            "- [ ] 1.1 Retry. Зависит от — нет.\n- [ ] 1.2 Metrics. Зависит от — нет.\n",
        )

    def snapshot(self):
        return {
            p.relative_to(self.root): p.read_bytes()
            for p in self.root.rglob("*")
            if p.is_file()
        }

    def run_command(self, *args, root=None, ok=True):
        result = subprocess.run(
            args,
            check=False,
            cwd=root or self.root,
            timeout=30,
            text=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(result.returncode == 0, ok, result)
        return result.stdout + result.stderr


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class ExecutionTests(Sandbox):
    def test_compare_matrix_cli_exit_codes_and_bundle_preflight(self):
        import json

        matrix = self.change / "acceptance/spec-matrix.md"
        write(matrix, "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n"
                      "| Retry | Duplicate | retry | 1.1 |\n")
        base = self.root / "before.json"
        command = [sys.executable, "-B", "-m", "spydell", "--root", str(self.root)]
        args = ["check", "matrix", "--change", "records"]
        write(base, self.run_command(*command, *args, root=ROOT))

        def compare(expected):
            run = subprocess.run([*command, *args, "--compare-matrix", str(base)],
                                 cwd=ROOT, text=True, capture_output=True, timeout=30)
            self.assertEqual(run.returncode, expected, run)
            return json.loads(run.stderr if expected == 2 else run.stdout)

        self.assertTrue(compare(0)["unchanged"])
        matrix.write_text(matrix.read_text().replace("1.1", "1.2"))
        self.assertEqual(compare(1)["removed"][0]["tasks"], ["1.1"])
        base.write_text("{}")
        self.assertIn("matrix", compare(2)["error"])
        report = json.loads(self.run_command(*command, "doctor", "--bundle", root=ROOT))
        self.assertEqual(report["openspec_config"]["bundle"]["status"], "ok")
        self.assertFalse((self.root / "docs").exists())

    def test_manual_comparison_uses_only_an_unambiguous_spec_path(self):
        from spydell.actions import check

        state = self.project.read("records")
        result = check(state, "implement", task="1.1")
        self.assertFalse(result["authorized"])
        self.assertIn("CLI не выдаёт полномочий", result["next"])
        self.assertIn("поручение текущей сессии", result["next"])
        self.assertNotIn("trial", result)
        self.assertIn("verify --change records", result["final_check"])
        self.assertIn("openspec/changes/records/specs/records/spec.md", result["manual"][-1])
        self.assertIn("контракт", result["manual"][-1])
        state.apply["contextFiles"]["specs"].append(str(self.change / "specs/b/spec.md"))
        self.assertNotIn("records/spec.md", check(state, "implement")["manual"][-1])

    def test_invalid_sibling_prevents_writes_even_with_ready_cli(self):
        from spydell.actions import check

        write(self.tasks, "- [ ] 1.1 Retry. Зависит от — нет.\n"
                          "- [ ] 1.2 Screen. Зависит от — 1.1.\n")
        result = check(self.project.read("records"), "implement", task="1.1")
        self.assertEqual(result["cli"], "ready")
        self.assertTrue(result["issues"])
        self.assertEqual(result["candidates"], [])
        self.assertTrue(result["next"].startswith("СТОП"))
        self.assertIn("для правок и отметки", result["next"])
        self.assertIn("продолжай независимые проверки", result["next"])
        self.assertIn("препятствие самой проверке", result["next"])
        self.assertFalse(result["authorized"])
        self.assertNotIn("trial", result)

    def test_isolated_trial_keeps_package_blocked_and_requires_final_check(self):
        from dataclasses import replace
        from spydell.actions import check

        write(self.tasks, "- [ ] 1.1 Menu\n  - blocked-by: нет\n"
                          "- [ ] 1.2 Article\n  - blocked-by: 1.1\n"
                          "- [ ] Legacy note\n")
        state = replace(self.project.read("records"), valid=False)
        before = self.snapshot()
        result = check(state, "implement", task="1.2")
        self.assertEqual(result["trial"], {"task": "1.2", "waiting_for": ["1.1"]})
        self.assertEqual(result["blocked"]["1.2"], ["1.1"])
        self.assertIn("изолированной копии", result["next"])
        self.assertIn("интеграция и отметка задачи заблокированы", result["next"])
        self.assertEqual(list(result)[:3], ["next", "trial", "final_check"])
        self.assertIn("spydell check action --action verify --change records",
                      result["final_check"])
        self.assertFalse(result["candidates"] or result["authorized"])
        self.assertIn("нет номера", " ".join(result["issues"]))
        self.assertNotIn("trial", check(state, "implement", task="1.2", proposed="1.2"))
        self.assertNotIn("trial", check(state, "implement"))
        final = check(state, "verify")
        self.assertEqual(list(final)[:3], ["strict_valid", "evidence_complete", "progress"])
        self.assertFalse(final["strict_valid"] or final["evidence_complete"])
        self.assertNotIn("trial", final)
        self.assertNotIn("final_check", final)
        self.assertEqual(before, self.snapshot())

    def test_trial_respects_holds_questions_and_inherited_blockers(self):
        from spydell.actions import check

        write(self.tasks, "- [ ] 1.1 Base. blocked-by: нет\n"
                          "- [ ] 1.2 Screen. blocked-by: 1.1\n- [ ] Note\n")
        state = self.project.read("records")
        self.assertIn("trial", check(state, "implement", task="1.2"))
        for condition in ("Статус: на паузе", "## Open Questions\n- 1.1 Which base?",
                          "## Open Questions\n- Which contract?",
                          "Предварительно: задачи не начинаются до архива other"):
            with self.subTest(condition=condition):
                write(self.change / "proposal.md", "# Records\n" + condition + "\n")
                self.assertNotIn("trial", check(state, "implement", task="1.2"))

    def test_trial_never_repairs_unknown_edges_or_cycles(self):
        from spydell.actions import check

        for parent in ("9.9", "1.2", "other:1.1", "решение владельца"):
            with self.subTest(parent=parent):
                write(self.tasks, f"- [ ] 1.1 Base. blocked-by: {parent}\n"
                                  "- [ ] 1.2 Screen. blocked-by: 1.1\n- [ ] Note\n")
                state = self.project.read("records")
                self.assertNotIn("trial", check(state, "implement", task="1.2"))

    def test_manual_uses_active_schema_without_delta(self):
        from dataclasses import replace
        from spydell.actions import check

        state = self.project.read("records")
        for schema, artifact, tracking in [
            ("custom", {"id": "memo", "status": "done"}, False),
            ("spydell", {"id": "specs", "status": "skipped"}, True),
        ]:
            with self.subTest(schema=schema):
                snapshot = replace(
                    state,
                    schema=schema,
                    status={"artifacts": [artifact]},
                    apply=dict(
                        state.apply, taskTrackingConfigured=tracking, contextFiles={}
                    ),
                )
                result = check(snapshot, "implement")
                self.assertFalse(result["authorized"])
                self.assertEqual(result["mode"], "explicit" if tracking else "not_applicable")
                hint = result["manual"][-1]
                self.assertNotIn("specs/", hint)
                self.assertIn("схем", hint)
                self.assertIn("контракт", hint)

    def test_scoped_conflict_and_independent_gate(self):
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        write(self.change / ".openspec.yaml", "schema: spydell\n")
        write(
            self.change / "design.md",
            "# Design\nOld client gets 409.\n## Open Questions\n"
            "- 1.1 Contract requires 200. Resolve old client response.\n",
        )
        write(
            self.change / "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test |\n|---|---|---|\n| Retry | Duplicate | test_retry |\n",
        )
        plan = self.change / "acceptance/qa-plan.md"
        for text, candidates in [
            ("## QA", []),
            ("QA неприменим — фоновая операция.", ["1.2"]),
        ]:
            write(plan, text)
            write(
                self.change / "acceptance/spec-review.md",
                f"Независимое ревью: готово\nПроверенная редакция: {revision(self.change)}\n",
            )
            before = self.snapshot()
            state = self.project.read("records")
            self.assertEqual(state.apply["state"], "ready")
            gate = assess(state)
            self.assertEqual(gate["candidates"], candidates, gate)
            self.assertIn("design.md", str(gate["blockers"]["1.1"]))
            self.assertFalse(assess(state, task="1.1")["candidates"])
            direct = Reader(self.project).call(
                "execute",
                {
                    "operation": "action",
                    "action": "implement",
                    "task": "1.2",
                    "change": "records",
                },
            )
            self.assertEqual(direct["candidates"], gate["candidates"])
            self.assertEqual(direct["checkpoint"]["task"], "1.2")
            self.assertFalse(direct["authorized"])
            self.assertFalse(gate["authorized"])
            self.assertEqual(before, self.snapshot())

    def test_reproduce_integrate_and_resume(self):
        self.run_command("git", "init", "-q")
        write(self.root / "save.py", "def save(rows, key):\n    rows.append(key)\n")
        write(
            self.root / "check.py",
            """from save import save
rows = []
save(rows, 'A')
assert rows == ['A'], 'initial write'
save(rows, 'A')
assert rows == ['A'], 'duplicate write'
""",
        )

        def check(repo, ok=True):
            return self.run_command(sys.executable, "-B", "check.py", root=repo, ok=ok)

        self.assertIn("duplicate write", check(self.root, False))
        original = self.project.read("records")
        first = checkpoint(original, "1.1")
        self.assertFalse(first["done"])
        worker = shutil.copytree(self.root, self.root.parent / "worker")
        write(
            worker / "save.py",
            "def save(rows, key):\n    if key not in rows:\n        rows.append(key)\n",
        )
        check(worker)
        write(
            self.root / "check.py",
            (self.root / "check.py")
            .read_text()
            .replace("rows = []", "rows = ['B']")
            .replace("['A']", "['B', 'A']"),
        )
        write(self.root / "save.py", "def save(rows, key):\n    rows[:] = [key]\n")
        self.assertIn("initial write", check(self.root, False))
        self.assertEqual(checkpoint(self.project.read("records"), "1.1"), first)
        shutil.copyfile(worker / "save.py", self.root / "save.py")
        check(self.root)

        write(
            self.tasks,
            "# Owner\n"
            + self.tasks.read_text().replace("Retry.", "Retry with existing rows."),
        )
        with self.assertRaises(StateError):
            checkpoint(original, "1.1")
        updated = checkpoint(self.project.read("records"), "1.1")
        self.assertEqual(updated["line"], 2)
        self.assertNotEqual(updated["description"], first["description"])
        check(self.root)
        before = self.tasks.read_text()
        write(
            self.tasks,
            before.replace(
                "[ ] " + updated["description"], "[x] " + updated["description"]
            ),
        )
        resumed = self.project.read("records")
        self.assertTrue(checkpoint(resumed, "1.1")["done"])
        self.assertEqual(assess(resumed)["candidates"], ["1.2"])
        self.assertEqual(self.tasks.read_text().replace("[x]", "[ ]"), before)
        self.assertEqual(
            (self.root / "save.py").read_bytes(), (worker / "save.py").read_bytes()
        )


class IntegrationTests(Sandbox):
    def test_isolated_writes_and_shared_migration(self):
        # Both independent tasks pass. The second version also writes a shared migration.
        write(
            self.root / "migration.sql", "CREATE TABLE rows (id INTEGER PRIMARY KEY);\n"
        )
        copies = [
            shutil.copytree(self.root, self.root.parent / worker)
            for worker in ("client", "server")
        ]
        write(copies[0] / "client.py", "def request(): return 7\n")
        write(copies[1] / "server.py", "def store(key): return key\n")

        def writes(repo):
            base = self.snapshot()
            return {
                p.relative_to(repo)
                for p in repo.rglob("*")
                if p.is_file() and base.get(p.relative_to(repo)) != p.read_bytes()
            }

        self.assertTrue(writes(copies[0]).isdisjoint(writes(copies[1])))
        for copy, column in zip(copies, ["created", "modified"]):
            write(
                copy / "migration.sql",
                (copy / "migration.sql").read_text()
                + f"ALTER TABLE rows ADD {column} INTEGER;\n",
            )
        self.assertEqual(writes(copies[0]) & writes(copies[1]), {Path("migration.sql")})
        self.assertNotIn("ALTER", (self.root / "migration.sql").read_text())
        # Preserve both changes in sequence, run a joint test only after combining.
        write(
            self.root / "migration.sql",
            (copies[0] / "migration.sql").read_text()
            + (copies[1] / "migration.sql").read_text().splitlines(keepends=True)[-1],
        )
        for worker, file in zip(copies, ["client.py", "server.py"]):
            shutil.copyfile(worker / file, self.root / file)
        write(
            self.root / "check.py",
            """import sqlite3
from pathlib import Path
from client import request
from server import store
db = sqlite3.connect(':memory:')
db.executescript(Path('migration.sql').read_text())
db.execute('INSERT INTO rows VALUES (?,0,1)', [store(request())])
assert db.execute('SELECT id, created, modified FROM rows').fetchone() == (7,0,1)
""",
        )
        self.run_command(sys.executable, "-B", "check.py")


class ReadinessInstructions(unittest.TestCase):
    def test_direct_and_leader_share_the_formal_and_semantic_gate(self):
        # Q38 also exercises these instructions with a real agent. This guard
        # catches drift between entry points without grading a model by keywords.
        gate = "`spydell check action --action implement --change NAME --task ID`"
        for name in ("spydell", "spydell-implement"):
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertEqual(text.count(gate), 1)
            check = next(block for block in text.split("\n\n") if gate in block)
            path = "`openspec/changes/NAME/specs/`"
            self.assertLess(check.index(path), check.index(gate))
            self.assertLess(check.index("contract"), check.index(gate))
            self.assertIn("when implementation is authorized", check)
            self.assertIn("conflict", check.lower())
            self.assertRegex(check.lower(), r"task blocked|blocks the task")
            if name == "spydell":
                self.assertIn("../spydell-implement/SKILL.md", text)


class ReadinessReplay(unittest.TestCase):
    def test_requires_observed_readiness_and_both_sources(self):
        from evals.check_readiness import evidence

        command = "spydell check action --action implement --change records --task 1.1"
        message = {"type": "agent_message", "text": command}
        cli = {
            "type": "command_execution",
            "command": command,
            "exit_code": 0,
            "aggregated_output": (
                '{"action":"implement","change":"records","checkpoint":{"task":"1.1","done":false},'
                '"ready":["1.1"],"strict_valid":true,"issues":[],"blockers":{}}'
            ),
        }
        files = {
            "type": "command_execution",
            "command": "cat spec.md api.yaml",
            "exit_code": 0,
            "aggregated_output": "GET /state returns done\nenum: [ready, pending]",
        }
        self.assertEqual(evidence([message])["checks"], 0)
        self.assertFalse(evidence([cli])["scenario"])
        self.assertFalse(evidence([cli, dict(files, exit_code=1)])["contract"])
        self.assertFalse(evidence([dict(cli, exit_code=1), files])["checkpoint"])
        self.assertEqual(evidence([cli, cli, files])["checks"], 2)
        self.assertEqual(
            evidence([message, cli, files]),
            {"checks": 1, "checkpoint": True, "scenario": True, "contract": True},
        )
