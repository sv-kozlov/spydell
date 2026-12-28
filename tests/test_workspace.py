"""Git operations here only affect disposable repositories."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import transaction, workspace
from spydell.core import Reader
from spydell.initialize import initialize
from spydell.question_resources import record
from spydell.state import Project, StateError


@unittest.skipUnless(shutil.which('git'), 'Requires Git')
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'main root'
        self.root.mkdir()
        self.project = Project(self.root)
        self.ignore = self.root / '.gitignore'
        self.git('init', '-q', '-b', 'main')
        (self.root / 'README.md').write_text('# Test\n')

    def git(self, *args, root=None):
        return subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                               '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *args],
                              cwd=root or self.root, capture_output=True, check=True, text=True).stdout

    def snapshot(self):
        name = initialize(self.project)['maps'][0]
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        return name

    def dashboard(self, name, *args, root=None):
        folder = (root or self.root) / Path(name).parent
        subprocess.run([sys.executable, '-m', 'spydell', 'dashboard', '--snapshot', str(folder), '--no-openspec', *args],
                       capture_output=True, check=True)
        return [folder / f'dashboard.{ext}' for ext in ('html', 'json')]

    def test_bundle_preview_checks_switch_without_rebinding_or_retiring_dashboard(self):
        name = self.snapshot()
        files = self.dashboard(name)
        marker = self.root / workspace.MARKER
        before = marker.read_bytes()
        self.git("switch", "-qc", "feature")
        reader = Reader(self.project)
        reader.call("config_check", {"bundle": True})
        self.assertEqual(marker.read_bytes(), before)
        self.assertTrue(all(path.exists() for path in files))
        files[0].write_bytes(b"edited")
        with self.assertRaisesRegex(StateError, "dashboard"):
            reader.call("config_check", {"bundle": True})

    def test_remove_only_regenerable_pair_after_switch(self):
        name = self.snapshot()
        reader = Reader(self.project)
        files = self.dashboard(name)
        self.assertIn(b'spydell-dashboard/v1', files[0].read_bytes())
        database = self.root / 'local.sqlite'
        database.write_bytes(b'local data')
        lock = self.root / workspace.LOCAL[0]
        inode = lock.stat().st_ino
        for branch in ('feature', 'main'):
            reader.call('ask', dict(question='Test', paths=[name]))
            self.assertTrue(all(p.exists() for p in files))
            if branch == 'feature':
                self.git('switch', '-qc', branch)
            else:
                self.git('switch', '-q', branch)
            reader.call('ask', dict(question='Test', paths=[name]))
            self.assertFalse(any(p.exists() for p in files))
            self.assertEqual(lock.stat().st_ino, inode)
            self.assertEqual(database.read_bytes(), b'local data')
            self.assertEqual(self.git('status', '--porcelain', '--', 'docs'), '')
            files = self.dashboard(name)
            self.assertTrue(all(p.exists() for p in files))

    def test_edited_or_unverified_pair_survives(self):
        name = self.snapshot()
        files = self.dashboard(name)
        self.git('branch', 'other')
        for path in files:
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original + b'edit')
                before = [f.read_bytes() for f in files]
                self.git('switch', '-q', 'other')
                with self.assertRaisesRegex(StateError, 'dashboard'):
                    workspace.guard(self.root)
                self.assertEqual([f.read_bytes() for f in files], before)
                self.git('switch', '-q', 'main')
                path.write_bytes(original)
        self.dashboard(name, '--out', str(files[0]))
        self.git('switch', '-q', 'other')
        with self.assertRaisesRegex(StateError, 'dashboard'):
            workspace.guard(self.root)
        self.assertTrue(all(p.exists() for p in files))

    def test_dashboard_from_unsaved_sources_is_not_disposable(self):
        name = self.snapshot()
        doc = self.root / name
        original = doc.read_bytes()
        doc.write_text('# Unsaved')
        files = self.dashboard(name)
        doc.write_bytes(original)
        self.git('switch', '-qc', 'feature')
        with self.assertRaisesRegex(StateError, 'dashboard'):
            workspace.guard(self.root)
        self.assertIn('Unsaved', files[1].read_text())
        self.assertTrue(files[0].exists())

    def test_blocker_prevents_any_cleanup(self):
        name = self.snapshot()
        files = self.dashboard(name)
        draft = files[0].parent / 'draft.md'
        draft.write_text('work')
        self.git('switch', '-qc', 'feature')
        with self.assertRaisesRegex(StateError, 'draft.md'):
            workspace.guard(self.root)
        self.assertTrue(all(p.exists() for p in files))
        self.assertEqual(draft.read_text(), 'work')

    def test_dashboard_conflict_restores_displaced_edit(self):
        name = self.snapshot()
        html, data = self.dashboard(name)
        original = html.read_bytes()
        self.git('switch', '-qc', 'other')
        move = workspace._exchange
        def interleave(source, target, **kwargs):
            if source == data:
                data.write_bytes(b'manual edit')
            move(source, target, **kwargs)
        with patch.object(workspace, '_exchange', side_effect=interleave), self.assertRaises(StateError):
            workspace.guard(self.root)
        self.assertEqual(html.read_bytes(), original)
        self.assertEqual(data.read_bytes(), b'manual edit')
        self.assertFalse(list((self.root / workspace.BASE).glob('.transaction-*')))

    def test_worktree_dashboards_expire_independently(self):
        name = self.snapshot()
        original = self.dashboard(name)
        saved = [p.read_bytes() for p in original]
        other = self.root.parent / 'parallel'
        self.git('worktree', 'add', '-qb', 'parallel', str(other))
        self.assertFalse((other / original[0].relative_to(self.root)).exists())
        generated = self.dashboard(name, root=other)
        workspace.guard(other)
        self.assertTrue(all(p.exists() for p in generated))
        self.git('switch', '--detach', '-q', root=other)
        workspace.guard(other)
        self.assertFalse(any(p.exists() for p in generated))
        self.assertEqual([p.read_bytes() for p in original], saved)
        generated = self.dashboard(name, root=other)
        self.git('switch', '-q', 'parallel', root=other)
        workspace.guard(other)
        self.assertFalse(any(p.exists() for p in generated))
        self.assertEqual([p.read_bytes() for p in original], saved)

    def test_tracked_dashboard_is_owned_by_git(self):
        name = self.snapshot()
        files = self.dashboard(name)
        self.git('add', '-f', *map(str, files))
        self.git('commit', '-qm', 'version dashboard')
        self.git('switch', '-qc', 'feature')
        workspace.guard(self.root)
        self.assertTrue(all(p.exists() for p in files))
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_create_and_update(self):
        self.ignore.write_bytes(b'# mine\r\n/docs/.spydell/.resources.lock\r\ncache/')
        self.ignore.chmod(0o640)
        result = initialize(self.project)
        self.assertEqual(result['storage']['gitignore'], 'updated')
        self.assertTrue(self.ignore.read_bytes().startswith(b'# mine\r\n/docs/.spydell/.resources.lock\r\ncache/\r\n'))
        self.assertEqual(self.ignore.stat().st_mode & 0o777, 0o640)
        before = self.ignore.stat().st_mtime_ns
        self.assertEqual(initialize(self.project)['storage']['gitignore'], 'unchanged')
        self.assertEqual(before, self.ignore.stat().st_mtime_ns)
        self.assertEqual(self.git('diff', '--cached', '--name-only'), '')
        for name in workspace.LOCAL:
            self.assertEqual(self.ignore.read_bytes().count(b'/' + os.fsencode(name) + b'\r\n'), 1)
            (self.root / name.replace('*', 'slot')).touch()
        folder = (self.root / result['maps'][0]).parent
        (folder / 'dashboard.html').touch()
        (folder / 'dashboard.json').touch()
        (folder / 'artifacts').mkdir()
        (folder / 'artifacts/results.jsonl').touch()
        (folder / 'requirements.md').touch()
        self.git('add', '.')
        self.assertEqual(set(self.git('ls-files').splitlines()), {
            '.gitignore', 'README.md', 'docs/product-map.md', result['maps'][0],
            'docs/.spydell/test/artifacts/results.jsonl', 'docs/.spydell/test/requirements.md'})

    def test_only_reports_from_qa_runs_are_staged(self):
        old = 'docs/qa/evidence/previous/screen.png'
        (self.root / old).parent.mkdir(parents=True)
        (self.root / old).touch()
        self.git('add', old)
        self.git('commit', '-qm', 'historical screenshot')
        initialize(self.project)
        self.assertEqual(initialize(self.project)['storage']['gitignore'], 'unchanged')
        shared = {'assets/icon.png', 'docs/qa/report.md',
                  'openspec/changes/legacy/acceptance/qa-report.md',
                  'openspec/changes/current/acceptance/results.json'}
        raw = {'docs/qa/evidence/run/step/' + name
               for name in ('screen.png', 'trace.zip', 'run.json', 'debug.log')}
        for name in shared | raw:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.git('add', '.')
        staged = set(self.git('diff', '--cached', '--name-only').splitlines())
        self.assertTrue(shared <= staged)
        self.assertFalse(raw & staged)
        self.assertEqual(self.git('ls-files', 'docs/qa/evidence').splitlines(), [old])

    def test_ignore_conflicts(self):
        self.ignore.write_text('.spydell/\n')
        with self.assertRaisesRegex(StateError, 'gitignore'):
            initialize(self.project)
        self.assertTrue(self.ignore.read_text().startswith('.spydell/\n'))
        self.assertFalse((self.root / 'docs/product-map.md').exists())
        self.git('add', '-f', workspace.LOCAL[0])
        with self.assertRaisesRegex(StateError, 'отслеживает'):
            initialize(self.project)

    def test_linked_ignore_and_separate_planning_root(self):
        code = self.root.parent / 'code'
        code.mkdir()
        project = Project(code, self.root)
        outside = code / '.gitignore'
        outside.write_text('mine\n')
        self.ignore.symlink_to(outside)
        with self.assertRaises(StateError):
            initialize(project)
        self.ignore.unlink()
        self.assertEqual(initialize(project)['storage']['gitignore'], 'created')
        self.assertEqual(outside.read_text(), 'mine\n')

    def test_branch_documents_and_dirty_switch(self):
        name = self.snapshot()
        reader = Reader(self.project)
        original = (self.root / name).read_bytes()
        self.git('switch', '-qc', 'feature')
        reader.call('ask', dict(question='Test', paths=[name]))
        self.assertIn('refs/heads/feature', (self.root / workspace.MARKER).read_text())
        (self.root / name).write_text('# Только в feature\n')
        self.git('add', name)
        self.git('commit', '-qm', 'feature')
        args = dict(question='Только', paths=[name])
        self.assertTrue(reader.call('ask', args)['hits'])
        draft = self.root / workspace.BASE / 'draft.md'
        draft.write_text('unfinished')
        self.git('switch', '-q', 'main')
        self.assertEqual((self.root / name).read_bytes(), original)
        for action in (lambda: reader.call('ask', args), lambda: initialize(self.project),
                       lambda: record(self.project, name, 'Question?')):
            with self.assertRaisesRegex(StateError, 'draft.md'):
                action()
        self.assertEqual(draft.read_text(), 'unfinished')
        self.git('switch', '-q', 'feature')
        draft.rename(self.root.parent / 'saved.md')
        self.git('switch', '-q', 'main')
        self.assertFalse(reader.call('ask', args)['hits'])
        self.assertEqual(initialize(self.project)['created'], [])
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_staged_changes_and_detached_head(self):
        name = self.snapshot()
        (self.root / name).write_text('staged')
        self.git('add', name)
        self.git('switch', '--detach', '-q')
        with self.assertRaisesRegex(StateError, 'map.md'):
            initialize(self.project)
        self.assertEqual((self.root / name).read_text(), 'staged')

    def test_branch_before_init_has_no_inherited_documents(self):
        self.git('add', 'README.md')
        self.git('commit', '-qm', 'before init')
        self.git('branch', 'legacy')
        name = self.snapshot()
        self.git('switch', '-q', 'legacy')
        self.assertFalse((self.root / name).exists())
        self.assertFalse(self.ignore.exists())
        result = initialize(self.project)
        self.assertEqual(result['storage']['gitignore'], 'created')
        self.assertIn(name, result['created'])

    def test_clean_switch_binds_on_first_write(self):
        name = self.snapshot()
        before = self.ignore.read_bytes()
        self.git('switch', '-qc', 'feature')
        record(self.project, name, 'Question?')
        self.assertEqual(self.ignore.read_bytes(), before)
        self.assertIn('refs/heads/feature', (self.root / workspace.MARKER).read_text())
        self.assertEqual(self.git('diff', '--name-only').strip(), name)
        self.git('switch', '-q', 'main')
        with self.assertRaisesRegex(StateError, 'map.md'):
            Reader(self.project).call('ask', dict(question='Question'))

    def test_detached_head_rebinds_without_touching_project_files(self):
        name = self.snapshot()
        self.git('switch', '--detach', '-q')
        reader = Reader(self.project)
        reader.call('ask', dict(question='Test', paths=[name]))
        marker = self.root / workspace.MARKER
        self.assertIn(self.git('rev-parse', 'HEAD').strip(), marker.read_text())
        stamp = marker.stat().st_mtime_ns
        reader.call('ask', dict(question='Test', paths=[name]))
        self.assertEqual(marker.stat().st_mtime_ns, stamp)
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_orphan_local_backup_blocks_rebind(self):
        name = self.snapshot()
        slot = self.root / workspace.BASE / '.transaction-leftover'
        slot.write_bytes(b'local edits')
        marker = self.root / workspace.MARKER
        before = marker.read_bytes()
        self.git('switch', '-qc', 'feature')
        with self.assertRaisesRegex(StateError, 'transaction-leftover'):
            Reader(self.project).call('ask', dict(question='Test', paths=[name]))
        self.assertEqual(marker.read_bytes(), before)
        self.assertEqual(slot.read_bytes(), b'local edits')

    def test_new_worktree_checks_untracked_files_before_binding(self):
        name = self.snapshot()
        other = self.root.parent / 'fresh'
        self.git('worktree', 'add', '-qb', 'parallel', str(other))
        draft = other / workspace.BASE / 'draft.md'
        draft.write_text('unknown origin')
        with self.assertRaisesRegex(StateError, 'draft.md'):
            record(Project(other), name, 'Separate?')
        self.assertFalse((other / workspace.MARKER).exists())
        self.assertEqual(draft.read_text(), 'unknown origin')
        draft.rename(self.root.parent / 'saved.md')
        record(Project(other), name, 'Separate?')
        self.assertTrue((other / workspace.MARKER).is_file())

    def test_nested_planning_root_and_ignored_dashboard(self):
        planning = self.root / 'planning'
        planning.mkdir()
        project = Project(self.root, planning)
        name = initialize(project)['maps'][0]
        self.assertFalse(self.ignore.exists())
        self.git('add', '.')
        self.git('commit', '-qm', 'nested project')
        dashboard = (planning / name).with_name('dashboard.json')
        dashboard.write_text('{}')
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.git('switch', '-qc', 'feature')
        with self.assertRaisesRegex(StateError, 'dashboard.json'):
            initialize(project)
        dashboard.rename(self.root.parent / 'old-dashboard.json')
        self.assertEqual(initialize(project)['created'], [])

    def test_rules_before_git_and_after_git_init(self):
        plain = self.root.parent / 'plain'
        plain.mkdir()
        project = Project(plain)
        first = initialize(project)
        self.assertFalse(first['storage']['git'])
        self.assertFalse((plain / workspace.MARKER).exists())
        self.git('init', '-q', root=plain)
        second = initialize(project)
        self.assertTrue(second['storage']['git'])
        self.assertEqual(second['storage']['gitignore'], 'unchanged')
        self.assertTrue((plain / workspace.MARKER).is_file())

    def test_worktree_uses_only_committed_files_and_own_lock(self):
        name = self.snapshot()
        original = (self.root / name).read_bytes()
        (self.root / name).write_text('local only')
        (self.root / workspace.BASE / 'draft.md').write_text('draft')
        other = self.root.parent / 'other'
        self.git('worktree', 'add', '-qb', 'parallel', str(other))
        with self.assertRaisesRegex(StateError, 'planning-root'):
            Project(other, self.root)
        self.assertEqual((other / name).read_bytes(), original)
        self.assertFalse((other / workspace.BASE / 'draft.md').exists())
        for path in workspace.LOCAL:
            self.assertFalse((other / path).exists())
        Reader(Project(other)).call('ask', dict(question='Test', paths=[name]))
        self.assertEqual(self.git('status', '--porcelain', root=other), '')
        self.assertIn('refs/heads/parallel', (other / workspace.MARKER).read_text())
        self.assertFalse(os.path.samefile(other / workspace.LOCAL[0], self.root / workspace.LOCAL[0]))
        self.git('switch', '-qc', 'parallel-next', root=other)
        record(Project(other), name, 'Separate?')
        self.assertIn('Separate?', (other / name).read_text())
        self.assertEqual((self.root / name).read_text(), 'local only')

    def test_interrupted_recovery_bound_to_branch_and_worktree(self):
        name = self.snapshot()
        old = (self.root / name).read_bytes()
        self.git('branch', 'other')
        with patch.object(transaction, '_finish', side_effect=OSError), self.assertRaises(OSError):
            transaction.commit(self.root, [(name, old, 'unfinished')])
        self.git('switch', '-q', 'other')
        with self.assertRaisesRegex(StateError, 'Журнал'):
            transaction.recover(self.project)
        self.assertEqual((self.root / name).read_text(), 'unfinished')
        other = self.root.parent / 'copy'
        self.git('worktree', 'add', '-q', '--detach', str(other))
        journal = workspace.LOCAL[1]
        shutil.copyfile(self.root / journal, other / journal)
        with self.assertRaisesRegex(StateError, 'Журнал'):
            transaction.recover(Project(other))
        self.git('switch', '-q', 'main')
        self.assertEqual(transaction.recover(self.project)['recovered'], [name])
        self.assertEqual((self.root / name).read_bytes(), old)
