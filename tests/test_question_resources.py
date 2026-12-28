import concurrent.futures
import tempfile
import unittest
from pathlib import Path

from spydell.question_resources import record, record_batch
from spydell.state import Project, StateError


def allocate(root, text):
    return record(Project(Path(root)), 'docs/.spydell/work/map.md', text)


class QuestionResourcesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.map = self.root / 'docs/.spydell/work/map.md'
        self.map.parent.mkdir(parents=True)
        self.map.write_text('# Project\n\n## Решения\n| R3_Q54 | Answer №54 |\n\n'
                            '## Открытый фронтир\n№55. Existing. Следующий свободный номер — 56.\n\n'
                            '## История\nАрхив.\n', encoding='utf-8')
        self.project = Project(self.root)
        self.name = 'docs/.spydell/work/map.md'

    def test_write_and_repeat_do_not_renumber(self):
        first = record(self.project, self.name, 'Какой результат ожидается?')
        second = record(self.project, self.name, 'Какой результат ожидается?')
        self.assertEqual((first['number'], first['id']), (56, 'R4_Q56'))
        self.assertTrue(first['created'])
        self.assertFalse(second['created'])
        text = self.map.read_text()
        self.assertEqual(text.count('Какой результат ожидается?'), 1)
        self.assertIn('Следующий свободный номер — 57', text)
        self.assertLess(text.index('### R4_Q56'), text.index('## История'))

    def test_frontier_in_the_skill_template(self):
        guide = Path(__file__).resolve().parents[1] / 'skills/spydell/references/artifacts.md'
        template = guide.read_text().split('```markdown\n', 1)[1].split('```', 1)[0]
        self.map.write_text(template)
        question = 'Какой результат ожидается?'
        record(self.project, self.name, question)
        text = self.map.read_text()
        self.assertIn(question, text.split('## Open frontier')[1].split('## Still undefined')[0])
        self.assertNotIn('## Открытые вопросы', text)

    def test_parallel_writers_get_distinct_numbers(self):
        with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(allocate, str(self.root), f'Вопрос {i}?') for i in range(6)]
            results = [job.result(timeout=30) for job in jobs]
        self.assertEqual(sorted(r['number'] for r in results), list(range(56, 62)))
        self.assertEqual(len({r['id'] for r in results}), 6)
        self.assertIn('Следующий свободный номер — 62', self.map.read_text())

    def test_batch_uses_one_round_and_is_idempotent(self):
        questions = [{'text': 'Какой результат?'}, {'text': 'Какие ограничения?'}]
        first = record_batch(self.project, self.name, questions)
        repeat = record_batch(self.project, self.name, questions)
        self.assertEqual([q['id'] for q in first['questions']], ['R4_Q56', 'R4_Q57'])
        self.assertTrue(all(q['created'] for q in first['questions']))
        self.assertTrue(all(not q['created'] for q in repeat['questions']))
        self.assertEqual(self.map.read_text().count('Какие ограничения?'), 1)
        self.assertIn('Следующий свободный номер — 58', self.map.read_text())

    def test_invalid_batch_does_not_write_any_question(self):
        before = self.map.read_bytes()
        with self.assertRaises(StateError):
            record_batch(self.project, self.name, [{'text': 'Первый?'}, {'text': ''}])
        self.assertEqual(self.map.read_bytes(), before)

    def test_validated_typed_reference_and_rejection_are_atomic(self):
        source = self.root / 'docs/rules.md'
        source.write_text('# Rule\nRequired condition.\n')
        ref = {'label': 'Правило', 'target': 'docs/rules.md#rule', 'type': 'rule'}
        result = record(self.project, self.name, 'Что соблюсти?', [ref])
        self.assertEqual(result['number'], 56)
        self.assertIn('[Правило](<../../rules.md#rule> "spydell:rule")', self.map.read_text())
        before = self.map.read_bytes()
        with self.assertRaises(StateError):
            record(self.project, self.name, 'Другой вопрос?', [dict(ref, target='docs/rules.md#missing')])
        self.assertEqual(self.map.read_bytes(), before)

    def test_conflicting_frontiers_and_unsafe_input_do_not_write(self):
        self.map.write_text(self.map.read_text() + '\n## Открытый фронтир\n')
        before = self.map.read_bytes()
        with self.assertRaises(StateError):
            record(self.project, self.name, 'Вопрос?')
        self.assertEqual(self.map.read_bytes(), before)

    def test_missing_frontier_is_added_when_first_question_is_written(self):
        self.map.write_text('# Project\n\n## История\nРешение №54.\n')
        result = record(self.project, self.name, 'Что нужно?')
        self.assertEqual(result['number'], 55)
        self.assertIn('## Open frontier', self.map.read_text())
        self.assertIn('**Status:** prepared.', self.map.read_text())
        self.assertFalse(record(self.project, self.name, 'Что нужно?')['created'])
        with self.assertRaises(StateError):
            record(self.project, '../outside.md', 'Вопрос?')

    def test_bad_markup_and_broken_marker_are_rejected(self):
        for value in ('Вопрос\n```', 'Вопрос\n~~~', 'Вопрос\n<!--'):
            with self.subTest(value=value), self.assertRaises(StateError):
                record(self.project, self.name, value)
        result = record(self.project, self.name, 'Сохранить?')
        self.map.write_text(self.map.read_text().replace('### ' + result['id'], '### Другое'))
        with self.assertRaises(StateError):
            record(self.project, self.name, 'Сохранить?')

    def test_normalized_path_does_not_create_another_question(self):
        first = record(self.project, self.name, 'Один?')
        again = record(self.project, 'docs/.spydell/work/./map.md', 'Один?')
        self.assertEqual(first['id'], again['id'])
        self.assertFalse(again['created'])

    def test_linked_history_and_comment_in_link_label_are_rejected(self):
        (self.root / 'docs/.spydell/other').symlink_to(self.root / 'missing')
        with self.assertRaises(StateError):
            record(self.project, self.name, 'Вопрос?')
        (self.root / 'docs/.spydell/other').unlink()
        (self.root / 'README.md').write_text('# Readme\n')
        with self.assertRaises(StateError):
            record(self.project, self.name, 'Вопрос?', [{'label':'<!--', 'target':'README.md', 'type':'nav'}])

    def test_history_range_reserves_the_entire_range(self):
        other = self.root / 'docs/.spydell/other/history.md'
        other.parent.mkdir(parents=True)
        other.write_text('Решения R7_Q56–Q61.\n')
        result = record(self.project, self.name, 'Следующий вопрос?')
        self.assertEqual(result['number'], 62)

    def test_qa_numbers_do_not_consume_dialogue_numbers(self):
        other = self.root / 'docs/.spydell/other/history.md'
        other.parent.mkdir(parents=True)
        other.write_text('Проверки QA: Q56–Q61 и Q74. dev12.Q55 — 1 806 токенов.\n')
        self.assertEqual(record(self.project, self.name, 'Следующий вопрос?')['number'], 56)

    def test_external_link_is_written_but_not_reported_verified(self):
        ref = {'label': 'Источник', 'target': 'https://example.org/page#section', 'type': 'req'}
        result = record(self.project, self.name, 'Что требуется?', [ref])
        self.assertTrue(result['created'])
        self.assertFalse(result['complete'])
        self.assertTrue(result['issues'])
        self.assertIn('"spydell:req"', self.map.read_text())
        repeat = record(self.project, self.name, 'Что требуется?', [ref])
        self.assertFalse(repeat['created'])
        self.assertEqual(result['id'], repeat['id'])


if __name__ == '__main__':
    unittest.main()
