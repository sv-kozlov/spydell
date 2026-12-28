import concurrent.futures
import tempfile
import unittest
from pathlib import Path

from spydell import links
from spydell.core import Reader
from spydell.resource_editor import edit
from spydell.resource_writer import write
from spydell.state import Project, StateError


def concurrent_edit(root, request):
    try:
        return edit(Project(Path(root)), 'demo', request)['changed']
    except StateError:
        return False


class ResourceEditorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'docs/.spydell').mkdir(parents=True)
        self.base = self.root / 'openspec/changes/demo'
        (self.base / 'specs/core').mkdir(parents=True)
        (self.base / 'acceptance').mkdir()
        (self.base / 'tasks.md').write_text('# Tasks\n\n## 1. Group\n- [x] 1.1 Old result. Зависит от — нет. [source](specs/core/spec.md#requirement-t1-original "spydell:req")\n- [ ] 1.2 Follow-up. Зависит от 1.1.\n')
        (self.base / 'specs/core/spec.md').write_text('# Spec\n\n## ADDED Requirements\n\n### Requirement: T1 Original\nThe system MUST produce the old result.\n\n#### Scenario: Earlier\n- **WHEN** requested\n- **THEN** old result exists\n')
        (self.base / 'acceptance/qa-plan.md').write_text('# QA\n\n## Cases\n\n| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n| Q01 | Tester | Ready | Run | Old result | Observe | Earlier | Agent |\n')
        (self.root / 'docs/source.md').write_text('# Source\nA source.\n')
        self.project = Project(self.root)
        self.prefix = 'openspec/changes/demo/'

    def obj(self, kind, mode='read'):
        names = {'task': ('tasks.md', '1.1'), 'requirement': ('specs/core/spec.md', 'T1'),
                 'qa': ('acceptance/qa-plan.md', 'Q01')}
        name, code = names[kind]
        return {'kind': kind, 'path': self.prefix + name, 'id': code, 'mode': mode}

    def update(self, obj, old, new):
        before = Reader(self.project).call('execute', {'operation': 'resource_edit', 'change': 'demo', 'resource': obj})
        updated = {**obj, 'mode': 'update', 'revision': before['revision'],
                   'replacements': [{'old': old, 'new': new}],
                   'references': [{'label': 'Source', 'target': 'docs/source.md#source', 'type': 'req'}]}
        return before, edit(self.project, 'demo', updated), updated

    def test_read_does_not_initialize_and_recovery_blocks_init(self):
        reader = Reader(self.project)
        item = self.obj('task')
        row = edit(self.project, 'demo', item)
        self.assertNotIn('initialization', row)
        self.assertFalse((self.root / 'docs/product-map.md').exists())
        journal = self.root / 'docs/.spydell/.transaction.json'
        journal.write_text('{}')
        with self.assertRaisesRegex(StateError, 'transaction_recover'):
            reader.call('init', {})
        with self.assertRaisesRegex(StateError, 'transaction_recover'):
            edit(self.project, 'demo', dict(item, mode='update', revision=row['revision'],
                                           replacements=[{'old': 'Old', 'new': 'New'}]))
        self.assertFalse((self.root / 'docs/product-map.md').exists())
        self.assertFalse(list(journal.parent.glob('*/map.md')))
        self.assertEqual(journal.read_text(), '{}')

    def test_edit_legacy_records_preserves_identifiers_and_links(self):
        for kind, old, new in [('task', 'Old result', 'Updated result'),
                               ('requirement', 'old result exists', 'updated result exists'),
                               ('qa', 'Old result', 'Updated result')]:
            with self.subTest(kind=kind):
                item = self.obj(kind)
                original, result, _ = self.update(item, old, new)
                self.assertEqual(result['id'], item['id'])
                self.assertNotEqual(original['revision'], result['revision'])
                path = self.root / item['path']
                data = path.read_text()
                self.assertIn(new, data)
                self.assertIn('"spydell:req"', data)
                found = links.address(item['path'], data, list(links.parse(item['path'], data)), result['link'].split('#')[1])
                self.assertTrue(found)
                self.assertIn(item['id'], found[0].text)
                if kind == 'task':
                    self.assertIn('- [x] 1.1', data)
                    self.assertIn('[source](specs/core/spec.md#requirement-t1-original "spydell:req")', data)
                if kind == 'requirement':
                    old_ref = links.address(item['path'], data, list(links.parse(item['path'], data)), 'requirement-t1-original')
                    self.assertTrue(old_ref)
                    self.assertIn('#### Scenario: Earlier', data)

    def test_conflict_prevents_overwrite_and_unrelated_change_is_preserved(self):
        item = self.obj('task')
        read = edit(self.project, 'demo', item)
        p = self.root / item['path']
        p.write_text(p.read_text().replace('Old result', 'Concurrent change'))
        changed = p.read_bytes()
        command = {**item, 'mode': 'update', 'revision': read['revision'],
                   'replacements': [{'old': 'Old result', 'new': 'New result'}]}
        with self.assertRaises(StateError):
            edit(self.project, 'demo', command)
        self.assertEqual(p.read_bytes(), changed)
        self.assertFalse((self.root / 'docs/product-map.md').exists())
        self.assertFalse(list((self.root / 'docs/.spydell').glob('*/map.md')))
        read = edit(self.project, 'demo', item)
        p.write_text(p.read_text().replace('Follow-up', 'Concurrent unrelated change'))
        command.update(revision=read['revision'], replacements=[{'old':'Concurrent change', 'new':'New result'}])
        edit(self.project, 'demo', command)
        self.assertIn('Concurrent unrelated change', p.read_text())

    def test_existing_link_is_not_duplicated_and_revision_retry_conflicts(self):
        item = self.obj('task')
        _, result, command = self.update(item, 'Old result', 'Updated result')
        with self.assertRaises(StateError):
            edit(self.project, 'demo', command)
        read = edit(self.project, 'demo', item)
        command = {**item, 'mode': 'update', 'revision': read['revision'], 'references': command['references']}
        result = edit(self.project, 'demo', command)
        self.assertFalse(result['changed'])
        self.assertEqual((self.root / item['path']).read_text().count('[Source]'), 1)

    def test_invalid_edits_and_dependency_cycles_are_atomic(self):
        item = self.obj('task')
        read = edit(self.project, 'demo', item)
        p = self.root / item['path']
        before = p.read_bytes()
        base = {**item, 'mode': 'update', 'revision': read['revision']}
        for patch in [{'dependencies': ['1.2']}, {'replacements': [{'old':'1.1', 'new':'1.3'}]},
                      {'references':[{'label':'x','target':'docs/source.md#missing','type':'req'}]}]:
            with self.subTest(patch=patch), self.assertRaises(StateError):
                edit(self.project, 'demo', {**base, **patch})
            self.assertEqual(p.read_bytes(), before)

    def test_valid_dependency_change_preserves_status_and_number(self):
        item = {**self.obj('task'), 'id': '1.2'}
        before = edit(self.project, 'demo', item)
        result = edit(self.project, 'demo', {**item, 'mode': 'update', 'revision': before['revision'], 'dependencies': []})
        self.assertEqual(result['id'], '1.2')
        self.assertIn('1.2 <a id="task-1-2"></a> Follow-up. Depends on none.',
                      (self.root / item['path']).read_text())

    def test_dependency_edit_keeps_quoted_basis_unchanged(self):
        path = self.base / 'tasks.md'
        path.write_text(path.read_text().replace(
            'Follow-up. Зависит от 1.1.',
            'Follow-up. Execution: light/low; Parallel: none; '
            'Basis: "проверка зависит от 1.1. Затем продолжить". Зависит от 1.1.'))
        item = {**self.obj('task'), 'id': '1.2'}
        before = edit(self.project, 'demo', item)
        result = edit(self.project, 'demo', {
            **item, 'mode': 'update', 'revision': before['revision'], 'dependencies': []})
        self.assertTrue(result['changed'])
        self.assertIn('Basis: "проверка зависит от 1.1. Затем продолжить". Depends on none.', path.read_text())

    def test_dependency_edit_keeps_offsets_and_rejects_text_injection(self):
        path = self.base / "tasks.md"
        prefix = ('[профили: user] [обязательные-навыки.verify: spydell-qa] '
                  'Execution: light/low; Parallel: none; Basis: "Depends on 9.9.".')
        path.write_text(path.read_text().replace('Follow-up. Зависит от 1.1.',
                                                 f'Follow-up. {prefix} Зависит   от —   нет. Tail.'))
        item = {**self.obj("task"), "id": "1.2"}
        before = edit(self.project, "demo", item)
        patch = dict(item, mode="update", revision=before["revision"])
        original = path.read_bytes()
        for old, new in (("нет", "1.1"), ("Follow-up", "Extra. Depends on 1.1")):
            with self.assertRaises(StateError):
                edit(self.project, "demo", dict(patch, replacements=[dict(old=old, new=new)]))
            self.assertEqual(path.read_bytes(), original)
        result = edit(self.project, "demo", dict(patch, dependencies=["1.1"]))
        self.assertTrue(result["changed"])
        self.assertIn(f"{prefix} Depends on 1.1. Tail.", path.read_text())
        self.assertFalse(edit(self.project, "demo", dict(
            patch, revision=result["revision"], dependencies=["1.1"]))["changed"])

    def test_simultaneous_updates_of_same_revision_do_not_overwrite(self):
        item = self.obj('task')
        read = edit(self.project, 'demo', item)
        commands = [{**item, 'mode': 'update', 'revision': read['revision'],
                     'replacements': [{'old': 'Old result', 'new': value}]}
                    for value in ('First result', 'Second result')]
        with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(concurrent_edit, [str(self.root)] * 2, commands))
        self.assertEqual(sorted(results), [False, True])

    def test_created_requirement_remains_idempotent_after_edit(self):
        item = {'kind':'requirement', 'path':self.prefix+'specs/core/spec.md', 'section':'ADDED Requirements',
                'title':'New', 'text':'System MUST work.', 'scenario':{'title':'New test','when':'ready','then':'works'}}
        created = write(self.project, 'demo', item)
        request = {'kind':'requirement','path':item['path'],'id':created['id'],'mode':'read'}
        read = edit(self.project,'demo',request)
        result = edit(self.project,'demo',{**request,'mode':'update','revision':read['revision'],
                                          'replacements':[{'old':'works','new':'still works'}]})
        self.assertEqual(created['link'], result['link'])
        self.assertFalse(write(self.project,'demo',item)['created'])

    def test_requirement_title_and_existing_links_cannot_be_overwritten(self):
        for kind, old in [('requirement', 'Original'), ('requirement', 'Scenario: Earlier'),
                          ('requirement', 'WHEN'), ('task', 'source')]:
            item = self.obj(kind)
            before = edit(self.project,'demo',item)
            with self.assertRaises(StateError):
                edit(self.project,'demo',{**item,'mode':'update','revision':before['revision'],
                                          'replacements':[{'old':old,'new':'Changed'}]})

    def test_plain_text_replacement_cannot_create_a_new_heading(self):
        item = self.obj('requirement')
        before = edit(self.project, 'demo', item)
        path = self.root / item['path']
        original = path.read_bytes()
        with self.assertRaises(StateError):
            edit(self.project, 'demo', {**item, 'mode': 'update', 'revision': before['revision'],
                'replacements': [{'old': 'The system MUST produce the old result.', 'new': '## New section'}]})
        self.assertEqual(path.read_bytes(), original)

    def test_existing_bullet_and_ordered_checkboxes_are_addressable(self):
        path = self.base / 'tasks.md'
        for marker in ('+', '1.'):
            path.write_text(f'# Tasks\n\n## 1. Group\n{marker} [ ] 1.1 Old result. Зависит от — нет.\n')
            item = self.obj('task')
            before = edit(self.project, 'demo', item)
            result = edit(self.project, 'demo', {**item, 'mode': 'update', 'revision': before['revision'],
                'replacements': [{'old': 'Old result', 'new': 'New result'}]})
            doc = path.read_text()
            self.assertTrue(links.address(item['path'], doc, list(links.parse(item['path'], doc)), result['link'].split('#')[1]))
            self.assertIn(f'{marker} [ ] 1.1 ', doc)

    def test_existing_identifier_keeps_its_original_spelling(self):
        path = self.base / 'specs/core/spec.md'
        path.write_text(path.read_text().replace('Requirement: T1 Original', 'Requirement: t1 Original'))
        item = self.obj('requirement')
        read = edit(self.project, 'demo', item)
        result = edit(self.project, 'demo', {**item, 'mode': 'update', 'revision': read['revision'],
            'replacements': [{'old': 'old result exists', 'new': 'result exists'}]})
        self.assertEqual((read['id'], result['id']), ('t1', 't1'))
        self.assertIn('Requirement: t1 Original', path.read_text())

    def test_existing_unnumbered_requirement_keeps_its_name_and_link(self):
        path = self.base / 'specs/core/spec.md'
        path.write_text(path.read_text().replace('Requirement: T1 Original', 'Requirement: Export works'))
        item = {**self.obj('requirement'), 'id': 'Export works'}
        read = edit(self.project, 'demo', item)
        self.assertTrue(read['link'].endswith('#requirement-export-works'))
        result = edit(self.project, 'demo', {**item, 'mode': 'update', 'revision': read['revision'],
            'replacements': [{'old': 'old result exists', 'new': 'result exists'}]})
        self.assertEqual(result['id'], 'Export works')
        self.assertEqual(result['link'], read['link'])
        self.assertIn('Requirement: Export works', path.read_text())

    def test_requirement_whose_heading_is_only_its_code_uses_existing_anchor(self):
        path = self.base / 'specs/core/spec.md'
        path.write_text(path.read_text().replace('Requirement: T1 Original', 'Requirement: T1'))
        item = self.obj('requirement')
        read = edit(self.project, 'demo', item)
        result = edit(self.project, 'demo', {**item, 'mode':'update', 'revision':read['revision'],
            'replacements':[{'old':'old result exists', 'new':'result exists'}]})
        self.assertEqual(result['link'], read['link'])
        self.assertTrue(result['link'].endswith('#requirement-t1'))

    def test_incomplete_legacy_heading_does_not_crash_lookup(self):
        path = self.base / 'specs/core/spec.md'
        path.write_text(path.read_text().replace('## ADDED Requirements\n',
                                                 '## ADDED Requirements\n\n### Requirement: ###\n'))
        self.assertEqual(edit(self.project, 'demo', self.obj('requirement'))['id'], 'T1')


if __name__ == '__main__':
    unittest.main()
