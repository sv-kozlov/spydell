import concurrent.futures
import tempfile
import unittest
from pathlib import Path

from spydell import links, trace
from spydell.core import Reader
from spydell.resource_writer import write
from spydell.scope_context import _value
from spydell.state import Project, StateError


def allocate(root, name):
    p = Project(Path(root))
    return write(p, 'demo', {'kind': 'task', 'path': 'openspec/changes/demo/tasks.md',
                             'section': '1. Group', 'text': name})


class ResourceWriterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'docs/.spydell').mkdir(parents=True)
        self.base = self.root / 'openspec/changes/demo'
        (self.base / 'specs/core').mkdir(parents=True)
        (self.base / 'acceptance').mkdir()
        (self.base / 'tasks.md').write_text('# Tasks\n\n## 1. Group\n- [x] 1.1 First. Зависит от — нет.\n\n## 2. Other\n- [ ] 2.1 Second. Зависит от 1.1.\n')
        (self.base / 'specs/core/spec.md').write_text('# Spec\n\n## ADDED Requirements\n\n### Requirement: T1 Previous\nText MUST work.\n\n#### Scenario: Earlier\n- **WHEN** a\n- **THEN** b\n')
        (self.base / 'acceptance/qa-plan.md').write_text('# QA\n\n## Cases\n\n| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n| Q01 | R | P | A | E | O | Earlier | Agent |\n')
        (self.base / 'history.md').write_text('Ранее использованы 1.7, T9 и Q12.\n')
        self.project = Project(self.root)
        self.base_name = 'openspec/changes/demo/'

    def test_assignment_resource(self):
        request = dict(kind="task", path="openspec/changes/demo/tasks.md", section="1. Group",
                       text="Review", profiles=["user", "system"],
                       required_skills={"verify": ["spydell-qa"]})
        project = Project(self.root)
        for bad in (dict(profiles=["other"]), dict(required_skills={"verify": ["../path"]}),
                    dict(required_skills={"unknown": ["spydell-qa"]})):
            with self.assertRaises(ValueError):
                write(project, "demo", request | bad)
        self.assertTrue(write(project, "demo", request)["created"])
        self.assertFalse(write(project, "demo", request)["created"])
        self.assertEqual((self.base / "tasks.md").read_text().count(
            "[profiles: user, system] [required-skills.verify: spydell-qa]"), 1)

    def test_legacy_markers_on_new_task_are_written_in_english(self):
        item = self.obj('task') | {
            'text': 'Produce. Области: [api] [профили: user] [обязательные-навыки.verify: spydell-qa]',
            'dependencies': [],
        }
        original = (self.base / 'tasks.md').read_text()
        result = write(self.project, 'demo', item)
        self.assertTrue(result['created'])
        self.assertFalse(write(self.project, 'demo', item)['created'])
        updated = (self.base / 'tasks.md').read_text()
        self.assertIn('Produce. Areas: [api] [profiles: user] [required-skills.verify: spydell-qa] Depends on none.', updated)
        self.assertIn(original.splitlines()[3], updated)
        for marker in ('Depends on 1.1.', 'Зависит от 1.1.', 'Depends on none.', 'Areas: [api] Области: [user]'):
            with self.assertRaises(StateError):
                write(self.project, 'demo', dict(item, text='Reject. ' + marker))

    def test_prose_inside_basis_gets_a_quoting_hint_without_losing_dependencies(self):
        import json
        prefix = "Produce. Execution: light/low; Parallel: none; Basis: "
        for reason in ("разрешение доступа зависит от проверенной выдачи",
                       "review depends on approval", "зависит от авторизации",
                       "Первый этап. Зависит от внешнего сервиса"):
            item = self.obj('task')
            before = (self.base / "tasks.md").read_bytes()
            with self.assertRaisesRegex(StateError, "Basis.*кавыч"):
                write(self.project, "demo", dict(item, text=prefix + reason + "."))
            self.assertEqual((self.base / "tasks.md").read_bytes(), before)
            quoted = json.dumps(reason, ensure_ascii=False)
            write(self.project, "demo", dict(item, text=prefix + quoted + "."))
            self.assertIn(quoted + ". Depends on 1.1.", (self.base / "tasks.md").read_text())
        with self.assertRaisesRegex(StateError, "dependencies"):
            write(self.project, "demo", dict(item, text=prefix + 'safe. Depends on 1.1.'))

    def test_quoted_basis_keeps_prose_separate_from_dependencies(self):
        item = self.obj('task') | {
            'text': 'Produce. Execution: light/low; Parallel: none; Basis: "проверка зависит от 1.1".',
        }
        result = write(self.project, 'demo', item)
        self.assertTrue(result['created'])
        data = (self.base / 'tasks.md').read_text()
        self.assertIn('Basis: "проверка зависит от 1.1". Depends on 1.1.', data)

    def test_writer_delimits_blockers_before_adding_dependencies(self):
        item = self.obj('task') | {'text': 'Produce. blocked-by: нет'}
        write(self.project, 'demo', item)
        self.assertIn('Produce. blocked-by: none; Depends on 1.1.', (self.base / 'tasks.md').read_text())

    def test_basis_without_final_punctuation_writes_a_valid_graph(self):
        from spydell import graph
        from spydell.resource_editor import _tasks

        for basis, profiles in (("простая проверка", None),
                                ('"проверка зависит от 1.1"', None),
                                ("обычная причина", ["user"]),
                                ('"другая причина"', ["system"])):
            with self.subTest(basis=basis, profiles=profiles):
                item = self.obj('task') | {
                    'text': f'Produce. Execution: light/low; Parallel: none; Basis: {basis}',
                }
                if profiles:
                    item['profiles'] = profiles
                self.assertTrue(write(self.project, 'demo', item)['created'])
                data = (self.base / 'tasks.md').read_text()
                self.assertIn(f'Basis: {basis}.', data)
                result = graph.analyze(_tasks(self.base / 'tasks.md'), directory=self.base)
                self.assertEqual(result['issues'], [])

    def test_quoted_basis_cannot_supply_a_hidden_assignment_marker(self):
        item = self.obj('task') | {
            'text': 'Produce. Execution: light/low; Parallel: none; Basis: "[profiles: contract]".',
        }
        path = self.base / 'tasks.md'
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            write(self.project, 'demo', item)
        self.assertEqual(path.read_bytes(), before)

    def test_invalid_dependency_creates_no_maps(self):
        item = dict(self.obj('task'), dependencies=['99.9'])
        reader = Reader(self.project)
        for method, params in [
            ('execute', dict(operation='resource', resource=item)),
            ('bundle_create', dict(resources=[item], matrix=[])),
        ]:
            with self.subTest(method=method):
                before = {p: p.read_bytes() for p in self.root.rglob('*.md')}
                with self.assertRaises(StateError):
                    reader.call(method, dict(change='demo', **params))
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*.md')})

    def obj(self, kind):
        if kind == 'task':
            return {'kind': kind, 'path': self.base_name + 'tasks.md', 'section': '1. Group',
                    'text': 'Produce a result.', 'dependencies': ['1.1']}
        if kind == 'requirement':
            return {'kind': kind, 'path': self.base_name + 'specs/core/spec.md', 'section': 'ADDED Requirements',
                    'title': 'New result', 'text': 'The system MUST produce a result.',
                    'scenario': {'title': 'New scenario', 'when': 'requested', 'then': 'result exists'}}
        return {'kind': kind, 'path': self.base_name + 'acceptance/qa-plan.md', 'section': 'Cases',
                'case': {'role': 'Tester', 'preconditions': 'Ready', 'actions': 'Run', 'expected': 'Saved',
                         'observed': 'Read it', 'scenario': 'Earlier', 'executor': 'Agent'}}

    def test_creation_retry_history_and_addresses(self):
        expected = {'task': '1.8', 'requirement': 'T10', 'qa': 'Q13'}
        for kind in expected:
            with self.subTest(kind=kind):
                item = self.obj(kind)
                first = Reader(self.project).call('execute', {'operation': 'resource', 'change': 'demo', 'resource': item})
                again = write(self.project, 'demo', item)
                self.assertEqual(first['id'], expected[kind])
                self.assertTrue(first['created'])
                self.assertFalse(again['created'])
                path = self.root / first['path']
                doc = path.read_text()
                resolved = links.address(first['path'], doc, list(links.parse(first['path'], doc)), first['link'].split('#')[1])
                self.assertTrue(resolved)
                self.assertIn(first['id'], resolved[0].text)

    def test_typed_link_points_to_new_resource(self):
        req = write(self.project, 'demo', self.obj('requirement'))
        item = self.obj('task')
        item['references'] = [{'label': 'Requirement', 'target': req['link'], 'type': 'req'}]
        task = write(self.project, 'demo', item)
        text = (self.root / task['path']).read_text()
        self.assertIn('"spydell:req"', text)
        self.assertIn('#requirement-t10', text)
        value, sources = _value(self.root, self.base_name + 'tasks.md:1',
                                '[source](specs/core/spec.md#requirement-t10 "spydell:req")')
        self.assertIn('Requirement: T10', value)
        self.assertRegex(value, r'Scenario: SC-[0-9a-f]{16} New scenario')
        self.assertTrue(sources[0].endswith('#requirement-t10'))

    def test_parallel_tasks_are_distinct(self):
        with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(allocate, [str(self.root)] * 4, ['First', 'Second', 'Third', 'Fourth']))
        self.assertEqual(sorted(r['id'] for r in results), ['1.10', '1.11', '1.8', '1.9'])
        self.assertTrue((self.root / 'docs/product-map.md').is_file())
        self.assertEqual(len(list((self.root / 'docs/.spydell').glob('*/map.md'))), 1)

    def test_existing_lock_folder_without_map_is_initialized(self):
        result = write(self.project, 'demo', self.obj('task'))
        self.assertIn('initialization', result)
        self.assertEqual(len(result['initialization']['maps']), 1)

    def test_symlinked_map_does_not_count_as_initialized(self):
        foreign = self.root / 'foreign'
        foreign.mkdir()
        (foreign / 'map.md').write_text('# Foreign\n')
        (self.root / 'docs/product-map.md').write_text('# Product\n')
        (self.root / 'docs/.spydell/linked').symlink_to(foreign, target_is_directory=True)
        before = (self.base / 'tasks.md').read_bytes()
        with self.assertRaises(StateError):
            write(self.project, 'demo', self.obj('task'))
        self.assertEqual((self.base / 'tasks.md').read_bytes(), before)

    def test_new_project_initializes_indexes_before_first_resource(self):
        (self.root / 'docs/.spydell').rmdir()
        (self.root / 'docs').rmdir()
        result = write(self.project, 'demo', self.obj('task'))
        self.assertEqual(result['id'], '1.8')
        self.assertTrue((self.root / 'docs/.spydell/.resources.lock').is_file())
        self.assertIn('docs/product-map.md', result['initialization']['created'])
        self.assertEqual(len(result['initialization']['maps']), 1)
        self.assertEqual(result['initialization']['goal']['status'], 'missing')

    def test_bad_dependency_and_invalid_link_do_not_write(self):
        before = (self.base / 'tasks.md').read_bytes()
        item = self.obj('task')
        item['dependencies'] = ['1.99']
        with self.assertRaises(StateError):
            write(self.project, 'demo', item)
        item['dependencies'] = []
        item['references'] = [{'label': 'Missing', 'target': self.base_name + 'tasks.md#missing', 'type': 'req'}]
        with self.assertRaises(StateError):
            write(self.project, 'demo', item)
        self.assertEqual(before, (self.base / 'tasks.md').read_bytes())

    def test_empty_qa_table_and_existing_parser(self):
        p = self.base / 'acceptance/qa-plan.md'
        p.write_text(p.read_text().replace('| Q01 | R | P | A | E | O | Earlier | Agent |\n', ''))
        item = write(self.project, 'demo', self.obj('qa'))
        issues = []
        rows = list(trace._rows(p, issues))
        self.assertEqual(rows[0][1]['id'], item['id'])
        self.assertFalse(issues)

    def test_deleted_anchor_cannot_be_reported_as_successful_retry(self):
        item = self.obj('task')
        result = write(self.project, 'demo', item)
        p = self.root / result['path']
        p.write_text(p.read_text().replace('<a id="task-1-8"></a>', ''))
        with self.assertRaises(StateError):
            write(self.project, 'demo', item)

    def test_examples_are_not_live_anchors(self):
        text = '```html\n<a id="task-1-8"></a>\n```\n<!-- <a id="task-1-8"></a> -->\n'
        self.assertEqual(links.explicit_anchor_lines(text, 'task-1-8'), [])
        self.assertEqual(links.address('example.md', text, list(links.parse('example.md', text)), 'task-1-8'), [])


if __name__ == '__main__':
    unittest.main()
