import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import compat, doctor
from spydell.core import Reader
from spydell.state import Project, StateError
from spydell.cli import validate_document

ROOT = Path(__file__).resolve().parents[1]


class Diagnostics(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = Project(self.root)
        env = patch.dict(
            os.environ, HOME=str(self.root), CODEX_HOME=str(self.root / ".codex")
        )
        env.start()
        self.addCleanup(env.stop)

    def test_config_reports_unknown_fields_and_unavailable_references(self):
        path = self.root / 'openspec/config.yaml'
        path.parent.mkdir()
        path.write_text('schema: spydell\ncontex: typo\nreferences:\n  - missing\npresets: []\n')
        response = type('Process', (), {'stdout': '{"stores": []}'})()
        with patch('spydell.doctor.subprocess.run', return_value=response):
            data = doctor.openspec_config(self.project)
        self.assertEqual(data['status'], 'warning')
        self.assertEqual(data['root'], str(self.root))
        self.assertEqual(data['planning'], str(self.root))
        self.assertTrue(any('contex' in item for item in data['warnings']))
        self.assertEqual(data['references'][0]['available'], False)
        self.assertFalse(data['references'][0]['content_read'])
        self.assertFalse(data['references'][0]['trusted'])

    def test_plugin_launcher_needs_client_confirmation(self):
        config = ROOT / ".mcp.json"
        with patch("spydell.doctor.subprocess.run") as run:
            row = doctor.client(config, "claude", {})
        run.assert_not_called()
        self.assertEqual((row["status"], row["live"]), ("unknown", "unknown"))
        self.assertIn("плагин", row["reason"])

    def test_build_aliases_live_configuration_and_documents(self):
        for label in ("one", "two"):
            base = self.root / label
            entry = base / "bin/spydell"
            entry.parent.mkdir(parents=True)
            entry.write_text("not executable code")
            entry.chmod(0o700)
            package = base / "lib/python3.12/site-packages/spydell"
            package.mkdir(parents=True)
            (package / "core.py").write_text(label)
            meta = package.parent / "spydell-1.dist-info"
            meta.mkdir()
            (meta / "METADATA").write_text("Version: 1.0\n")
        alias = self.root / "alias/spydell"
        alias.parent.mkdir()
        one = self.root / "one/bin/spydell"
        alias.symlink_to(one)
        codex = self.root / "config.toml"
        codex.write_text(
            f'[mcp_servers.spydell]\ncommand="{entry}"\nargs=["mcp"]\nsecret="HIDDEN"'
        )
        claude = self.root / ".mcp.json"
        claude.write_text(
            json.dumps(
                {"mcpServers": {"spydell": {"command": str(alias), "args": ["mcp"]}}}
            )
        )
        for folder in (".agents/skills", ".codex/skills"):
            path = self.root / folder / "spydell/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("placeholder")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch.dict(
            os.environ, PATH=os.pathsep.join(str(p.parent) for p in (entry, one, alias))
        ):
            report = doctor.diagnostics(
                self.project, documents=["missing"], codex=codex
            )
        self.assertNotIn("HIDDEN", str(report))
        a, b = report["commands"]
        self.assertEqual(a["version"], b["version"])
        self.assertNotEqual(a["build"], b["build"])
        self.assertEqual(len(b["aliases"]), 2)
        self.assertEqual(report["skills"]["duplicates"], ["spydell"])
        self.assertEqual(report["documents"][0]["status"], "problem")
        self.assertEqual(doctor.client(codex, "codex", b)["status"], "problem")
        row = doctor.client(claude, "claude", b)
        self.assertEqual(row["live"], "unknown")
        proof = dict(
            success=True,
            method="execute",
            root=str(self.root),
            target=b["target"],
            server_version=b["version"] + "+" + b["build"],
        )
        self.assertEqual(doctor.observed(row, proof, self.project, b)["live"], "ok")
        self.assertEqual(doctor.observed(row, {**proof, "method": "init"}, self.project, b)["live"], "ok")
        for args in (
            ["--root", str(self.root / "other"), "mcp"],
            ["--root=/other", "mcp"],
        ):
            with patch(
                "spydell.doctor.json.loads",
                return_value={
                    "mcpServers": {"spydell": {"command": str(alias), "args": args}}
                },
            ):
                changed = doctor.client(claude, "claude", b)
            self.assertEqual(
                doctor.observed(changed, proof, self.project, b)["live"], "problem"
            )
        proof["target"] = str(entry)
        self.assertEqual(
            doctor.observed(row, proof, self.project, b)["live"], "problem"
        )
        self.assertEqual(
            before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        )

    def test_replaced_build_and_selected_skill(self):
        reader = Reader(self.project)
        query = dict(source="guide", question="test", action="verify")
        with patch.object(compat, "LOADED", ()):
            self.assertFalse(reader.call("ask", query)["complete"])
        with patch.dict(os.environ, SPYDELL_SKILLS_DIR=str(self.root)):
            self.assertIn("spydell-verify", str(reader.call("ask", query)["issues"]))
            shutil.copytree(
                ROOT / "skills/spydell-verify", self.root / "spydell-verify"
            )
            self.assertFalse(reader.call("ask", query)["complete"])
            shutil.copytree(ROOT / "skills/spydell", self.root / "spydell")
            self.assertTrue(reader.call("ask", query)["complete"])
            (self.root / "spydell-verify/SKILL.md").write_text("invalid")
            self.assertFalse(reader.call("ask", query)["complete"])

    def test_packaged_validators(self):
        m = Path("docs/.spydell/agent-workflow")
        for kind, document in (
            ("map", m / "map.md"),
            ("roadmap", m / "roadmap.md"),
            ("trace", Path("openspec/changes/own-agent-workflow")),
        ):
            if (ROOT / document).exists():
                result = validate_document(
                    ROOT, kind, document, m / "map.md" if kind == "roadmap" else None
                )
                self.assertTrue(result["valid"], result["issues"])
        with self.assertRaises(StateError):
            validate_document(self.root, "map", ROOT / m / "map.md", None)

    @unittest.skipUnless(shutil.which("openspec"), "native CLI")
    def test_schema_replaced_in_session(self):
        src = ROOT / "openspec/schemas/spydell"
        target = self.root / "openspec/schemas/spydell"
        shutil.copytree(src, target)
        change = self.root / "openspec/changes/sample"
        change.mkdir(parents=True)
        (change / ".openspec.yaml").write_text("schema: spydell\n")
        tasks = change / "tasks.md"
        tasks.write_text("- [ ] 1.1 Model. Зависит от — нет.\n")
        (self.root / "AGENTS.md").write_text("Local independence")
        reader = Reader(self.project)
        query = {"operation": "readiness", "change": "sample"}
        self.assertFalse(reader.call("execute", query)["authorized"])
        path = target / "schema.yaml"
        source = path.read_text()
        path.write_text(source.replace("tracks: tasks.md", "tracks: other.md"))
        with self.assertRaisesRegex(StateError, r"apply\.tracks.*tasks\.md.*совместимую схему") as error:
            reader.call("execute", query)
        self.assertIn(str(path), str(error.exception))
        self.assertIn('"**/tasks.md"', str(error.exception))
        self.assertTrue(
            reader.call("ask", dict(question="independence", paths=["AGENTS.md"]))[
                "hits"
            ]
        )
        schema = doctor.diagnostics(self.project, change="sample")["schema"]
        self.assertEqual(schema["status"], "problem")
        self.assertEqual(schema["path"], str(path))
        self.assertEqual(schema["version"], 1)
        self.assertNotEqual(source, path.read_text())
        path.write_text(source.replace("tracks: tasks.md", 'tracks: "**/tasks.md"'))
        with self.assertRaisesRegex(StateError, r'"\*\*/tasks\.md".*generates.*apply\.tracks'):
            reader.call("execute", query)
        path.write_text(source)
        restored = reader.call("execute", query)
        self.assertNotIn("commands", restored)
        self.assertEqual(restored["progress"]["total"], 1)
        self.assertEqual(tasks.read_text(), "- [ ] 1.1 Model. Зависит от — нет.\n")

    def test_incomplete_specialist_set(self):
        folder = self.root / "skills"
        shutil.copytree(ROOT / "skills", folder)
        row = doctor.skill_report(self.project, [folder])["locations"][0]
        self.assertEqual(row["status"], "ok", row)
        self.assertEqual(set(row["builds"]), set(doctor.SKILLS))
        self.assertIn("spydell-plan", row["builds"])
        (folder / "spydell-architecture/SKILL.md").write_text("invalid")
        (folder / "spydell-qa/SKILL.md").unlink()
        row = doctor.skill_report(self.project, [folder])["locations"][0]
        self.assertEqual(row["status"], "problem")
        self.assertEqual(row["invalid"], ["spydell-architecture"])
        self.assertEqual(row["missing"], ["spydell-qa"])

    def test_unavailable_common_entry(self):
        folder = self.root / "skills"
        shutil.copytree(ROOT / "skills", folder)
        (folder / "spydell/references/entry.md").unlink()
        row = doctor.skill_report(self.project, [folder])["locations"][0]
        self.assertEqual(row["status"], "problem")
        self.assertIn("spydell-verify", row["invalid"])
        self.assertIn("spydell-plan", row["invalid"])
        with patch.dict(os.environ, SPYDELL_SKILLS_DIR=str(folder)):
            self.assertIn("spydell-verify", compat.skill_issue("verify"))
