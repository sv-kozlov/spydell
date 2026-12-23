import shutil
import unittest
from tests.test_resource_writer import ResourceWriterTests
from spydell.resource_writer import write
from spydell.resource_editor import edit
from spydell.task_files import files
from spydell.state import StateError

class MultiTaskTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ResourceWriterTests(methodName='test_creation_retry_history_and_addresses')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        f = self.fixture
        (f.base / '.openspec.yaml').write_text('schema: multi\n')
        schema = f.root / 'openspec/schemas/multi/schema.yaml'
        schema.parent.mkdir(parents=True)
        schema.write_text('artifacts:\n  - id: tasks\n    generates: "**/tasks.md"\napply:\n  tracks: "**/tasks.md"\n')
        self.nested = f.base / 'backend/tasks.md'
        self.nested.parent.mkdir()
        self.nested.write_text('# Tasks\n\n## 1. Group\n- [ ] 1.3 Backend. Зависит от 1.1.\n')

    def test_creation_and_edit_check_dependencies_across_files(self):
        f = self.fixture
        item = f.obj('task')
        item.update(path=f.base_name + 'backend/tasks.md', dependencies=['1.1'])
        result = write(f.project, 'demo', item)
        self.assertEqual(result['id'], '1.8')
        data = {'kind':'task', 'path':item['path'], 'id':'1.8', 'mode':'read'}
        original = edit(f.project, 'demo', data)
        updated = edit(f.project, 'demo', {**data, 'mode':'update', 'revision':original['revision'], 'dependencies':['2.1']})
        self.assertTrue(updated['changed'])
        text = self.nested.read_text()
        self.assertIn('Зависит от 2.1', text)
        with self.assertRaises(StateError):
            edit(f.project, 'demo', {**data, 'mode':'update', 'revision':updated['revision'], 'dependencies':['1.8']})

    def test_unknown_glob_fails_closed(self):
        p = self.fixture.root / 'openspec/schemas/multi/schema.yaml'
        p.write_text('apply:\n  tracks: "*.md"\n')
        with self.assertRaises(StateError):
            files(self.fixture.root, 'demo')

    def test_config_selects_schema_without_change_metadata(self):
        f = self.fixture
        (f.base / '.openspec.yaml').unlink()
        (f.root / 'openspec/config.yaml').write_text('schema: multi\n')
        self.assertEqual(len(files(f.root, 'demo')), 2)

    def test_archive_uses_every_tracked_file(self):
        from spydell.constraints import archived
        f = self.fixture
        archive = f.root / 'openspec/changes/archive/2026-01-01-demo'
        archive.parent.mkdir()
        shutil.copytree(f.base, archive)
        (f.base / '.openspec.yaml').write_text('schema: multi\n')
        shutil.rmtree(f.base)
        self.assertFalse(archived(f.root / 'openspec/changes', 'demo'))
        nested = archive / 'backend/tasks.md'
        nested.write_text(nested.read_text().replace('[ ]', '[x]'))
        main = archive / 'tasks.md'
        main.write_text(main.read_text().replace('[ ]', '[x]'))
        self.assertTrue(archived(f.root / 'openspec/changes', 'demo'))

    def test_discovery_uses_the_only_nested_task_file(self):
        from spydell.discovery import draft
        from spydell.brief import _backlog
        f = self.fixture
        (f.base / 'tasks.md').unlink()
        sources = {}
        report = draft(f.root, ['demo'], {}, sources=sources)
        item = report['changes']['demo']
        self.assertEqual(item['task_files'], ['backend/tasks.md'])
        self.assertEqual(item['remaining'], 1)
        backlog = _backlog(f.base, item, 'Backend', [], __import__('collections').defaultdict(lambda: __import__('collections').defaultdict(set)), sources, {})
        self.assertIn('backend/tasks.md', str(backlog))

    def test_duplicate_epic_is_not_also_reported_as_unambiguous(self):
        from spydell.discovery import draft
        f = self.fixture
        root = f.base / 'tasks.md'
        root.write_text('## Инициатива I — One\n### Эпик E — One\n- [ ] 1.1 First\n')
        self.nested.write_text('## Инициатива I — One\n### Эпик E — One\n### Эпик E — Other\n- [ ] 1.2 Second\n')
        item = draft(f.root, ['demo'], {})['changes']['demo']
        self.assertIn('E', item['conflicts'])
        self.assertNotIn('E', item['epics'])

    def test_archive_rejects_ordered_unfinished_task(self):
        from spydell.constraints import archived
        f = self.fixture
        archive = f.root / 'openspec/changes/archive/2026-01-01-demo'
        archive.parent.mkdir()
        shutil.copytree(f.base, archive)
        shutil.rmtree(f.base)
        (archive / 'tasks.md').write_text('- [x] 1.1 Complete\n')
        (archive / 'backend/tasks.md').write_text('1. [ ] 1.2 Pending\n')
        self.assertFalse(archived(f.root / 'openspec/changes', 'demo'))

    def test_revision_normalizes_ordered_task_markers(self):
        from spydell.readiness import revision
        f = self.fixture
        self.nested.write_text('1. [ ] 1.2 Pending\n')
        first = revision(f.base)
        self.nested.write_text('1. [x] 1.2 Pending\n')
        self.assertEqual(first, revision(f.base))

    def test_hierarchy_reads_tracked_file_without_checkbox(self):
        from spydell.focus import hierarchy
        from spydell.graph import analyze
        f = self.fixture
        (f.base/'tasks.md').write_text('# Tasks\nProject goal: Outcome\nГлавный эпик: E\n')
        self.nested.write_text('## Инициатива I — One\n### Эпик E — Two\nMVP: 1.1\n#### Задача T — Three\n- [ ] 1.1 Deliver. Зависит от — нет.\n')
        (f.base/'acceptance/spec-matrix.md').write_text('| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n| T1 | Case | Q01 | 1.1 |\n')
        tasks=[{'sourcePath':str(self.nested), 'line':5, 'done':False, 'description':'1.1 Deliver. Зависит от — нет.'}]
        graph=analyze(tasks, directory=f.base)
        tree=hierarchy(f.base,tasks,graph,'version',None)
        self.assertEqual(tree['goal'], 'Outcome')
        self.assertEqual(tree['main'], 'E')

    def test_native_checkbox_forms_are_consistent(self):
        from spydell.discovery import _tasks
        from spydell.resource_editor import _tasks as editable_tasks
        from spydell.readiness import revision
        f=self.fixture
        self.nested.write_text('-[ ] 1.1 Pending. Зависит от — нет.\n- [  ] 1.2 Pending. Зависит от 1.1.\n- [~] 1.3 Pending. Зависит от 1.2.\n')
        rows = editable_tasks(self.nested)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(not row['done'] for row in rows))
        self.assertEqual(_tasks(self.nested, list(__import__('spydell.trace', fromlist=['_lines'])._lines(self.nested)))['remaining'], 3)
        first = revision(f.base)
        self.nested.write_text(self.nested.read_text().replace('-[ ]', '-[x]').replace('- [  ]', '- [x ]'))
        self.assertEqual(first, revision(f.base))

    def test_graph_validation_includes_unnumbered_and_single_number(self):
        from spydell.resource_editor import _tasks
        from spydell.graph import analyze
        self.nested.write_text('- [ ] 1.1 Task. Зависит от — нет.\n- [ ] Missing number\n- [ ] 1 Simple. Зависит от — нет.\n')
        tasks = _tasks(self.nested)
        self.assertEqual(len(tasks), 3)
        self.assertTrue(any('нет номера' in issue for issue in analyze(tasks)['issues']))

    def test_revision_preserves_changes_inside_fenced_example(self):
        from spydell.readiness import revision
        f=self.fixture
        self.nested.write_text('```md\n- [ ] Example\n```\n')
        first=revision(f.base)
        self.nested.write_text('```md\n- [~] Example\n```\n')
        self.assertNotEqual(first,revision(f.base))
