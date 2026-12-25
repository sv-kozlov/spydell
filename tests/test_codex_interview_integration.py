"""Exercise the managed CLI with a local app-server fixture, without a model."""

import json
import os
import shutil
import subprocess
import sys
import unittest

if __package__:
    from .test_execution import ROOT, Sandbox, write
else:
    from test_execution import ROOT, Sandbox, write


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class InterviewManagedCLI(Sandbox):
    def test_interview_signals_are_added_before_cli_output(self):
        self.tasks.write_text(
            "- [ ] 1.1 Retry. [profiles: user] [required-skills.explore: spydell-grilling] Зависит от — нет.\n"
            "- [ ] 1.2 Other. [profiles: user] Зависит от — нет.\n"
        )
        write(self.change / "acceptance/spec-matrix.md",
              "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n"
              "| Retry | Duplicate | retry | 1.1, 1.2 |\n")
        fake = self.root.parent / "bin/codex"
        write(fake, '''#!/usr/bin/env python3
import json, os, sys
for line in sys.stdin:
    request = json.loads(line)
    method = request.get("method")
    if not method:
        continue
    with open(os.environ["SPYDELL_FAKE_LOG"], "a") as log:
        log.write(method + "\\n")
    if "id" not in request:
        continue
    if method == "thread/start":
        result = {"cwd": request["params"]["cwd"], "sandbox": {"type": "readOnly"}, "thread": {"id": "t"}}
    elif method == "turn/start":
        result = {"turn": {"id": "a"}}
    else:
        result = {}
    print(json.dumps({"id": request["id"], "result": result}), flush=True)
    if method == "turn/start":
        item = {"type": "agentMessage", "text": "Павел отмечает, что данные не утекают."}
        print(json.dumps({"method": "item/completed", "params": {"threadId": "t", "turnId": "a", "item": item}}, ensure_ascii=False), flush=True)
        print(json.dumps({"method": "turn/completed", "params": {"threadId": "t", "turn": {"id": "a", "status": "completed"}}}), flush=True)
''')
        fake.chmod(0o755)
        log = self.root.parent / "methods.log"
        env = dict(os.environ, PATH=str(fake.parent) + os.pathsep + os.environ["PATH"],
                   PYTHONPATH=str(ROOT), SPYDELL_FAKE_LOG=str(log))
        options = {"change": "records", "action": "explore", "goal": "Interview"}
        requests = "\n".join(json.dumps(options | {"task": task}) for task in ("1.1", "1.2")) + "\n"
        result = subprocess.run([sys.executable, "-m", "spydell", "--root", str(self.root), "codex"],
                                input=requests, text=True, capture_output=True, env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        interview, other = map(json.loads, result.stdout.splitlines())
        self.assertEqual(interview["answer"], "Павел отмечает, что данные не утекают.")
        self.assertEqual([x["text"] for x in interview["interview_review"]["signals"]],
                         ["Павел отмечает", "не утекают"])
        self.assertNotIn("interview_review", other)
        self.assertEqual(log.read_text().splitlines().count("turn/start"), 2)
