import unittest
from unittest.mock import patch

from spydell import transaction
from spydell.state import StateError
from tests import test_resource_editor


class ResourceBatchTests(unittest.TestCase):
    def setUp(self):
        fixture = test_resource_editor.ResourceEditorTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.project = fixture.project
        self.root = fixture.root
        self.items = [fixture.obj('task'), fixture.obj('qa')]
        self.paths = [self.root / item['path'] for item in self.items]

    def test_cannot_join_new_text_to_task_number(self):
        for text in ('0 New', 'New'):
            changes = self.updates()
            changes[0]['replacements'] = [{'old': ' Old', 'new': text}]
            with self.assertRaisesRegex(StateError, 'Номер'):
                self.batch(changes)

    def test_write_error_restores_earlier_document_under_lock(self):
        changes = [(item['path'], path.read_bytes(), 'new\n')
                   for item, path in zip(self.items, self.paths)]
        atomic = transaction._atomic

        def fail_second(path, *args):
            if path == self.paths[1]:
                raise PermissionError('second file')
            return atomic(path, *args)

        with transaction.writing(self.root) as folder:
            with patch.object(transaction, '_atomic', fail_second), self.assertRaises(PermissionError):
                transaction.commit_or_rollback(self.root, changes)
            self.assertEqual([path.read_bytes() for path in self.paths], [row[1] for row in changes])
            self.assertFalse((folder / transaction.JOURNAL).exists())

    def batch(self, resources, **kwargs):
        from spydell.resource_batch import run
        return run(self.project, {'change': 'demo', 'resources': resources, **kwargs},
                   apply='expected' in kwargs)

    def test_read_many_preserves_content_and_returns_single_editor_revisions(self):
        from spydell.resource_editor import edit
        result = self.batch(self.items)
        self.assertTrue(result['complete'])
        self.assertEqual(result['changed'], [])
        self.assertEqual(result['diff'], '')
        for item, row in zip(self.items, result['resources'], strict=True):
            self.assertEqual(row, edit(self.project, 'demo', item))
            self.assertIn('Old result', row['content'])
        self.assertFalse((self.root / 'docs/product-map.md').exists())

    def updates(self):
        rows = self.batch(self.items)['resources']
        return [dict(item, mode='update', revision=row['revision'],
                     replacements=[{'old': 'Old result' if i < 2 else 'Follow-up', 'new': 'New result'}])
                for i, (item, row) in enumerate(zip(self.items, rows))]

    def test_preview_and_apply_combine_same_file_without_duplicate_links(self):
        self.items.append(dict(self.items[0], id='1.2'))
        updates = self.updates()
        ref = {'label': 'Source', 'type': 'req', 'target': 'docs/source.md#source'}
        updates[0]['references'] = [ref, ref]
        before = [path.read_bytes() for path in self.paths]
        plan = self.batch(updates)
        self.assertEqual([path.read_bytes() for path in self.paths], before)
        self.assertFalse((self.root / 'docs/product-map.md').exists())
        self.assertEqual(plan['diff'].count('+++ '), 2)
        self.assertEqual(plan['diff'].count('New result'), 3)
        result = self.batch(updates, expected=plan['revision'])
        self.assertTrue(result['complete'])
        self.assertEqual(result['changed'], [item['path'] for item in self.items[:2]])
        self.assertEqual(self.paths[0].read_text().count('[Source]'), 1)
        self.assertEqual(self.paths[0].read_text().count('New result'), 2)
        self.assertIn('New result', self.paths[1].read_text())
        rows = self.batch(self.items)['resources']
        self.assertEqual([r['revision'] for r in rows], [r['revision'] for r in result['resources']])

    def test_last_revision_changed_or_request_altered_rejects_all(self):
        updates = self.updates()
        revision = self.batch(updates)['revision']
        with self.assertRaisesRegex(StateError, 'expected'):
            self.batch([updates[0], dict(updates[1], references=[])], expected=revision)
        qa = self.paths[1]
        qa.write_text(qa.read_text().replace('Ready', 'Edited'))
        before = [path.read_bytes() for path in self.paths]
        with self.assertRaisesRegex(StateError, 'Q01.*revision'):
            self.batch(updates, expected=revision)
        self.assertEqual([path.read_bytes() for path in self.paths], before)
        self.assertFalse((self.root / 'docs/product-map.md').exists())

    def test_bad_field_identifies_record_and_rejects_overlapping_matches(self):
        qa = self.paths[1]
        qa.write_text(qa.read_text().replace('Ready', 'aaa'))
        first, last = self.updates()
        for field, value in [('references', [{}]), ('replacements', [{'old': 'aa', 'new': 'x'}])]:
            with self.subTest(field=field), self.assertRaisesRegex(StateError, f'Q01.*{field}'):
                self.batch([first, dict(last, **{field: value})])
        with self.assertRaisesRegex(StateError, 'Q01.*id'):
            self.batch([last, last])

    def test_graph_uses_all_proposed_dependencies_even_in_one_document(self):
        path = self.paths[0]
        self.items[1] = dict(self.items[0], id='1.2')
        path.write_text(path.read_text().replace('[x]', '[ ]').replace('Зависит от 1.1.', 'Зависит от — нет.'))
        rows = self.batch(self.items)['resources']
        cycle = [dict(item, mode='update', revision=row['revision'], dependencies=[other])
                 for item, row, other in zip(self.items, rows, ['1.2', '1.1'])]
        with self.assertRaisesRegex(StateError, 'dependencies'):
            self.batch(cycle)
        valid = [cycle[0], dict(cycle[1], dependencies=[])]
        self.batch(valid, expected=self.batch(valid)['revision'])
        self.assertIn('1.2.', path.read_text())

    def test_preview_does_not_create_local_files_and_rejects_mixed_modes(self):
        updates = self.updates()
        self.batch(updates)
        self.assertEqual(list((self.root / 'docs/.spydell').iterdir()), [])
        with self.assertRaisesRegex(StateError, 'mode'):
            self.batch([self.items[0], updates[1]])

    def test_apply_refuses_prior_journal_even_with_valid_token(self):
        updates = self.updates()
        plan = self.batch(updates)
        journal = self.root / 'docs/.spydell' / transaction.JOURNAL
        journal.write_text('prior')
        with self.assertRaisesRegex(StateError, 'transaction_recover'):
            self.batch(updates, expected=plan['revision'])
        self.assertEqual(journal.read_text(), 'prior')
