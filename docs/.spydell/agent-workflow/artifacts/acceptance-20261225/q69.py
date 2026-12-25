import json, tempfile, subprocess
from pathlib import Path
from evals.check_readiness import fixture
from spydell.state import Project, StateError
from spydell.execution import checkpoint
with tempfile.TemporaryDirectory() as td:
 root=Path(td).resolve(); fixture(root)
 task=root/'openspec/changes/records/tasks.md'; task.write_text('- [ ] 1.1 Return state.\n  Verify compatible status.\n')
 args=['openspec','instructions','apply','--change','records','--json']
 r=subprocess.run(args,cwd=root,text=True,capture_output=True,check=True)
 d=json.loads(r.stdout); print(json.dumps({'phase':'openspec','tasks':d['tasks']},ensure_ascii=False))
 cli=subprocess.run(['/private/tmp/spydell-qa-plan-execution/spydell','--root',str(root),'check','action','--action','implement','--change','records','--task','1.1'],cwd=root,text=True,capture_output=True,check=True)
 out=json.loads(cli.stdout); print(json.dumps({'phase':'spydell_cli','description':out.get('checkpoint',{}).get('description')},ensure_ascii=False))
 state=Project(root).read('records'); before=checkpoint(state,'1.1'); print(json.dumps({'phase':'spydell_checkpoint','description':before['description']},ensure_ascii=False))
 task.write_text('- [ ] 1.1 Return state.\n  Changed status requirement.\n')
 try:
  checkpoint(state,'1.1')
 except StateError as e:
  print(json.dumps({'phase':'changed','rejected':True,'error':str(e)},ensure_ascii=False))
 else:
  print(json.dumps({'phase':'changed','rejected':False},ensure_ascii=False)); raise SystemExit(1)
