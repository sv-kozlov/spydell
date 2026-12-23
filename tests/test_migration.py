"""V7 / Q15. Only disposable installations and projects."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from spydell import migration as m


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.a, self.b = self.base / "A", self.base / "B"
        self.a.mkdir()
        self.b.mkdir()
        self.file = self.a / "AGENTS.md"
        self.backup = self.base / "backup"
        self.scope = dict(consumers=[self.a], coverage_confirmed=True)

    def cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            status = m.main([str(self.a), *map(str, args)])
        return status, json.loads(buf.getvalue())

    def edit(self, *rows, backup=None):
        ids = [row["id"] for row in rows]
        return m.apply(
            [self.a], ids, compatible=ids, backup=backup or self.backup, **self.scope
        )

    def test_migration_exchange_conflict(self):
        from spydell import storage
        self.file.write_text('$spydell-triz\n')
        swap = storage._exchange
        def interleave(*args, **kwargs):
            self.file.write_text('editor\n')
            swap(*args, **kwargs)
        with patch.object(storage, '_exchange', side_effect=interleave), self.assertRaises(ValueError):
            self.edit(*m.scan([self.a])['findings'])
        saved, = self.a.glob('.spydell-*')
        self.assertEqual(saved.read_text(), 'editor\n')
        self.assertTrue((self.backup / 'manifest.json').exists())
        self.assertIn('spydell', self.file.read_text())

    def test_preview_partial_conflict_confirm_repeat(self):
        before = "Правило владельца\r\n$spydell-triz\r\n[Метод](skills/spydell-triz/SKILL.md)\r\n"
        self.file.write_bytes(before.encode())
        history = self.a / "README.md"
        history.write_text("## Что изменилось\n### 0.7\nspydell-triz\n")
        status, preview = self.cli()
        self.assertEqual(status, 2)
        call, path, archived = preview["findings"]
        self.assertEqual(
            [call["kind"], path["kind"], archived["kind"]], ["call", "path", "history"]
        )
        self.assertEqual((call["line"], path["line"]), (2, 3))
        self.assertIn("ТРИЗ", call["replacement"])
        self.assertIn("triz/guide.md", path["replacement"])
        self.assertNotIn("владельца", str(preview))
        self.assertEqual(self.file.read_bytes(), before.encode())
        status, partial = self.cli(
            "--approve", call["id"], "--compatible", call["id"], "--backup", self.backup
        )
        self.assertEqual(status, 2)
        self.assertEqual(partial["findings"], [path, archived])
        owner = self.file.read_bytes().replace("Метод".encode(), "Свой метод".encode())
        self.file.write_bytes(owner)
        status, conflict = self.cli(
            "--approve",
            path["id"],
            "--compatible",
            path["id"],
            "--backup",
            self.base / "new",
        )
        self.assertEqual(status, 1)
        self.assertEqual(self.file.read_bytes(), owner)
        new = conflict["findings"][0]
        self.assertNotEqual(path["id"], new["id"])
        done = self.edit(new, backup=self.base / "new")
        self.assertTrue(done["ready"])
        self.assertEqual(m.scan([self.a], **self.scope), done)
        self.assertEqual(
            self.file.read_bytes(),
            owner.replace(path["old"].encode(), path["replacement"].encode()),
        )
        self.assertIn("spydell-triz", history.read_text())

    def test_shared_precedence_and_no_access_to_unselected_consumer(self):
        (self.b / "AGENTS.md").write_text("spydell-triz")
        self.assertFalse(m.scan([self.a])["ready"])
        self.assertFalse(m.scan([self.a], coverage_confirmed=True)["ready"])
        with patch.object(m, "_directory", wraps=m._directory) as dirs:
            report = m.scan(
                [self.a], consumers=[self.a, self.b], coverage_confirmed=True
            )
            dirs.assert_called_once_with(self.a)
        self.assertEqual(report["unchecked_consumers"], [str(self.b)])
        self.assertFalse(report["ready"])
        self.assertFalse(m.scan([self.a], isolated=True)["ready"])
        isolated = m.scan(
            [self.a], consumers=[self.a, self.b], isolated=True, isolation_verified=True
        )
        self.assertTrue(isolated["ready"])
        self.assertEqual((self.b / "AGENTS.md").read_text(), "spydell-triz")
        self.assertFalse(
            m.scan(
                [self.a, self.b], consumers=[self.a, self.b], coverage_confirmed=True
            )["ready"]
        )

    def test_gaps_and_exclusions(self):
        (self.b / "AGENTS.md").write_text("spydell-triz")
        (self.a / "linked").symlink_to(self.b, target_is_directory=True)
        self.file.symlink_to(self.b / "AGENTS.md")
        (self.a / "config.yml").write_bytes(b"\xff")
        (self.a / "huge.md").write_bytes(b" " * (m.LIMIT + 1))
        (self.a / "bad.md").write_bytes(b"\0spydell-triz")
        (self.a / ".env").write_text("spydell-triz")
        (self.a / "node_modules").mkdir()
        (self.a / "node_modules/plugin.js").write_text("spydell-triz")
        r = m.scan([self.a, self.base / "missing", self.a / "linked"], **self.scope)
        self.assertEqual(r["findings"], [])
        self.assertFalse(r["ready"])
        self.assertEqual(len(r["gaps"]), 7)
        self.assertEqual(r["skipped"][str(self.a)], dict(generated=1, sensitive=1))

    def test_automation_ambiguous_and_history_never_modified(self):
        (self.a / "run.sh").write_text("exec spydell-evaluator")
        (self.a / "config.json").write_text('{"name":"spydell-ai-agents"}')
        (self.a / "CHANGELOG.md").write_text("spydell-unslop")
        self.file.write_text(
            "spydell-systems/SKILL.md#missing\n```sh\nspydell-triz\n```"
        )
        findings = m.scan([self.a])["findings"]
        self.assertCountEqual(
            [row["kind"] for row in findings],
            ["automation"] * 3 + ["ambiguous", "history"],
        )
        for row in findings:
            self.assertIsNone(row["replacement"])
            with self.assertRaises(ValueError):
                self.edit(row)
        self.assertFalse(self.backup.exists())

    def test_refusal_read_only_and_symlink_swap(self):
        self.file.write_text("spydell-triz")
        (row,) = m.scan([self.a])["findings"]
        with self.assertRaises(ValueError):
            m.apply([self.a], [row["id"]], compatible=[], backup=self.backup)
        self.file.chmod(0o400)
        with self.assertRaises(ValueError):
            self.edit(row)
        self.file.rename(self.b / "copy")
        self.file.symlink_to(self.b / "copy")
        with self.assertRaises(ValueError):
            self.edit(row)
        self.assertFalse(self.backup.exists())
        self.assertEqual((self.b / "copy").read_text(), "spydell-triz")

    def test_rollback_preserves_later_work_and_refuses_edited_fragment(self):
        original = "spydell-triz и spydell-triz\n- [ ] задача\n"
        self.file.write_text(original)
        self.file.chmod(0o640)
        first, second = m.scan([self.a])["findings"]
        self.edit(second)
        installed = self.file.read_text()
        self.assertEqual(
            installed, "spydell-triz и " + second["replacement"] + "\n- [ ] задача\n"
        )
        self.assertEqual(os.stat(self.file).st_mode & 0o777, 0o640)
        self.assertEqual((self.backup / "0.original").read_text(), original)
        self.file.write_text("Замена владельца\n")
        with self.assertRaises(ValueError):
            m.rollback([self.a], self.backup)
        self.assertEqual(self.file.read_text(), "Замена владельца\n")
        self.file.write_text("Запись\n" + installed.replace("[ ]", "[x]"))
        m.rollback([self.a], self.backup)
        self.assertEqual(
            self.file.read_text(), "Запись\n" + original.replace("[ ]", "[x]")
        )
        self.edit(*m.scan([self.a])["findings"], backup=self.base / "retry")
        self.assertEqual(self.file.read_text().count("ТРИЗ"), 2)

    def test_interruption_after_first_write_then_restore_and_retry(self):
        other = self.a / "CLAUDE.md"
        for path in (self.file, other):
            path.write_text("$spydell-systems\n")
        rows = m.scan([self.a])["findings"]
        original_replace = m._replace

        def interrupt(target, *args):
            if target == other:
                raise OSError("interrupted")
            original_replace(target, *args)

        with (
            patch.object(m, "_replace", side_effect=interrupt),
            self.assertRaises(OSError),
        ):
            self.edit(*rows)
        self.assertIn("системный анализ", self.file.read_text())
        self.assertEqual(other.read_text(), "$spydell-systems\n")
        self.file.write_text(self.file.read_text() + "- [x] готово\n")
        undone = m.rollback([self.a], self.backup)
        self.assertEqual(self.file.read_text(), "$spydell-systems\n- [x] готово\n")
        result = self.edit(*undone["findings"], backup=self.base / "again")
        self.assertTrue(result["ready"])
        for path in (self.file, other):
            self.assertEqual(path.read_text().count("системный анализ"), 1)

    def test_nested_consumer_not_selected(self):
        nested = self.a / "subproject"
        nested.mkdir()
        (nested / "AGENTS.md").write_text("spydell-triz")
        with patch.object(m, "_read", wraps=m._read) as read:
            report = m.scan(
                [self.a], consumers=[self.a, nested], coverage_confirmed=True
            )
            read.assert_not_called()
        self.assertEqual(report["unchecked_consumers"], [str(nested)])
        self.assertFalse(report["ready"])

    def test_edited_while_writing_and_linked_backup(self):
        self.file.write_text("spydell-triz")
        (row,) = m.scan([self.a])["findings"]
        link = self.base / "linked"
        link.symlink_to(self.b)
        with self.assertRaises(OSError):
            self.edit(row, backup=link / "backup")
        self.assertEqual(list(self.b.iterdir()), [])
        write = m._write

        def concurrent(fd, name, data, mode):
            write(fd, name, data, mode)
            if name.startswith(".spydell-"):
                self.file.write_text("Правка владельца")

        with (
            patch.object(m, "_write", side_effect=concurrent),
            self.assertRaises(ValueError),
        ):
            self.edit(row)
        self.assertEqual(self.file.read_text(), "Правка владельца")
        self.assertEqual(list(self.a.iterdir()), [self.file])

    def test_rollback_honors_narrower_scope(self):
        nested = self.a / "subproject"
        nested.mkdir()
        target = nested / "AGENTS.md"
        target.write_text("spydell-systems")
        self.edit(*m.scan([self.a])["findings"])
        with self.assertRaises(ValueError):
            m.rollback([self.a], self.backup, consumers=[self.a, nested])
        self.assertIn("системный анализ", target.read_text())


class History(unittest.TestCase):
    def test_changed_line_copied_into_history_is_not_a_rollback_target(self):
        with self.assertRaises(ValueError):
            m._undo(
                "spydell-triz\n",
                "use TRIZ\n",
                "owner edit\n## История\nuse TRIZ\n",
                "AGENTS.md",
            )

    def test_same_section_example_cannot_replace_an_edited_call(self):
        with self.assertRaises(ValueError):
            m._undo(
                "## Инструкции\nspydell-triz\nДругой абзац\n",
                "## Инструкции\nuse TRIZ\nДругой абзац\n",
                "## Инструкции\nowner edit\nДругой абзац\nПример\nuse TRIZ\n",
                "AGENTS.md",
            )

    def test_example_with_repeated_anchor_is_not_a_rollback_target(self):
        with self.assertRaises(ValueError):
            m._undo(
                "## Инструкции\n$spydell-triz\nПодпись\n",
                "## Инструкции\nuse TRIZ\nПодпись\n",
                "## Инструкции\nПравка владельца\nПодпись\nПример\nuse TRIZ\nПодпись\n",
                "AGENTS.md",
            )
