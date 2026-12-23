import tempfile
import unittest
from pathlib import Path

from spydell.scope_context import collect


class ScopeContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.change = self.root / 'openspec/changes/example'
        self.change.mkdir(parents=True)
        (self.root / 'docs').mkdir()
        (self.root / 'docs/product-map.md').write_text(
            'Project goal: Project goal\nProject constraints: Keep API\n', encoding='utf-8')
        self.plan = self.change / 'tasks.md'
        self.plan.write_text('''# Tasks
## Инициатива I — One
Goal: Initiative goal
Constraints: Keep API
### Эпик E — Two
Outcome: Epic outcome
#### Задача T — Three
Goal: Shared goal
- [ ] 1.1 Do it
  - goal: Task goal
  - outcome: Task outcome
- [ ] 1.2 Another item
  - goal: Other item
#### Задача U — Other
Constraints: Wrong branch
- [ ] 1.10 Other
''', encoding='utf-8')

    def test_selected_branch_sources_and_duplicate(self):
        result = collect(self.root, self.change, '1.1')
        self.assertFalse(result['issues'])
        self.assertEqual([x['id'] for x in result['levels']], ['I', 'E', 'T', '1.1'])
        values = {x['text']: x for x in result['items']}
        self.assertNotIn('Wrong branch', values)
        self.assertEqual(values['Keep API']['levels'], ['project', 'initiative'])
        self.assertEqual(len(values['Keep API']['sources']), 2)
        self.assertIn('Task outcome', values)
        self.assertNotIn('Other item', values)
        other = collect(self.root, self.change, '1.2')
        self.assertNotIn('Task goal', str(other['items']))
        self.assertIn('Other item', str(other['items']))

    def test_source_can_be_a_different_file_within_package(self):
        other = self.change / 'team/tasks.md'
        other.parent.mkdir()
        other.write_text(self.plan.read_text().replace('Task goal', 'Other file goal'))
        data = collect(self.root, self.change, '1.1', other)
        self.assertIn('Other file goal', str(data['items']))
        self.assertIn('team/tasks.md', data['levels'][-1]['source'])
        with self.assertRaises(ValueError):
            collect(self.root, self.change, '1.1', self.root / 'docs/product-map.md')

    def test_duplicate_and_empty_fields_are_reported(self):
        self.plan.write_text(self.plan.read_text().replace(
            '  - goal: Task goal', '  - goal: Task goal\n  - goal: Another\n  - outcome:'))
        result = collect(self.root, self.change, '1.1')
        self.assertTrue(any('Повтор goal' in x for x in result['issues']))
        self.assertTrue(any('Пустое поле' in x for x in result['issues']))

    def test_legacy_and_missing_task(self):
        self.plan.write_text('- [ ] 1.1 Legacy\n')
        result = collect(self.root, self.change, '1.1')
        self.assertEqual(result['levels'][0]['id'], '1.1')
        self.assertEqual(result['missing']['initiative'], ['scope'])
        self.assertTrue(collect(self.root, self.change, '1.10')['issues'])

    def test_reference_reads_source_once_and_detects_changes(self):
        source = self.root / 'docs' / 'source.md'
        source.write_text('# Result\nReal outcome\n')
        self.plan.write_text(self.plan.read_text().replace(
            '  - outcome: Task outcome',
            '  - outcome: [Result](../../../docs/source.md#result)'))
        first = collect(self.root, self.change, '1.1')
        item = next(x for x in first['items'] if 'Real outcome' in x['text'])
        self.assertIn('docs/source.md#result', item['sources'])
        source.write_text('# Other\nInserted\n\n# Result\nReal outcome\n')
        moved = collect(self.root, self.change, '1.1')
        self.assertEqual(first, moved)
        source.write_text('# Other\nInserted\n\n# Result\nChanged outcome\n')
        second = collect(self.root, self.change, '1.1')
        self.assertIn('Changed outcome', str(second['items']))
        self.assertNotEqual(first, second)

    def test_unsafe_missing_or_hidden_reference_is_an_issue(self):
        source = self.root / 'docs' / 'source.md'
        source.write_text('```\n# secret\n```\n    # indented-example\n# Heading\n<!-- hidden -->\n# Duplicate\na\n# Duplicate\nb\n')
        original = self.plan.read_text()
        secret = self.root / 'docs' / '.env'
        secret.write_text('# private\nsecret\n')
        hidden = self.plan.read_text().replace('  - outcome: Task outcome', '  - outcome: [private](../../../docs/.env#private)')
        self.plan.write_text(hidden)
        self.assertTrue(collect(self.root, self.change, '1.1')['issues'])
        self.plan.write_text(original)
        for target in ('../../../docs/source.md#secret', '../../../docs/source.md#indented-example', '../../../../etc/passwd#test',
                       '../../../docs/missing.md#test', 'https://example.com/#test',
                       '../../../docs/source.md#L1', '../../../docs/source.md#heading',
                       '../../../docs/source.md#duplicate'):
            with self.subTest(target=target):
                self.plan.write_text(original.replace(
                    '  - outcome: Task outcome', f'  - outcome: [Result]({target})'))
                self.assertTrue(collect(self.root, self.change, '1.1')['issues'])

    def test_shared_reference_reports_each_address_once(self):
        source = self.root / 'docs' / 'source.md'
        source.write_text('# API\nKeep API\n')
        product = self.root / 'docs' / 'product-map.md'
        product.write_text('Project goal: Project goal\n'
                           'Project constraints: [Source](source.md#api)\n')
        self.plan.write_text(self.plan.read_text().replace(
            'Constraints: Keep API',
            'Constraints: [Source](../../../docs/source.md#api)'))
        result = collect(self.root, self.change, '1.1')
        item = next(x for x in result['items'] if 'Keep API' in x['text'])
        self.assertEqual(item['levels'], ['project', 'initiative'])
        self.assertEqual(item['sources'].count('docs/source.md#api'), 1)

    def test_navigation_link_is_not_read_as_a_context_source(self):
        source = self.root / 'docs' / 'source.md'
        source.write_text('# Result\nText\n')
        self.plan.write_text(self.plan.read_text().replace(
            '  - outcome: Task outcome',
            '  - outcome: [Result](../../../docs/source.md#result "spydell:nav")'))
        result = collect(self.root, self.change, '1.1')
        self.assertTrue(any('Навигационную' in issue for issue in result['issues']))
        self.assertNotIn('# Result\nText', str(result['items']))

    def test_link_mixed_with_prose_is_not_reported_as_read(self):
        source = self.root / 'docs' / 'source.md'
        source.write_text('# Result\nText\n')
        self.plan.write_text(self.plan.read_text().replace(
            '  - outcome: Task outcome',
            '  - outcome: См. [Result](../../../docs/source.md#result)'))
        result = collect(self.root, self.change, '1.1')
        self.assertTrue(any('поле целиком' in issue for issue in result['issues']))

    def test_section_link_in_same_file(self):
        plan = '# Shared purpose\nKeep the real outcome.\n\n' + self.plan.read_text().replace(
            '  - outcome: Task outcome', '  - outcome: [Result](#shared-purpose)')
        self.plan.write_text(plan)
        result = collect(self.root, self.change, '1.1')
        self.assertFalse(result['issues'])
        item = next(x for x in result['items'] if 'Keep the real outcome' in x['text'])
        self.assertIn('openspec/changes/example/tasks.md#shared-purpose', item['sources'])

    def test_equal_block_names_in_different_sources_preserve_both_constraints(self):
        docs = self.root / 'docs'
        (docs / 'project.md').write_text('# Limits\nKeep the API.\n')
        (docs / 'task.md').write_text('# Limits\nKeep the data.\n')
        (docs / 'product-map.md').write_text(
            'Project goal: Project goal\n'
            'Project constraints: [Limits](project.md#limits)\n')
        self.plan.write_text(self.plan.read_text().replace(
            '  - outcome: Task outcome',
            '  - outcome: Task outcome\n  - constraints: [Limits](../../../docs/task.md#limits)'))
        result = collect(self.root, self.change, '1.1')
        self.assertFalse(result['issues'])
        constraints = [item for item in result['items'] if item['field'] == 'constraints']
        self.assertIn('Keep the API.', str(constraints))
        self.assertIn('Keep the data.', str(constraints))
        self.assertEqual(len(constraints), 3)  # project, initiative and task

    def test_whitespace_normalization_does_not_remove_distinct_constraints(self):
        product = self.root / 'docs' / 'product-map.md'
        product.write_text('Project goal: Project goal\nProject constraints: Keep  API\n')
        self.plan.write_text(self.plan.read_text().replace(
            '  - outcome: Task outcome', '  - outcome: Task outcome\n  - constraints: Keep API'))
        result = collect(self.root, self.change, '1.1')
        self.assertFalse(result['issues'])
        texts = [item['text'] for item in result['items'] if item['field'] == 'constraints']
        self.assertIn('Keep  API', texts)
        self.assertIn('Keep API', texts)


if __name__ == '__main__':
    unittest.main()
