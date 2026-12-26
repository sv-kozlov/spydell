import unittest
from tests.test_resource_writer import ResourceWriterTests
from spydell.core import Reader
from spydell.resource_writer import write
from spydell.state import StateError

class RelocateTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ResourceWriterTests(methodName='test_creation_retry_history_and_addresses')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        f = self.fixture
        f.root.joinpath('docs/product-map.md').write_text('# Project\n')
        f.root.joinpath('docs/.spydell/work').mkdir()
        f.root.joinpath('docs/.spydell/work/map.md').write_text('# Map\n')
        self.dest = f.base / 'specs/new/spec.md'
        self.dest.parent.mkdir()
        self.dest.write_text('# Spec\n\n## ADDED Requirements\n')
        self.notes = f.root / 'docs/notes.md'
        self.notes.write_text('# Rule\nRequired.\n')
        item = f.obj('requirement')
        item['references'] = [{'label':'Rule', 'target':'docs/notes.md#rule', 'type':'rule'}]
        resource = write(f.project, 'demo', item)
        self.notes.write_text(self.notes.read_text()+'\n[Requirement](../'+resource['link']+' "spydell:req")\n')
        self.reader = Reader(f.project)
        self.request = {'change':'demo', 'kind':'requirement', 'id':resource['id'],
                        'source':resource['path'], 'destination':f.base_name+'specs/new/spec.md',
                        'section':'ADDED Requirements'}

    def test_preview_and_move_preserve_typed_and_outbound_links(self):
        preview = self.reader.call('move_preview', {'request':self.request})
        self.assertFalse(preview['applied'])
        self.assertTrue(any(x['path']=='docs/notes.md' for x in preview['inbound']))
        self.assertIn('T10', (self.fixture.base / 'specs/core/spec.md').read_text())
        result = self.reader.call('move_apply', {'request':self.request, 'version':preview['version']})
        self.assertTrue(result['applied'])
        self.assertNotIn('### Requirement: T10', (self.fixture.base / 'specs/core/spec.md').read_text())
        self.assertIn('### Requirement: T10', self.dest.read_text())
        self.assertIn('specs/new/spec.md#requirement-t10', self.notes.read_text())
        self.assertIn('"spydell:req"', self.notes.read_text())
        self.assertIn('../../../../../docs/notes.md#rule', self.dest.read_text())

    def test_changed_link_source_invalidates_preview(self):
        preview = self.reader.call('move_preview', {'request':self.request})
        self.notes.write_text(self.notes.read_text() + '\nChanged.\n')
        with self.assertRaises(StateError):
            self.reader.call('move_apply', {'request':self.request, 'version':preview['version']})
        self.assertNotIn('T10', self.dest.read_text())

class MoveTaskAndQa(unittest.TestCase):
    def setUp(self):
        from tests.test_multitask import MultiTaskTests
        self.test = MultiTaskTests('test_creation_and_edit_check_dependencies_across_files')
        self.test.setUp()
        self.addCleanup(self.test.doCleanups)
        self.f = self.test.fixture
        self.f.root.joinpath('docs/product-map.md').write_text('# Project\n')
        self.f.root.joinpath('docs/.spydell/work').mkdir()
        self.f.root.joinpath('docs/.spydell/work/map.md').write_text('# Map\n')
        self.reader = Reader(self.f.project)

    def test_move_task_preserves_indented_metadata_and_links(self):
        f = self.f
        task = f.obj('task')
        task['text'] = 'Deliver result.'
        result = write(f.project, 'demo', task)
        path = f.root / result['path']
        self.assertIn('Deliver result. Depends on 1.1.\n', path.read_text())
        path.write_text(path.read_text().replace('Deliver result. Depends on 1.1.\n',
                                                'Deliver result. Depends on 1.1.\n  - goal: Task goal\n'))
        notes = f.root / 'docs/notes.md'
        notes.write_text('[Task](../'+result['link']+' "spydell:req")\n')
        req = {'change':'demo', 'kind':'task', 'id':result['id'], 'source':result['path'],
               'destination':f.base_name+'backend/tasks.md', 'section':'1. Group'}
        preview = self.reader.call('move_preview', {'request':req})
        self.reader.call('move_apply', {'request':req, 'version':preview['version']})
        self.assertIn('goal: Task goal', self.test.nested.read_text())
        self.assertIn('backend/tasks.md#task-1-8', notes.read_text())
        self.assertNotIn('Deliver result.', path.read_text())

    def test_move_qa_to_second_table_in_same_plan(self):
        self._move_qa_to_table('| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |')

    def test_move_qa_to_legacy_table_preserves_its_header(self):
        self._move_qa_to_table('| ID | Роль | Предусловие | Действия | Ожидаемый результат | Наблюдение | Сценарий | Исполнитель |')

    def _move_qa_to_table(self, header):
        f = self.f
        qa = write(f.project, 'demo', f.obj('qa'))
        path = f.root / qa['path']
        table = header + '\n| --- | --- | --- | --- | --- | --- | --- | --- |\n'
        path.write_text(path.read_text()+'\n## Later\n\n'+table)
        req = {'change':'demo', 'kind':'qa', 'id':qa['id'], 'source':qa['path'],
               'destination':qa['path'], 'section':'Later'}
        preview = self.reader.call('move_preview', {'request':req})
        self.reader.call('move_apply', {'request':req, 'version':preview['version']})
        self.assertIn(table + '| Q13 |', path.read_text().split('## Later')[1])

class MoveReviewTests(RelocateTests):
    def test_next_resource_marker_is_not_moved(self):
        f = self.fixture
        second = f.obj('requirement')
        second.update(title='Second requirement')
        second['scenario']['title'] = 'Second scenario'
        another = write(f.project, 'demo', second)
        preview = self.reader.call('move_preview', {'request':self.request})
        self.reader.call('move_apply', {'request':self.request, 'version':preview['version']})
        again = write(f.project, 'demo', second)
        self.assertFalse(again['created'])
        self.assertEqual(another['id'], again['id'])

    def test_no_final_newline_and_query_link(self):
        source = self.fixture.root / self.request['source']
        data = source.read_bytes().rstrip(b'\r\n') + b'\n\n[manual](local.md?view=full)'
        source.write_bytes(data)
        self.dest.write_text(self.dest.read_text()+'\n## Next\nRemain.\n')
        preview = self.reader.call('move_preview', {'request':self.request})
        self.reader.call('move_apply', {'request':self.request, 'version':preview['version']})
        moved = self.dest.read_text()
        self.assertIn('[manual](../core/local.md?view=full)\n## Next', moved)

    def test_matrix_capability_moves_with_requirement(self):
        matrix = self.fixture.base / 'acceptance/spec-matrix.md'
        matrix.write_text('| Capability | Requirement | Scenario | Test | Tasks |\n|---|---|---|---|---|\n| core | T10 New result | New scenario | Q13 | 1.8 |\n')
        preview = self.reader.call('move_preview', {'request':self.request})
        self.assertEqual(len(preview['matrix_changes']), 1)
        self.reader.call('move_apply', {'request':self.request, 'version':preview['version']})
        self.assertIn('| new | T10 New result |', matrix.read_text())

    def test_move_updates_reference_definition_and_ignores_fenced_example(self):
        link = '../' + self.request['source'] + '#requirement-t10'
        self.notes.write_text(self.notes.read_text()+'\n[doc]: '+link+' "title"\n\n[View][doc]\n\n```md\n[example]: '+link+'\n```\n')
        preview = self.reader.call('move_preview', {'request':self.request})
        self.assertTrue(any(r['relation']=='reference_definition' for r in preview['inbound']))
        self.reader.call('move_apply', {'request':self.request, 'version':preview['version']})
        text = self.notes.read_text()
        self.assertIn('[doc]: ../'+self.request['destination']+'#requirement-t10', text)
        self.assertIn('[example]: '+link, text)

    def test_move_refuses_cross_document_reference_label_scope(self):
        source = self.fixture.root / self.request['source']
        source.write_text('[manual]: core-manual.md\n\n'+source.read_text().replace('The system MUST produce a result.', 'The system MUST produce a result. [Guide][manual]'))
        self.dest.write_text(self.dest.read_text()+'\n[manual]: unrelated.md\n')
        before = source.read_bytes()
        with self.assertRaises(StateError):
            self.reader.call('move_preview', {'request':self.request})
        self.assertEqual(source.read_bytes(), before)

    def test_move_refuses_definition_used_by_other_source_record(self):
        source = self.fixture.root / self.request['source']
        source.write_text(source.read_text().replace('The system MUST produce a result.', 'The system MUST produce a result.\n\n[manual]: guide.md') + '\n## Notes\n[Other][manual]\n')
        with self.assertRaises(StateError):
            self.reader.call('move_preview', {'request':self.request})

    def test_move_refuses_reference_definition_inside_blockquote(self):
        source = self.fixture.root/self.request['source']
        source.write_text('> [manual]: core-manual.md\n\n'+source.read_text().replace('The system MUST produce a result.', 'The system MUST produce a result. [Guide][manual]'))
        self.dest.write_text(self.dest.read_text()+'\n[manual]: unrelated.md\n')
        with self.assertRaises(StateError):
            self.reader.call('move_preview', {'request':self.request})

    def test_move_over_real_mcp_transport(self):
        import asyncio, importlib.util, json, sys
        if not importlib.util.find_spec('mcp'):
            self.skipTest('MCP SDK unavailable')
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from tests.mcp_environment import mcp_environment
        async def run():
            env = mcp_environment(self, self.fixture.root, 'move.apply')
            params = StdioServerParameters(command=sys.executable, args=['-m','spydell','--root',str(self.fixture.root),'mcp'], env=env)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    answer = await client.call_tool('execute', {
                        'operation': 'move.preview', 'arguments': {'request': self.request},
                    })
                    self.assertFalse(answer.isError, answer)
                    preview=json.loads(answer.content[0].text)
                    self.assertFalse(preview['applied'])
                    result = await client.call_tool('execute', {
                        'operation': 'move.apply',
                        'arguments': {'request': self.request, 'version': preview['version']},
                    })
                    self.assertFalse(result.isError, result)
                    self.assertTrue(json.loads(result.content[0].text)['applied'])
        asyncio.run(run())
