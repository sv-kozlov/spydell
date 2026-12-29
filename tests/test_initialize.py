import concurrent.futures
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from spydell.core import Reader
from spydell.cli import format_init
from spydell.initialize import initialize
from spydell.question_resources import record
from spydell.state import Project, StateError
from skills.spydell.scripts.check import check_map


def init_process(root):
    return initialize(Project(Path(root)))


class InitializationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'README.md').write_text('# Human project\n\nThe desired goal has not been agreed.\n')
        (self.root / 'AGENTS.md').write_text('# Project rules\nWork carefully.\n')
        proposal = self.root / 'openspec/changes/first/proposal.md'
        proposal.parent.mkdir(parents=True)
        proposal.write_text('# Existing proposal\n')
        self.project = Project(self.root)

    def test_initialization_uses_sources_without_fabricating_goal_and_is_repeatable(self):
        result = Reader(self.project).call('init', {})
        self.assertEqual(result['project_name'], 'Human project')
        self.assertEqual(result['goal']['status'], 'missing')
        self.assertEqual(result['confirmation'], 'unknown')
        self.assertEqual(len(result['created']), 2)
        human = format_init(result)
        self.assertIn('Project: Human project', human)
        self.assertIn('Goal: missing', human)
        product = self.root / result['product_map']
        map_path = self.root / result['maps'][0]
        self.assertTrue(product.is_file())
        self.assertIn('README.md', product.read_text())
        self.assertNotIn('Project goal:', product.read_text())
        self.assertIn('proposal.md', map_path.read_text())
        issues = []
        check_map(map_path, issues)
        self.assertEqual(issues, [])
        before = {p: p.read_bytes() for p in (product, map_path)}
        again = initialize(self.project)
        self.assertEqual(again['created'], [])
        self.assertEqual(again['maps'], result['maps'])
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        question = record(self.project, result['maps'][0], 'Какой ожидается результат?')
        self.assertEqual(question['id'], 'R1_Q1')

    def test_existing_goal_and_map_are_reused_without_copying(self):
        docs = self.root / 'docs'
        docs.mkdir()
        product = docs / 'product-map.md'
        product.write_text('# Source\nProject goal: Keep one canonical result.\n')
        existing = docs / '.spydell/existing/map.md'
        existing.parent.mkdir(parents=True)
        existing.write_text('# Existing map\n')
        before = product.read_bytes(), existing.read_bytes()
        result = initialize(self.project)
        self.assertEqual(result['created'], [])
        self.assertEqual(result['goal']['status'], 'declared')
        self.assertEqual(result['maps'], ['docs/.spydell/existing/map.md'])
        self.assertEqual(before, (product.read_bytes(), existing.read_bytes()))

    def test_existing_goal_is_linked_without_claiming_confirmation(self):
        (self.root / 'docs').mkdir()
        product = self.root / 'docs/product-map.md'
        product.write_text('Project goal: Keep one canonical result.\n')
        original = product.read_bytes()
        result = initialize(self.project)
        self.assertEqual(product.read_bytes(), original)
        self.assertEqual(result['confirmation'], 'unknown')
        text = (self.root / result['maps'][0]).read_text()
        self.assertIn('Human confirmation has not been verified', text)
        self.assertNotIn('Keep one canonical result', text)

    def test_existing_empty_map_is_reported_without_replacing(self):
        path = self.root / 'docs/.spydell/existing/map.md'
        path.parent.mkdir(parents=True)
        path.write_text('')
        result = initialize(self.project)
        self.assertEqual(path.read_text(), '')
        self.assertFalse(result['complete'])
        self.assertTrue(any('карта пуста' in issue for issue in result['issues']))

    def test_conflicting_goals_and_legacy_locations_are_explicit(self):
        (self.root / 'docs').mkdir()
        (self.root / 'docs/product-map.md').write_text('Project goal: A\n')
        (self.root / 'docs/PROGRESS.md').write_text('Project goal: B\n')
        result = initialize(self.project)
        self.assertEqual(result['goal']['status'], 'conflict')
        self.assertFalse(result['complete'])
        self.assertTrue(result['issues'])
        other = self.root / 'other'
        (other / 'doc/.spydell/old').mkdir(parents=True)
        (other / 'doc/.spydell/old/map.md').write_text('# Existing')
        with self.assertRaises(StateError):
            initialize(Project(other))
        self.assertFalse((other / 'docs').exists())

    def test_project_source_directory_named_spydell_is_not_legacy(self):
        (self.root / 'spydell').mkdir()
        (self.root / 'spydell/__init__.py').write_text('')
        self.assertTrue(initialize(self.project)['maps'])

    def test_parallel_initialization_does_not_duplicate_maps(self):
        with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(init_process, [str(self.root)] * 4))
        self.assertEqual(sum(len(r['created']) for r in results), 2)
        self.assertEqual(len({tuple(r['maps']) for r in results}), 1)

    def test_cli_and_mcp_init(self):
        output = subprocess.run([sys.executable, '-m', 'spydell', '--root', str(self.root), 'init'],
                                cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(output.stdout)['project_name'], 'Human project')
        explicit = subprocess.run([sys.executable, '-m', 'spydell', '--root', str(self.root), 'init', '--json'],
                                  cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(explicit.stdout)['created'], [])
        if not __import__('importlib').util.find_spec('mcp'):
            return
        import asyncio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from tests.mcp_environment import mcp_environment

        async def run():
            env = mcp_environment(self, self.root, 'project.init')
            p = StdioServerParameters(command=sys.executable,
                args=['-m', 'spydell', '--root', str(self.root), 'mcp'], env=env)
            async with stdio_client(p) as (r, w), ClientSession(r, w) as client:
                await client.initialize()
                tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                self.assertIn('execute', tools)
                self.assertNotIn('init', tools)
                self.assertFalse(tools['execute'].annotations.readOnlyHint)
                reply = await client.call_tool('execute', {'operation': 'project.init', 'arguments': {}})
                self.assertFalse(reply.isError, reply)
                payload = json.loads(reply.content[0].text)
                self.assertEqual(payload['created'], [])
                info = payload['delegation']
                self.assertEqual(info['options'][0]['selection']['agent'], 'current')
                self.assertEqual(info['mcp']['write'], ['project.init'])
                self.assertFalse(info['authorized'])
        asyncio.run(run())

    def test_symlinked_destination_is_not_used(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (self.root / 'docs').mkdir()
        (self.root / 'docs/.spydell').symlink_to(outside, target_is_directory=True)
        with self.assertRaises(StateError):
            initialize(self.project)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
