import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from spydell.core import Reader
from spydell.identities import compare, export
from spydell.initialize import initialize
from spydell.question_resources import record
from spydell.state import Project, StateError


@unittest.skipUnless(shutil.which('git'), 'Requires Git')
class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.left = self.root / 'left'
        self.left.mkdir()
        subprocess.run(['git', 'init', '-q'], cwd=self.left, check=True)
        subprocess.run(['git', '-c', 'maintenance.auto=false', '-c', 'gc.auto=0', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        'commit', '-q', '--allow-empty', '-m', 'base'], cwd=self.left, check=True)
        self.right = self.root / 'right'
        subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(self.left), str(self.right)], check=True)

    def generate_question(self, root, text):
        project = Project(root)
        data = initialize(project)
        return record(project, data['maps'][0], text)

    def test_conflicting_questions_in_independent_checkouts_are_detected(self):
        a = self.generate_question(self.left, 'First?')
        b = self.generate_question(self.right, 'Second?')
        self.assertEqual((a['number'], b['number']), (1, 1))
        left = Reader(Project(self.left)).call('ids_export', {})
        right = Reader(Project(self.right)).call('ids_export', {})
        self.assertTrue(left['complete'], left['issues'])
        result = Reader(Project(self.left)).call('ids_compare', {'left': left, 'right': right})
        self.assertTrue(result['complete'])
        self.assertFalse(result['safe_to_merge'])
        self.assertEqual([(x['namespace'], x['id']) for x in result['conflicts']], [('question', '1')])

    def test_identical_event_is_not_a_collision_and_not_approval(self):
        self.generate_question(self.left, 'Same?')
        manifest = export(Project(self.left))
        result = compare(manifest, manifest)
        self.assertTrue(result['complete'])
        self.assertEqual(result['conflicts'], [])
        self.assertIsNone(result['safe_to_merge'])

    def test_unrelated_or_incomplete_histories_are_not_confirmed(self):
        manifest = export(Project(self.left))
        other = {**manifest, 'lineage': ['a' * 40]}
        result = compare(manifest, other)
        self.assertFalse(result['complete'])
        self.assertIsNone(result['safe_to_merge'])
        incomplete = {**manifest, 'complete': False}
        self.assertFalse(compare(manifest, incomplete)['complete'])
        other_path = {**manifest, 'project_path': 'another-project'}
        self.assertFalse(compare(manifest, other_path)['complete'])
        no_path = {**manifest, 'project_path': None}
        self.assertFalse(compare(no_path, no_path)['complete'])
        with self.assertRaises(StateError):
            compare(manifest, {'format': 'bad', 'records': []})

    def test_broken_marker_is_reported_instead_of_trusted(self):
        self.generate_question(self.left, 'Original?')
        map_path = next((self.left / 'docs/.spydell').glob('*/map.md'))
        map_path.write_text(map_path.read_text().replace('### R1_Q1', '### R9_Q9'))
        result = export(Project(self.left))
        self.assertFalse(result['complete'])
        self.assertTrue(any('метка вопроса' in issue for issue in result['issues']))

    def test_broken_symlink_is_incomplete(self):
        (self.left / 'docs').mkdir()
        (self.left / 'docs/.spydell').symlink_to(self.left / 'missing')
        self.assertFalse(export(Project(self.left))['complete'])


if __name__ == '__main__':
    unittest.main()
