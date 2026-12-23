import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.state import Project, StateError
from spydell import transaction
from spydell.question_resources import record


class TransactionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / 'docs/.spydell/work'
        self.folder.mkdir(parents=True)
        (self.folder / 'map.md').write_text('# Map\n')
        base = self.root / 'openspec/changes/demo'
        base.mkdir(parents=True)
        self.a, self.b = base / 'a.md', base / 'b.md'
        self.a.write_text('a\n'); self.b.write_text('b\n')
        self.changes = [(p.relative_to(self.root).as_posix(), p.read_bytes(), p.read_text()+'new\n') for p in (self.a, self.b)]

    def test_interruption_restores_partial_commit_and_blocks_writers(self):
        original = transaction._atomic
        calls = []
        def fail_second(path, old, new):
            calls.append(path)
            if len(calls) == 2:
                raise OSError('interrupted')
            return original(path, old, new)
        with patch.object(transaction, '_atomic', side_effect=fail_second), self.assertRaises(OSError):
            transaction.commit(self.root, self.changes)
        self.assertIn('new', self.a.read_text())
        with self.assertRaises(StateError):
            record(Project(self.root), 'docs/.spydell/work/map.md', 'Question?')
        result = transaction.recover(Project(self.root))
        self.assertEqual(len(result['recovered']), 1)
        self.assertEqual(self.a.read_text(), 'a\n')
        self.assertEqual(self.b.read_text(), 'b\n')
        self.assertTrue(transaction.recover(Project(self.root))['complete'])

    def test_recovery_refuses_to_overwrite_unrelated_edits(self):
        with patch.object(transaction, '_atomic', side_effect=OSError('interrupted')), self.assertRaises(OSError):
            transaction.commit(self.root, self.changes)
        self.a.write_text('independent edit\n')
        with self.assertRaises(StateError):
            transaction.recover(Project(self.root))
        self.assertEqual(self.a.read_text(), 'independent edit\n')

    def test_success_and_stale_precondition(self):
        self.b.write_text('changed\n')
        with self.assertRaises(StateError):
            transaction.commit(self.root, self.changes)
        self.assertEqual(self.a.read_text(), 'a\n')
        self.b.write_text('b\n')
        self.assertTrue(transaction.commit(self.root, self.changes)['complete'])
        self.assertIn('new', self.a.read_text())

    def test_owner_edit_during_staging_is_preserved(self):
        from spydell import storage

        sync = storage.os.fsync
        def edit(fd):
            sync(fd)
            self.a.write_text('owner edit\n')

        with patch.object(storage.os, 'fsync', side_effect=edit), self.assertRaises(StateError):
            storage._atomic(self.a, b'a\n', 'replacement\n')
        self.assertEqual(self.a.read_text(), 'owner edit\n')
        self.assertFalse(list(self.a.parent.glob('.resource-*')))

    def test_duplicate_path_spelling_rejected_before_publication(self):
        name, old, new = self.changes[0]
        alias = name.replace('demo/', 'demo/./')
        with self.assertRaises(StateError):
            transaction.commit(self.root, self.changes + [(alias, old, new)])
        self.assertFalse((self.folder.parent / transaction.JOURNAL).exists())
        self.assertEqual(self.a.read_bytes(), old)

    def test_non_object_journal_preserved(self):
        journal = self.folder.parent / transaction.JOURNAL
        journal.write_text('[]')
        with self.assertRaisesRegex(StateError, 'журнал'):
            transaction.recover(Project(self.root))
        self.assertEqual(journal.read_text(), '[]')

    def test_interruption_after_journal_publication_is_recoverable(self):
        publish = transaction.os.rename
        def interrupted(src, dst):
            publish(src, dst)
            raise OSError('process stopped after publication')
        with patch.object(transaction.os, 'rename', side_effect=interrupted), self.assertRaises(OSError):
            transaction.commit(self.root, self.changes)
        self.assertEqual((self.root / 'docs/.spydell/.transaction.json').stat().st_nlink, 1)
        self.assertTrue(transaction.recover(Project(self.root))['complete'])
        self.assertEqual(self.a.read_text(), 'a\n')

class BundleTests(unittest.TestCase):
    def setUp(self):
        from tests.test_resource_writer import ResourceWriterTests
        self.fixture = ResourceWriterTests(methodName='test_creation_retry_history_and_addresses')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.root.joinpath('docs/product-map.md').write_text('# Project\n')
        self.fixture.root.joinpath('docs/.spydell/work').mkdir()
        self.fixture.root.joinpath('docs/.spydell/work/map.md').write_text('# Map\n')
        matrix = self.fixture.base / 'acceptance/spec-matrix.md'
        matrix.write_text('| Capability | Requirement | Scenario | Implementation | Test | Tasks |\n|---|---|---|---|---|---|\n')

    def test_related_items_and_matrix_are_recorded_once(self):
        from spydell.core import Reader
        f = self.fixture
        req, task, qa = (f.obj(k) for k in ('requirement', 'task', 'qa'))
        task['references'] = [{'label':'Requirement', 'target':'@0', 'type':'req'}]
        qa['case']['scenario'] = 'New scenario'
        payload = {'change':'demo', 'resources':[req, task, qa],
                   'matrix':[{'requirement':0, 'tasks':[1], 'qa':[2]}]}
        reader = Reader(f.project)
        result = reader.call('bundle_create', payload)
        self.assertEqual([x['id'] for x in result['resources']], ['T10', '1.8', 'Q13'])
        matrix = f.base / 'acceptance/spec-matrix.md'
        self.assertIn('| core | T10 New result | New scenario | — | Q13 | 1.8 |', matrix.read_text())
        again = reader.call('bundle_create', payload)
        self.assertEqual(again['changed'], [])
        self.assertEqual(matrix.read_text().count('New scenario'), 1)

    def test_invalid_last_item_leaves_all_documents_unchanged(self):
        from spydell.bundle import create
        f = self.fixture
        before = (f.base / 'tasks.md').read_bytes()
        with self.assertRaises(StateError):
            create(f.project, 'demo', [f.obj('task'), {'kind':'qa'}], [])
        self.assertEqual((f.base / 'tasks.md').read_bytes(), before)

class BundleReviewTests(BundleTests):
    def test_mismatched_scenario_is_rejected_without_writing(self):
        from spydell.bundle import create
        f = self.fixture
        req, task, qa = (f.obj(k) for k in ('requirement', 'task', 'qa'))
        before = (f.base / 'tasks.md').read_bytes()
        with self.assertRaises(StateError):
            create(f.project, 'demo', [req, task, qa], [{'requirement':0, 'tasks':[1], 'qa':[2]}])
        self.assertEqual((f.base / 'tasks.md').read_bytes(), before)

    def test_fenced_example_is_not_a_matrix(self):
        from spydell.bundle import create
        f = self.fixture
        matrix = f.base / 'acceptance/spec-matrix.md'
        matrix.write_text('```markdown\n'+matrix.read_text()+'```\n')
        req, task, qa = (f.obj(k) for k in ('requirement', 'task', 'qa'))
        qa['case']['scenario'] = req['scenario']['title']
        with self.assertRaises(StateError):
            create(f.project, 'demo', [req, task, qa], [{'requirement':0, 'tasks':[1], 'qa':[2]}])

    def test_bundle_preserves_crlf(self):
        from spydell.bundle import create
        f = self.fixture
        taskfile = f.base / 'tasks.md'
        taskfile.write_bytes(taskfile.read_bytes().replace(b'\n', b'\r\n'))
        create(f.project, 'demo', [f.obj('task')], [])
        self.assertNotIn(b'\n', taskfile.read_bytes().replace(b'\r\n', b''))

class BundleMatrixReviewTests(BundleTests):
    def payload(self):
        f = self.fixture
        req, task, qa = (f.obj(k) for k in ('requirement', 'task', 'qa'))
        qa['case']['scenario'] = req['scenario']['title']
        return {'change':'demo', 'resources':[req, task, qa], 'matrix':[{'requirement':0, 'tasks':[1], 'qa':[2]}]}

    def test_bundle_task_profile(self):
        from spydell.core import Reader

        reader = Reader(self.fixture.project)
        matrix = self.fixture.base / 'acceptance/spec-matrix.md'
        matrix.write_text(matrix.read_text().replace("Tasks |", "Tasks | Профиль |")
                          .replace("|---|---|", "|---|---|---|", 1))
        payload = self.payload()
        payload["resources"][1].update(profiles=["user", "contract"],
                                       required_skills={"verify": ["spydell-qa"]})
        reader.call("bundle_create", payload)
        self.assertIn("| 1.8 | user, contract |", matrix.read_text())
        self.assertEqual(reader.call("bundle_create", payload)["changed"], [])

    def test_existing_matrix_row_preserves_implementation_on_retry(self):
        from spydell.core import Reader
        f = self.fixture
        reader = Reader(f.project)
        reader.call('bundle_create', self.payload())
        matrix = f.base / 'acceptance/spec-matrix.md'
        matrix.write_text(matrix.read_text().replace('| — | Q13', '| app.py | Q13'))
        self.assertEqual(reader.call('bundle_create', self.payload())['changed'], [])
        self.assertEqual(matrix.read_text().count('New scenario'), 1)
        self.assertIn('| app.py | Q13', matrix.read_text())

    def test_last_row_without_newline_and_fenced_copy(self):
        from spydell.core import Reader
        f = self.fixture
        matrix = f.base / 'acceptance/spec-matrix.md'
        header = matrix.read_text()
        sample = '| core | T10 New result | New scenario | — | Q13 | 1.8 |\n'
        matrix.write_text('```markdown\n'+header+sample+'```\n'+header.rstrip('\n'))
        Reader(f.project).call('bundle_create', self.payload())
        text = matrix.read_text()
        self.assertIn('|---|---|---|---|---|---|\n| core | T10', text.split('```')[-1])

    def test_nested_capability_keeps_full_path(self):
        from spydell.core import Reader
        f = self.fixture
        nested = f.base / 'specs/area/core/spec.md'
        nested.parent.mkdir(parents=True)
        nested.write_text((f.base / 'specs/core/spec.md').read_text())
        req = self.payload()
        req['resources'][0]['path'] = f.base_name+'specs/area/core/spec.md'
        result = Reader(f.project).call('bundle_create', req)
        self.assertIn('| area/core |', (f.base/'acceptance/spec-matrix.md').read_text())
        self.assertTrue(result['complete'])

class BundleMoveReviewTests(BundleTests):
    def test_repeat_bundle_after_requirement_move_is_idempotent(self):
        from spydell.core import Reader
        f = self.fixture
        req, task, qa = (f.obj(k) for k in ('requirement', 'task', 'qa'))
        qa['case']['scenario'] = req['scenario']['title']
        task['references'] = [{'label':'Requirement', 'target':'@0', 'type':'req'}]
        payload = {'change':'demo', 'resources':[req, task, qa], 'matrix':[{'requirement':0, 'tasks':[1], 'qa':[2]}]}
        dest = f.base/'specs/new/spec.md'
        dest.parent.mkdir(); dest.write_text('# Spec\n\n## ADDED Requirements\n')
        reader = Reader(f.project)
        first = reader.call('bundle_create', payload)
        move = {'change':'demo', 'kind':'requirement', 'id':first['resources'][0]['id'],
                'source':req['path'], 'destination':f.base_name+'specs/new/spec.md', 'section':'ADDED Requirements'}
        preview = reader.call('move_preview', {'request':move})
        reader.call('move_apply', {'request':move, 'version':preview['version']})
        repeated = reader.call('bundle_create', payload)
        self.assertEqual([x['id'] for x in repeated['resources']], [x['id'] for x in first['resources']])
        self.assertEqual(repeated['changed'], [])
        self.assertEqual((f.base/'tasks.md').read_text().count('Produce a result.'), 1)
        self.assertEqual((f.base/'acceptance/spec-matrix.md').read_text().count('New scenario'), 1)

    def test_second_move_does_not_duplicate_task_created_between_moves(self):
        from spydell.core import Reader
        f = self.fixture
        req, task, qa = (f.obj(k) for k in ('requirement', 'task', 'qa'))
        qa['case']['scenario'] = req['scenario']['title']
        task['references'] = [{'label':'Requirement', 'target':'@0', 'type':'req'}]
        reader = Reader(f.project)
        first = reader.call('bundle_create', {'change':'demo','resources':[req],'matrix':[]})
        old = first['resources'][0]
        for folder in ('new','next'):
            path = f.base/f'specs/{folder}/spec.md'; path.parent.mkdir(); path.write_text('# Spec\n\n## ADDED Requirements\n')
        def move(src, dest):
            spec = {'change':'demo','kind':'requirement','id':old['id'],'source':src,'destination':dest,'section':'ADDED Requirements'}
            view=reader.call('move_preview',{'request':spec})
            reader.call('move_apply',{'request':spec,'version':view['version']})
        new = f.base_name+'specs/new/spec.md'; final = f.base_name+'specs/next/spec.md'
        move(req['path'], new)
        payload = {'change':'demo','resources':[req,task,qa],'matrix':[{'requirement':0,'tasks':[1],'qa':[2]}]}
        created = reader.call('bundle_create', payload)
        move(new, final)
        again = reader.call('bundle_create', payload)
        self.assertEqual([x['id'] for x in created['resources']], [x['id'] for x in again['resources']])
        self.assertEqual(again['changed'], [])

    def test_retry_rejects_broken_outgoing_link(self):
        from spydell.core import Reader
        f = self.fixture
        rule = f.root/'docs/rule.md'; rule.write_text('# Policy\nRequired.\n')
        task = f.obj('task')
        task['references'] = [{'label':'Policy','target':'docs/rule.md#policy','type':'rule'}]
        payload = {'change':'demo','resources':[task],'matrix':[]}
        reader = Reader(f.project)
        reader.call('bundle_create',payload)
        rule.write_text('# Changed\n')
        with self.assertRaises(StateError):
            reader.call('bundle_create',payload)

    def test_repeat_after_added_link_outside_docs(self):
        from spydell.core import Reader
        f = self.fixture
        readme = f.root/'README.md'; readme.write_text('# Policy\nRequired.\n')
        task = f.obj('task')
        payload = {'change':'demo','resources':[task],'matrix':[]}
        reader = Reader(f.project)
        result = reader.call('bundle_create',payload)['resources'][0]
        resource = {'kind':'task','path':result['path'],'id':result['id'],'mode':'read'}
        old = reader.call('execute',{'operation':'resource_edit','change':'demo','resource':resource})
        reader.call('execute',{'operation':'resource_edit','change':'demo','resource':{**resource,'mode':'update','revision':old['revision'],
              'references':[{'label':'Policy','target':'README.md#policy','type':'rule'}]}})
        self.assertEqual(reader.call('bundle_create',payload)['changed'], [])

    def test_new_tools_through_real_mcp_transport(self):
        import asyncio, importlib.util, json, os, sys
        if not importlib.util.find_spec('mcp'):
            self.skipTest('MCP SDK unavailable')
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        f = self.fixture
        async def run():
            env = dict(os.environ)
            env['PYTHONPATH'] = str(Path(__file__).resolve().parents[1])
            params = StdioServerParameters(command=sys.executable, args=['-m','spydell','--root',str(f.root),'mcp'], env=env)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    task=f.obj('task')
                    answer=await client.call_tool('bundle_create', {'change':'demo','resources':[task],'matrix':[]})
                    self.assertFalse(answer.isError, answer)
                    data=json.loads(answer.content[0].text)
                    self.assertEqual(data['resources'][0]['id'],'1.8')
                    again=await client.call_tool('bundle_create', {'change':'demo','resources':[task],'matrix':[]})
                    self.assertEqual(json.loads(again.content[0].text)['changed'], [])
                    recovery=await client.call_tool('transaction_recover', {})
                    self.assertTrue(json.loads(recovery.content[0].text)['complete'])
        asyncio.run(run())
