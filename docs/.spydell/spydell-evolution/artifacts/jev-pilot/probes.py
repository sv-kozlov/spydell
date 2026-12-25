"""Supplemental assertions on the same requirements. Run only on isolated copies."""

PROBES = {
    "python": (
        "delegation",
        "Delegation",
        r"""
        from spydell.trial import replacement
        for eol in ('\r','\n','\r\n'):
            prefix="B = 'left\u2028right'"+eol+"C = 1"+eol
            before=prefix+'def add(x): return x'+eol+'AFTER=4'+eol
            out=replacement(before,'def add(x): return x+1',['add'],[])
            self.assertEqual(out,prefix+'def add(x): return x+1\nAFTER=4'+eol)
""",
    ),
    "markdown": (
        "trace",
        "TraceTests",
        r"""
        from spydell.trace import acceptance_lines
        text='before\n\n1. sample\n\n    ~~~~py\n   pretend\n    ~~~~\n\nafter'
        self.assertEqual([(i,x) for i,x in acceptance_lines(text) if x],[(1,'before'),(3,'1. sample'),(9,'after')])
""",
    ),
    "profile": (
        "delegation",
        "Delegation",
        r"""
        for name in self.names:
            text=(self.root/name).read_text()
            for msg,valid in [('Context\n'+text+'\nEnd',True),('Context\n'+text.splitlines()[0],False)]:
                self.data['request']=msg
                c=self.contract()
                reads=[e for e in self.reads if e['path']!=name]
                a=self.attempt(c,reads=reads)
                self.assertEqual(self.run_case(c,a,execute=True)['accepted'],valid)
""",
    ),
    "roots": (
        "delegation",
        "Delegation",
        r"""
        from spydell.context import digest
        from io import StringIO
        from spydell import cli
        self.manifest.write_text(json.dumps(self.data))
        def get(plan=None,store=None):
            args=['spydell','--root',str(self.root)]
            if plan:
                folder=self.root.parent/plan
                folder.mkdir(exist_ok=True)
                args+=['--planning-root',str(folder)]
            if store: args+=['--store',store]
            args+=['check','handoff','--delegate','--change','demo','--task','1.1','--action','implement','--agent-files',str(self.manifest)]
            agents.save(self.root,'tasks',agents.choice('local','service','org/model'))
            with patch('sys.argv',args),patch.object(cli.Reader,'call',return_value=self.view),patch('sys.stdout',new_callable=StringIO) as out:
                self.assertEqual(cli.main(),0)
                return json.loads(out.getvalue())['delivery']
        expected=digest([str(self.root),'demo','1.1','implement'])
        a,b,c=get('folderA'),get('folderB'),get('folderB','other')
        self.assertEqual(get()['task_id'],expected)
        self.assertTrue(a['scope'])
        self.assertEqual(len({x['scope'] for x in [a,b,c]}),3)
""",
    ),
    "route": (
        "review",
        "Review",
        r"""
        agents.save(self.root,'review',agents.choice('browser'))
        r._selected_route(self.root,dict(client='browser'))
        with self.assertRaises(r.Blocked):
            r._selected_route(self.root,dict(client='api'))
        with self.assertRaises(r.Blocked):
            r._selected_route(self.root,{})
""",
    ),
    "wave": (
        "review",
        "Review",
        r"""
        self.policy['wave']='next'
        self.wave()
        self.policy['routes']=[]
        self.policy['internal']=dict(approved=True,reviewer='independent',integration=True,qa_passed=True,wave='next',versions={'a':self.policy['parts']['a']['version']})
        self.approve()
        self.call('internal')
        self.request['parts']['a']['next']='   '
        self.assertIn('integration',self.call()['gaps'])
""",
    ),
    "maps": (
        "index",
        "ContextTest",
        r"""
        self.write(MAP,'| R1_Q2 | №2 | Только чтение |')
        self.write(DELTA,'### Requirement: P1 Оплата\nОснование R1_Q2.')
        self.write(PROPOSAL,'[Карта](../../../'+MAP+' "spydell:evid")')
        self.assertEqual([MAP],[h['path'] for h in self.index.search('R1_Q2',paths=[MAP])['hits']])
""",
    ),
    "code": (
        "index",
        "ContextTest",
        r"""
        self.write(MAP,'| R9_Q11 | Утверждено | Только чтение |')
        self.write(PROPOSAL,'# Пакет')
        self.write(DELTA,'### Requirement: R10\n\nОснование **R9_Q11**.')
        self.assertEqual({MAP,DELTA},{h['path'] for h in self.index.search('R10')['hits']})
        self.assertEqual([MAP],[h['path'] for h in self.index.search('R9_Q11',paths=[MAP])['hits']])
""",
    ),
}
