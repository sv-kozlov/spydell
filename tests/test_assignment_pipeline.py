import json
import shutil
import tempfile
import unittest
from pathlib import Path

from spydell.observations import PlanContext


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / 'facts.json').write_text('{"before":"fail"}')
        self.spec = dict(source="facts.json", expected={"before": "fail"})
        self.view = dict(places={"1": "a.go"}, rows=[dict(implementation=1, checks=["TestStart"])])
        self.code = self.root / "a.go"
        self.test = self.root / "a_test.go"
        self.code.write_text('package a\ntype T struct{}\nfunc (t *T) Start() bool {\n // }\n return true\n}\n')
        self.test.write_text('package a\nfunc TestStart(t *testing.T) { if !obj.Start() { t.Fatal() } }')

    @unittest.skipUnless(shutil.which("go"), "Go is optional")
    def test_go_selection(self):
        context = PlanContext(self.root, self.spec, view=self.view)
        self.assertEqual(context.excerpt, dict(path="a.go", first=3, last=6))
        self.assertIn("return true", context.instruction())
        self.assertNotIn("t.Fatal", context.instruction())
        self.assertEqual(context.evaluate("plan")["observation_check"]["symbol"], "T.Start")
        self.test.write_text("changed")
        self.assertIn("source_changed", context.evaluate("plan")["observation_check"]["issues"])
        direct = dict(self.spec, excerpt=dict(path="a.go", symbol="T.Start"))
        self.assertEqual(PlanContext(self.root, direct).excerpt, context.excerpt)

    @unittest.skipUnless(shutil.which("go"), "Go is optional")
    def test_go_ambiguity(self):
        self.code.write_text(self.code.read_text() + 'func (v V) Start() bool { return false }')
        with self.assertRaisesRegex(ValueError, "T.Start.*V.Start"):
            PlanContext(self.root, self.spec, view=self.view)
        for excerpt in (dict(test="TestOther"), dict(path="../a.go", symbol="T.Start"),
                        dict(path="a.go", symbol=""), dict(test="TestStart", first=1)):
            with self.assertRaises(ValueError):
                PlanContext(self.root, dict(self.spec, excerpt=excerpt), view=self.view)

    @unittest.skipUnless(shutil.which("go"), "Go is optional")
    def test_go_shared_line_is_not_an_excerpt(self):
        self.code.write_text("package a\nfunc Start() {}; func Extra() {}\n")
        for symbol in ("Start", "Extra"):
            spec = dict(self.spec, excerpt=dict(path="a.go", symbol=symbol))
            with self.subTest(symbol=symbol), self.assertRaisesRegex(ValueError, "целыми строками"):
                PlanContext(self.root, spec)

    def test_request_routing(self):
        from spydell.codex import _options

        base = dict(change="p", task="1", action="plan", goal="Plan")
        plan = _options(dict(base, facts=self.spec), False)
        self.assertTrue(plan.planning)
        self.assertEqual(plan, _options(dict(base, operation="context", plan_context=self.spec), False))
        strict = _options(dict(base, observation_check=self.spec), False)
        self.assertFalse(strict.planning)
        self.assertFalse(strict.local)
        verify = dict(base, action="verify")
        table = dict(test_map={"x": {"condition": "X", "test": "Y"}}, source="facts.json")
        self.assertTrue(_options(dict(verify, facts=table), False).local)
        for args in (dict(base, facts=self.spec, observation_check=self.spec),
                     dict(base, facts=table), dict(verify, plan_context=self.spec),
                     dict(base, operation="resource"), dict(base, facts=None)):
            with self.assertRaises(ValueError):
                _options(args, False)

    def test_single_snapshot(self):
        from unittest.mock import patch
        from spydell.core import Reader
        from spydell.state import Project, Snapshot, stamp

        folder = self.root / "openspec/changes/p"
        folder.mkdir(parents=True)
        source = folder / "tasks.md"
        source.write_text("before")
        state = Snapshot(folder, "spydell", {}, {}, True, stamp(folder))
        opts = dict(operation="handoff", change="p", action="implement", task="1", goal="Plan")
        reader = Reader(Project(self.root))
        with patch.object(Project, "read", return_value=state) as read, \
                patch.object(reader, "_action", return_value=dict(strict_valid=True, candidates=["1"])) as gate, \
                patch("spydell.artifacts.derive", return_value=dict(candidates=["1"])) as derive:
            view, guard = reader.prepare_write(opts)
            read.assert_called_once_with("p")
            self.assertIs(gate.call_args.args[0], derive.call_args.args[1])
            guard()
            source.write_text("after")
            with self.assertRaises(ValueError):
                guard()
            gate.return_value["candidates"] = []
            with self.assertRaises(ValueError):
                reader.prepare_write(opts)
            derive.assert_called_once()

    def test_shared_materials(self):
        from spydell.codex import _turn_text
        from spydell.observations import ObservationCheck

        body = "unique " + "x" * 150
        source = self.root / "spec.md"
        source.write_text("# Header\n" + body)
        spec = dict(self.spec, required_sources=["spec.md"])
        payload = dict(assignment={}, rows=[dict(criteria=body)], constraints="Keep", user_goal="Goal")
        text = _turn_text(payload, "", ObservationCheck(self.root, spec))
        self.assertEqual(text.count(body), 1)
        self.assertIn('"document":"spec.md"', text)
        self.assertIn("Keep", text)
        self.assertEqual(payload["rows"][0]["criteria"], body)
        source.write_text(body+"\n"+body)
        self.assertEqual(_turn_text(payload, "", ObservationCheck(self.root, spec)).count(body), 3)

    def test_storage_boundary(self):
        import ast
        import graphlib
        import spydell

        modules = Path(spydell.__file__).parent
        graph = {}
        for file in modules.rglob("*.py"):
            parts = file.relative_to(modules).with_suffix("").parts
            imports = set()
            for node in ast.walk(ast.parse(file.read_text())):
                if isinstance(node, ast.ImportFrom) and node.level:
                    targets = [node.module] if node.module else [a.name for a in node.names]
                    imports.update(".".join((*parts[:-node.level], name)) for name in targets)
            graph[".".join(parts)] = imports
        self.assertIn("experience.cli", graph)
        self.assertIn("storage", graph)
        self.assertIn("storage", graph["transaction"])
        self.assertFalse(graph["storage"] & {"resource_writer", "transaction", "question_resources"})
        # Enforce both no_dependency rules against the whole Editors module.
        model = (modules.parent / "docs/architecture/spydell/model.arch").read_text()
        editors = model.split("  MOD: Editors", 1)[1].split("  MOD:", 1)[0]
        import re
        targets = set(re.findall(r"(\w+)\.py", editors))
        self.assertIn("task_files", targets)
        for owner in ("storage", "transaction"):
            self.assertFalse(graph[owner] & targets)
        tuple(graphlib.TopologicalSorter(graph).static_order())

    def test_shared_schema(self):
        from spydell import api, core, cli

        self.assertIs(api.SCHEMAS, core.SCHEMAS)
        self.assertIs(api.SCHEMAS, cli.SCHEMAS)
        self.assertIs(api.validate, core.validate)
        self.assertEqual(len(core.SCHEMAS), 20)

    @unittest.skipUnless(shutil.which("go"), "Go is optional")
    def test_auto_plan_repeat(self):
        from unittest.mock import Mock, patch
        from spydell import assignments, excerpts
        from spydell.codex import Harness

        reader, rpc = Mock(), Mock()
        reader.project.root = self.root
        full = dict(self.view, complete=True, version="v1", mode="full",
                    assignment=assignments.prepare("plan", ["system"], "Plan", [], True))
        short = dict(complete=True, version="v1", mode="unchanged", assignment=full["assignment"])
        reader.call.side_effect = [full, short, full]
        rpc.request.return_value = {"turn": {"id": "test"}}
        client = Harness(rpc, "thread")
        client._finish = Mock(side_effect=lambda *a, **k: dict(answer="Plan", compacted=False, rereads=[]))
        request = dict(task="1", change="p", goal="Plan", action="plan", facts=self.spec)
        with patch.object(excerpts, "_declarations", wraps=excerpts._declarations) as parse:
            for i, key in enumerate(("sent", "reused", "sent")):
                if i == 2:
                    client.compacted(dict(method="thread/compacted", params={"threadId": "thread"}))
                report = client.turn(reader, request)["observation_check"]
                self.assertIn("a.go", report["sources"][key])
                self.assertEqual(report["status"], "generated")
            self.assertEqual(parse.call_count, 2)
