import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from spydell import agents, assignments, review
from spydell.delegate import evaluate, summary
from spydell.handoff import prepare


class Delegation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / "project"
        self.root.mkdir()
        env = patch.dict(os.environ, HOME=str(base), XDG_CONFIG_HOME=str(base / "config"))
        env.start()
        self.addCleanup(env.stop)
        self.file = self.root / "source.py"
        self.file.write_text("def add(x):\n    return x\n")
        self.test = self.root / "demo.py"
        self.test.write_text("import unittest, source\nclass Test(unittest.TestCase):\n"
                             "    def test_sum(self): self.assertEqual(source.add(2),3)\n")
        self.assignment = assignments.prepare("implement", ["system"], "", [], False)
        self.view = dict(complete=True, version="v1", assignment=self.assignment, change="demo", task={"id": "1.1"},
                         mode="full", user_goal="Fix source.py", cycle={"step": "act"})
        self.manifest = self.root / "files.json"
        self.names = []
        self.reads = []
        for rel, text in assignments.instructions(["spydell-implement"], ["system"]).items():
            name = "skills/" + rel
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            self.names.append(name)
            self.reads.append(dict(path=name, ok=True, full=True, delivered=2,
                                   sha256=hashlib.sha256(text.encode()).hexdigest()))
        self.data = dict(files=[*self.names, "source.py", "demo.py"], session="one")
        self.usage = dict(input=11, cacheRead=4, output=3, totalTokens=18)

    def packet(self, role=None, **kw):
        self.manifest.write_text(json.dumps(dict(self.data, **kw)))
        return prepare(self.view, self.root, self.manifest, role)

    def contract(self):
        d = self.packet(pin=["demo.py"])["delivery"]
        trial = dict(path="source.py", sha256=d["hashes"]["source.py"], replace=["add"],
                     files=["source.py", "demo.py"],
                     test_map={"sum": {"test": "demo.Test.test_sum", "condition": "sum"}})
        return dict(delivery=d, trial=trial)

    def attempt(self, contract, **kw):
        return dict(dict(stop="stop", content="def add(x):\n    return x+1", reads=self.reads,
                         delivery_id=contract["delivery"]["id"], usage=self.usage), **kw)

    def run_case(self, contract, *attempts, execute=False):
        return evaluate(self.root, contract, {"attempts": list(attempts)}, execute)

    def test_profile_discovery_is_not_consent(self):
        path = Path.home() / ".pi/agent/settings.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(defaultProvider="local", defaultModel="worker", key="not-for-output")))
        with patch("shutil.which", return_value=None):
            info = agents.discover(self.root)
        self.assertNotIn("not-for-output", str(info))
        self.assertEqual(info["candidates"][0]["model"], "worker")
        self.assertEqual(agents.policy(self.root)["external_review"], "ask")
        with patch("builtins.input", side_effect=["нет", "да", "my-client my-provider org/model"]):
            agents.configure(self.root, info, {}, True)
        again = agents.discover(self.root)
        with patch("builtins.input", side_effect=AssertionError):
            agents.configure(self.root, again, {}, True)
        self.assertEqual(agents.policy(self.root)["external_review"], "not_required")
        self.assertEqual(self.packet()["recipient"]["selected"]["agent"], "my-client")
        self.assertEqual(agents.policy(self.root.parent)["external_review"], "ask")
        with patch("spydell.review._execute", side_effect=AssertionError):
            r = review.run({"root": self.root, "request": "-"})
        self.assertEqual(r["status"], "not_required")
        self.assertEqual(r["reason"], "owner_disabled")
        self.assertFalse(r["external"])
        self.assertFalse(r["attempts"])
        self.assertEqual(json.loads(path.read_text())["key"], "not-for-output")

    def test_initial_limit_does_not_replace_operator_choice(self):
        from spydell.review_budget import route_defaults

        for mode, maximum in (("free", 0), ("paid", 10000), ("subscription", 10000)):
            with self.subTest(mode=mode):
                source = dict(mode=mode)
                self.assertEqual(route_defaults(source)["maximum"], maximum)
                self.assertNotIn("maximum", source)
                chosen = dict(source, maximum=0 if mode == "free" else 350)
                self.assertEqual(route_defaults(chosen), chosen)

    def test_review_and_other_work_are_independent(self):
        for review_client in ("off", "local"):
            for worker in ("off", "custom"):
                agents.configure(self.root, {}, {"review": [review_client], "tasks": [worker]}, False)
                s = agents.policy(self.root)
                self.assertEqual(s["external_review"], "not_required" if review_client == "off" else "by_policy")
                self.assertEqual(s["tasks"] == "unavailable", worker == "off")
                if worker == "off":
                    with self.assertRaises(ValueError):
                        self.packet()
        agents.save(self.root, "review", agents.choice("custom", "remote", "m"))
        with self.assertRaises(review.Blocked):
            review._selected_route(self.root, dict(provider="different", model="m"))

    def test_current_model_keeps_task_local(self):
        agents.save(self.root, "tasks", agents.choice("current"))
        with self.assertRaisesRegex(ValueError, "текущая модель"):
            self.packet()
        self.assertEqual(agents.policy(self.root)["external_review"], "ask")

    def test_compact_selection_and_roles(self):
        one = self.packet()
        self.assertEqual(one["delivery"]["role"], "proposal")
        for role in ("lead", "implement", "proposal"):
            packet = self.packet(role=role)
            self.assertEqual(packet["delivery"]["role"], role)
            self.assertFalse(packet["authorized"])
        self.assertNotIn("demo.py", one["prompt"])
        self.assertIn("demo.py", self.packet(pin=["demo.py"])["prompt"])
        self.assertNotEqual(one["delivery"]["id"], self.packet(request="other")["delivery"]["id"])
        with self.assertRaises(ValueError):
            self.packet(pin=["not-in-list.py"])
        with self.assertRaises(ValueError):
            prepare(self.view, self.root, self.manifest, "review")
        agents.save(self.root, "review", agents.choice("other-client"))
        verify = assignments.prepare("verify", ["system"], "", [], True)
        review_packet = prepare(dict(self.view, assignment=verify), self.root)
        self.assertEqual(review_packet["delivery"]["role"], "review")
        self.assertEqual(review_packet["recipient"]["selected"]["agent"], "other-client")
        self.assertFalse(review_packet["authorized"])

    def test_missing_and_stale_skills_fail_before_delivery(self):
        with self.assertRaisesRegex(ValueError, "include-instructions"):
            self.packet(files=[])
        (self.root / self.names[0]).write_text("stale")
        with self.assertRaisesRegex(ValueError, "include-instructions"):
            self.packet()
        self.view["assignment"] = assignments.prepare("implement", ["system"], "", [], True)
        self.assertTrue(self.packet(files=[])["delivery"]["inline"])

    def test_receipt_requires_same_recipient_and_role(self):
        def choose(client="client-a", provider="service", model="org/model"):
            agents.save(self.root, "tasks", agents.choice(client, provider, model))

        choose()
        c = self.contract()
        receipt = self.run_case(c, self.attempt(c))["receipt"]
        for change in (dict(client="client-b"), dict(provider="other"), dict(model="org/other"),
                       dict(role="implement")):
            with self.subTest(change=change):
                role = change.get("role")
                choose(**({} if role else change))
                d = self.packet(previous=receipt, role=role)["delivery"]
                self.assertFalse(d["reused"])
                self.assertNotEqual(d["id"], c["delivery"]["id"])
                current = dict(c, delivery=d)
                result = self.run_case(current, self.attempt(current, reads=[]))
                self.assertEqual(result["next"], "refresh")
                self.assertCountEqual(result["receipt"]["missing"], self.names)

    def test_cli_receipt_is_bound_to_context(self):
        from io import StringIO
        from spydell import cli
        from spydell.delegate import audit

        def packet(session="outer", recipient="alice", previous=None):
            self.manifest.write_text(json.dumps(dict(self.data, previous=previous or {})))
            args = ["spydell", "--root", str(self.root), "check", "handoff", "--delegate",
                    "--change", "demo", "--task", "1.1", "--action", "implement",
                    "--agent-files", str(self.manifest), "--session", session, "--recipient", recipient]
            with (
                patch("sys.argv", args),
                patch.object(cli.Reader, "call", return_value=self.view),
                patch("sys.stdout", new_callable=StringIO) as out,
            ):
                self.assertEqual(cli.main(), 0)
                return json.loads(out.getvalue())["delivery"]

        agents.save(self.root, "tasks", agents.choice("client-a", "service", "org/model"))
        delivery = packet()
        receipt = audit(delivery, self.attempt(dict(delivery=delivery)))
        self.assertCountEqual(packet(previous=receipt)["reused"], self.names)
        for change in (dict(session="other"), dict(recipient="bob")):
            with self.subTest(change=change):
                self.assertFalse(packet(previous=receipt, **change)["reused"])

    def test_unknown_recipient_cannot_reuse_receipt(self):
        c = self.contract()
        receipt = self.run_case(c, self.attempt(c))["receipt"]
        self.assertFalse(self.packet(previous=receipt)["delivery"]["reused"])
        agents.save(self.root, "tasks", agents.choice("client-a", "service", "org/model"))
        self.assertFalse(self.packet(previous=receipt)["delivery"]["reused"])

    def test_session_and_compaction(self):
        agents.save(self.root, "tasks", agents.choice("client-a", "service", "org/model"))
        c = self.contract()
        r = self.run_case(c, self.attempt(c))
        self.assertEqual(r["status"], "unchecked")
        self.assertCountEqual(self.packet(previous=r["receipt"])["delivery"]["reused"], self.names)
        for kwargs in ({"session": "two"}, {"generation": 1}, {"session": None}):
            self.assertFalse(self.packet(previous=r["receipt"], **kwargs)["delivery"]["reused"])
        repeated = self.run_case(c, self.attempt(c, reads=self.reads * 2))
        self.assertEqual(repeated["repeats"], len(self.reads))
        for kw in (dict(reads=[]), dict(compacted=True), dict(reads=[dict(self.reads[0], sha256="stale")])):
            self.assertEqual(self.run_case(c, self.attempt(c, **kw))["next"], "refresh")
        with self.assertRaises(ValueError):
            self.run_case(c, self.attempt(c, delivery_id="other"))

    def test_trial_and_normalization(self):
        c = self.contract()
        a = self.attempt(c, content="```python\ndef add(x):\n    return x+1\n```")
        before = self.file.read_bytes()
        result = self.run_case(c, a, execute=True)
        self.assertTrue(result["accepted"], result)
        self.assertTrue(result["checks"]["normalized"])
        self.assertEqual(self.file.read_bytes(), before)
        self.file.write_text("changed")
        self.assertEqual(self.run_case(c, a, execute=True)["status"], "stale_source")

    def test_wrong_code_and_red_tests(self):
        c = self.contract()
        for code in ("def add(y): return y", "def add(x): return x\nprint(0)", "def other(): pass"):
            r = self.run_case(c, self.attempt(c, content=code), execute=True)
            self.assertEqual(r["status"], "wrong_scope")
        r = self.run_case(c, self.attempt(c, content="def add(x): return x"), execute=True)
        self.assertEqual(r["next"], "repair")
        self.assertIn("demo.Test.test_sum", r["feedback"])

    def test_context_request_does_not_run_code_or_reset_attempts(self):
        c = self.contract()
        ask = self.attempt(c, content="NEEDS_CONTEXT hidden.py для сверки условия")
        with patch("spydell.delegate.check", side_effect=AssertionError):
            first = self.run_case(c, ask, execute=True)
            self.assertEqual((first["status"], first["next"]), ("needs_context", "refresh"))
            self.assertFalse(first["authorized"])
            self.assertNotIn("hidden.py", str(first))
            self.assertEqual(self.run_case(c, ask, ask, execute=True)["next"], "stop")
        self.assertTrue(self.run_case(c, ask, self.attempt(c, reads=[]), execute=True)["accepted"])
        updated = self.packet(previous=first["receipt"], request="Check zero", pin=["demo.py"])
        c["delivery"] = updated["delivery"]
        second = self.run_case(c, self.attempt(c), execute=True)
        self.assertTrue(second["accepted"])
        self.assertEqual(second["previous_id"], first["id"])
        totals = summary(dict(tasks=[first, second], leader=[self.usage]))
        self.assertEqual(totals["executor"]["totalTokens"], 36)
        self.assertEqual(totals["accepted_after_retry"], 1)
        self.assertEqual(self.run_case(c, self.attempt(c, content="NEEDS_CONTEXT more"))["next"], "stop")

    def test_failure_points_only_to_a_delivered_test(self):
        c = self.contract()
        bad = self.attempt(c, content="def add(x): return x")
        result = self.run_case(c, bad, execute=True)
        row = result["retry"]["failed_tests"][0]
        self.assertEqual(row["at"], "demo.py:3")
        self.assertEqual(row["reason"], "assertion")
        self.assertNotIn("2 != 3", str(result))
        c["delivery"] = self.packet()["delivery"]
        c["trial"]["hashes"] = {"demo.py": hashlib.sha256(self.test.read_bytes()).hexdigest()}
        bad["delivery_id"] = c["delivery"]["id"]
        result = self.run_case(c, bad, execute=True)
        self.assertNotIn("at", result["retry"]["failed_tests"][0])
        self.assertNotIn("demo.py:", str(result))

    def test_repair_instruction_keeps_distinct_conditions_and_names_only_required_functions(self):
        self.test.write_text(self.test.read_text() +
                             "    def test_more(self): self.assertEqual(source.add(5),6)\n")
        c = self.contract()
        c["trial"]["test_map"]["again"] = dict(c["trial"]["test_map"]["sum"])
        c["trial"]["test_map"]["more"] = dict(test="demo.Test.test_more", condition="sum")
        c["trial"]["test_map"]["second"] = dict(test="demo.Test.test_sum", condition="addition")
        bad = self.attempt(c, content="def add(x): return x")
        retry = self.run_case(c, bad, execute=True)["retry"]
        self.assertEqual(len(retry["failed_tests"]), 4)
        prompt = retry["instruction"]
        self.assertEqual(prompt.count("«sum»"), 1)
        self.assertIn("«addition»", prompt)
        self.assertIn("demo.py:3, demo.py:4", prompt)
        self.assertIn("функции add целиком", prompt)
        self.assertNotIn("failed_tests", prompt)

    def test_unavailable_test_does_not_prompt_a_rewrite(self):
        for body in ("self.skipTest('private')", "raise RuntimeError('private')"):
            self.test.write_text("import unittest\nclass Test(unittest.TestCase):\n    def test_sum(self): " + body)
            c = self.contract()
            result = self.run_case(c, self.attempt(c), execute=True)
            self.assertEqual(result["next"], "inspect")
            self.assertIsNone(result["retry"])
            self.assertFalse(result["accepted"])
            self.assertNotIn("private", str(result))

    def test_source_error_and_skip_are_separate_from_assertions(self):
        c = self.contract()
        bad = self.attempt(c, content="def add(x): raise ValueError('private')")
        failed = self.run_case(c, bad, execute=True)
        self.assertEqual(failed["retry"]["failed_tests"][0]["reason"], "source_error")
        self.assertNotIn("private", str(failed))
        self.test.write_text(self.test.read_text() +
                             "    def test_extra(self): self.skipTest('private')\n")
        c = self.contract()
        c["trial"]["test_map"]["extra"] = dict(test="demo.Test.test_extra", condition="extra")
        result = self.run_case(c, self.attempt(c, content="def add(x): return x"), execute=True)
        self.assertEqual(result["next"], "inspect")
        self.assertEqual(result["checks"]["tests"]["extra"]["reason"], "incomplete")
        self.assertEqual(result["checks"]["tests"]["sum"]["reason"], "assertion")

    def test_automatic_regression_uses_whole_suite_and_reuses_partial_baseline(self):
        import subprocess
        self.test.write_text(self.test.read_text() +
                             "    def test_old(self): self.assertEqual(source.add(0),0)\n")
        c = self.contract()
        c["trial"]["test_map"]["old"] = dict(test="demo.Test.test_old", condition="zero unchanged")
        wrong = self.attempt(c, content="def add(x): return x+2")
        for baseline in ({}, {"sum": "fail"}):
            with self.subTest(baseline=baseline), patch("spydell.trial.subprocess.run", wraps=subprocess.run) as run:
                c["trial"]["baseline"] = baseline
                result = self.run_case(c, wrong, execute=True)
                self.assertEqual(run.call_count, 2)
                self.assertEqual(run.call_args_list[0].args[0][-2:], run.call_args_list[1].args[0][-2:])
                self.assertEqual(result["checks"]["tests"]["old"]["baseline"], "pass")
                self.assertNotEqual(result["checks"]["tests"]["sum"].get("baseline"), "pass")
                self.assertTrue(result["retry"]["instruction"].startswith("Регрессия «zero unchanged»"))

    def test_baseline_is_lazy_on_success_and_cannot_infer_pass_from_skip(self):
        import subprocess
        c = self.contract()
        with patch("spydell.trial.subprocess.run", wraps=subprocess.run) as run:
            self.assertTrue(self.run_case(c, self.attempt(c), execute=True)["accepted"])
            self.assertEqual(run.call_count, 1)
        self.test.write_text("import unittest, source\nclass Test(unittest.TestCase):\n"
                             "    def test_sum(self):\n"
                             "        if source.add(0)==0: self.skipTest('private')\n"
                             "        self.fail('private')\n")
        c = self.contract()
        result = self.run_case(c, self.attempt(c), execute=True)
        self.assertNotIn("baseline", result["checks"]["tests"]["sum"])
        self.assertNotIn("private", str(result))

    def test_changed_string_cases_require_inspection_even_when_tests_pass(self):
        self.file.write_text('def add(x):\n    if x in ("private", "old"): return "a"\n'
                             '    return "b" if x == "known" else "other"\n')
        self.test.write_text("import unittest, source\nclass Test(unittest.TestCase):\n"
                             "    def test_sum(self): self.assertEqual(source.add('new'),'b')\n")
        c = self.contract()
        for body, count in [
            ('if x in ("private","old","new","known"): return "b"', 2),
            ('if x in ("old","private"): return "a"\n    if x == "new": return "b"', 1),
        ]:
            attempt = self.attempt(c, content=f'def add(x):\n    {body}\n    return "other"')
            self.assertEqual(self.run_case(c, attempt)["status"], "unchecked")
            r = self.run_case(c, attempt, execute=True)
            self.assertEqual((r["accepted"], r["status"], r["next"]), (False, "compatibility_change", "inspect"))
            self.assertEqual(r["checks"]["compatibility"], dict(function="add", line=2 if count == 2 else 3,
                                                               changed=count))
            self.assertIsNone(r["retry"])
            self.assertNotIn("private", str(r))
            self.assertEqual(self.run_case(c, attempt, attempt, execute=True)["next"], "stop")
        fixed = self.attempt(c, content='def add(x):\n    if x in ("old","private"): return "a"\n'
                             '    elif x in ("known","new"): return "b"\n    return "other"')
        self.assertTrue(self.run_case(c, fixed, execute=True)["accepted"])

    def test_string_cases_only_use_known_branches_in_execution_order(self):
        from spydell.trial import _compatibility_change
        old = 'def f(x):\n    if x == "red": return "A"\n    return "other"'
        tail = '    return "other" if x is not None else "NONE"'
        changed = 'def f(x):\n    if "red" == x: return "B"\n' + tail
        self.assertEqual(_compatibility_change(old, changed, ["f"]), dict(function="f", line=2, changed=1))
        for candidate in ('def f(x):\n' + tail,
                          'def f(x):\n    if x in ("red", dynamic): return "B"\n' + tail,
                          'def f(x):\n    if x == "red": return "A"\n    if x == "red": return "B"\n' + tail):
            self.assertIsNone(_compatibility_change(old, candidate, ["f"]))
        fixed = old.replace('    if', '    x = "no"\n    if')
        self.assertIsNone(_compatibility_change(fixed, fixed.replace('"A"', '"B"'), ["f"]))
        unrelated = fixed.replace('x = "no"', 'label = "no"')
        self.assertEqual(_compatibility_change(unrelated, unrelated.replace('"A"', '"B"'), ["f"]),
                         dict(function="f", line=3, changed=1))

    def test_baseline_requires_reproduction_and_preservation(self):
        self.test.write_text(self.test.read_text() +
                             "    def test_old(self): self.assertEqual(source.add(0),0)\n")
        c = self.contract()
        c["trial"]["test_map"]["old"] = dict(test="demo.Test.test_old", condition="zero unchanged")
        c["trial"]["baseline"] = {"old": "pass", "sum": "fail"}
        wrong = self.attempt(c)
        fixed = self.attempt(c, content="def add(x): return x+1 if x else 0")
        with patch("spydell.trial.subprocess.run", side_effect=AssertionError):
            self.assertEqual(self.run_case(c, fixed)["status"], "unchecked")
        failed = self.run_case(c, wrong, execute=True)
        self.assertEqual(failed["retry"]["failed_tests"][0]["baseline"], "pass")
        self.assertEqual(failed["retry"]["failed_tests"][0]["test"], "demo.Test.test_old")
        self.assertIn("Регрессия «zero unchanged»", failed["retry"]["instruction"])
        done = self.run_case(c, wrong, dict(fixed, reads=[]), execute=True)
        self.assertTrue(done["accepted"])
        self.assertEqual(summary(dict(tasks=[done]))["accepted_after_retry"], 1)
        c["trial"]["baseline"]["sum"] = "pass"
        result = self.run_case(c, fixed, execute=True)
        self.assertEqual((result["status"], result["next"]), ("baseline_mismatch", "inspect"))
        self.assertEqual(result["checks"]["baseline"]["sum"]["result"], "fail")
        self.assertNotIn("tests", result["checks"])

    def test_baseline_cannot_use_an_error_or_unknown_check(self):
        self.test.write_text("import unittest\nclass Test(unittest.TestCase):\n"
                             "    def test_sum(self): raise ValueError('private')\n")
        c = self.contract()
        c["trial"]["baseline"] = {"sum": "fail"}
        self.assertEqual(self.run_case(c, self.attempt(c), execute=True)["status"], "baseline_mismatch")
        for invalid in ({"other": "fail"}, {"sum": "skip"}, [], None):
            c["trial"]["baseline"] = invalid
            with self.assertRaises(ValueError), patch("spydell.trial.subprocess.run", side_effect=AssertionError):
                self.run_case(c, self.attempt(c), execute=True)

    def test_baseline_and_candidate_run_the_same_suite_in_the_same_order(self):
        self.test.write_text("import unittest, source\nclass Test(unittest.TestCase):\n"
                             "    def test_warm(self): source.ready = True\n"
                             "    def test_sum(self): self.assertTrue(getattr(source, 'ready', False))\n")
        c = self.contract()
        c["trial"]["test_map"] = {"warm": dict(test="demo.Test.test_warm", condition="warm"),
                                  **c["trial"]["test_map"]}
        c["trial"]["baseline"] = {"sum": "fail"}
        result = self.run_case(c, self.attempt(c, content=self.file.read_text()), execute=True)
        self.assertEqual(result["status"], "baseline_mismatch")
        self.assertFalse(result["accepted"])

    def test_fixture_failure_is_not_a_reproduction(self):
        for hook in ("setUp", "tearDown"):
            self.test.write_text("import unittest, source\nclass Test(unittest.TestCase):\n"
                                 f"    def {hook}(self): self.assertEqual(source.add(2), 3)\n"
                                 "    def test_sum(self): pass\n")
            c = self.contract()
            c["trial"]["baseline"] = {"sum": "fail"}
            self.assertEqual(self.run_case(c, self.attempt(c), execute=True)["status"], "baseline_mismatch")

    def test_continue_keeps_complete_functions_only(self):
        self.file.write_text("def add(x): return x\ndef twice(x): return x\n")
        c = self.contract()
        c["trial"]["replace"].append("twice")
        first = self.attempt(c, content="def add(x): return x + 1\ndef twice(x): return x *", stop="length")
        retry = self.run_case(c, first)
        self.assertEqual(retry["next"], "continue")
        self.assertEqual(retry["retry"]["remaining"], ["twice"])
        second = self.attempt(c, reads=[], content="def twice(x): return x * 2")
        result = self.run_case(c, first, second, execute=True)
        self.assertTrue(result["accepted"], result)
        self.assertEqual(result["usage"]["totalTokens"], 36)
        self.assertEqual(result["checks"]["sha256"], hashlib.sha256(
            b"def add(x): return x + 1\ndef twice(x): return x * 2\n").hexdigest())
        # A complete second reply must work too, without splicing in a duplicate.
        all_code = "def add(x): return x + 1\ndef twice(x): return x * 2"
        self.assertTrue(self.run_case(c, first, dict(second, content=all_code), execute=True)["accepted"])
        for bad in ("def add(y): return y + 1\ndef twice(x): return x *", "def add(x): return x", "def add(x): return x + 1\nprint(0)\ndef twice("):
            truncated = dict(first, content=bad)
            self.assertEqual(self.run_case(c, truncated)["retry"]["remaining"], ["add", "twice"])
            self.assertFalse(self.run_case(c, truncated, second, execute=True)["accepted"])
        self.assertFalse(self.run_case(c, first, dict(second, content="def twice(y): return y"), execute=True)["accepted"])

    def test_truncation_checks_source_before_retry(self):
        c = self.contract()
        self.file.write_text("def add(x): return x + 7\n")
        for text in ("", "def add("):
            result = self.run_case(c, self.attempt(c, content=text, stop="length"))
            self.assertEqual((result["status"], result["next"]), ("stale_source", "refresh"))
            delivered = self.packet(previous=result["receipt"])["delivery"]
            self.assertEqual(delivered["previous_id"], result["id"])

    def test_continue_with_optional_helper(self):
        c = self.contract()
        c["trial"]["add"] = ["inc"]
        first = self.attempt(c, content="def add(x): return inc(x)\ndef inc(x): return x +", stop="length")
        self.assertEqual(self.run_case(c, first)["retry"]["remaining"], ["inc"])
        second = self.attempt(c, reads=[], content="def inc(x): return x + 1")
        self.assertTrue(self.run_case(c, first, second, execute=True)["accepted"])

    def test_continue_with_helper_first(self):
        c = self.contract()
        c["trial"]["add"] = ["inc"]
        first = self.attempt(c, content="def inc(x): return x + 1\ndef add(x): return inc(", stop="length")
        self.assertEqual(self.run_case(c, first)["retry"]["remaining"], ["add"])
        second = self.attempt(c, reads=[], content="def add(x): return inc(x)")
        self.assertTrue(self.run_case(c, first, second, execute=True)["accepted"])
        full = "def inc(x): return x + 1\ndef add(x): return inc(x)"
        self.assertTrue(self.run_case(c, first, dict(second, content=full), execute=True)["accepted"])
        self.assertFalse(self.run_case(c, first, dict(second, content="def add(y): return inc(y)"),
                                       execute=True)["accepted"])

    def test_continue_with_cr_only_answer(self):
        c = self.contract()
        c["trial"]["add"] = ["inc"]
        first = self.attempt(c, content="def inc(x): return x + 1\rdef add(x): ret", stop="length")
        self.assertEqual(self.run_case(c, first)["retry"]["remaining"], ["add"])
        second = self.attempt(c, reads=[], content="```python\rdef add(x): return inc(x)\r```")
        self.assertTrue(self.run_case(c, first, second, execute=True)["accepted"])

    def test_trial_respects_python_line_boundaries(self):
        from spydell.trial import replacement

        answer = "def add(x): return x + 1"
        for newline in ("\n", "\r\n", "\r"):
            with self.subTest(newline=newline):
                before = newline.join(["TITLE = 'A\u2028B'", "\f", "KEEP = 42", ""])
                after = "TAIL = True" + newline
                source = before + "def add(x): return x" + newline + after
                self.assertEqual(replacement(source, answer, ["add"], []), before + answer + "\n" + after)
        with self.assertRaises(ValueError):
            replacement("", answer, [], ["add"])

    def test_profile_in_request_needs_no_read_event(self):
        name = self.names[-1]
        text = (self.root / name).read_text()
        self.data["request"] = "Already delivered:\n" + text
        c = self.contract()
        a = self.attempt(c, reads=self.reads[:-1])
        result = self.run_case(c, a, execute=True)
        self.assertTrue(result["accepted"], result)
        self.assertEqual(result["receipt"]["loaded"][name], c["delivery"]["hashes"][name])
        self.assertEqual(self.run_case(c, self.attempt(c))["repeats"], 1)
        self.assertEqual(self.run_case(c, dict(a, compacted=True))["next"], "refresh")
        for partial in (name, text[:len(text)//2], "stale" + text):
            self.data["request"] = partial
            c = self.contract()
            self.assertEqual(self.run_case(c, self.attempt(c, reads=self.reads[:-1]))["status"], "delivery_gap")

    def test_planning_root_and_store_separate_task_and_refresh(self):
        from io import StringIO
        from spydell import cli
        from spydell.context import digest

        def packet(folder=None, store=None, previous=None):
            self.manifest.write_text(json.dumps(dict(self.data, previous=previous or {})))
            args = ["spydell", "--root", str(self.root)]
            if folder:
                folder.mkdir(exist_ok=True)
                args.extend(["--planning-root", str(folder)])
            if store:
                args.extend(["--store", store])
            args.extend(["check", "handoff", "--delegate", "--change", "demo", "--task", "1.1",
                         "--action", "implement", "--agent-files", str(self.manifest)])
            with patch("sys.argv", args), patch.object(cli.Reader, "call", return_value=self.view), \
                    patch("sys.stdout", new_callable=StringIO) as out:
                self.assertEqual(cli.main(), 0)
                return json.loads(out.getvalue())["delivery"]

        a, b = self.root.parent / "a", self.root.parent / "b"
        # An existing client without the new selectors keeps its original task ID.
        self.assertEqual(packet()["task_id"], digest([str(self.root), "demo", "1.1", "implement"]))
        one = packet(a)
        prev = dict(task_id=one["task_id"], next="refresh", delivery_id=one["id"])
        self.view["version"] = "v2"
        self.assertEqual(packet(a, previous=prev)["previous_id"], one["id"])
        for other in (packet(b, previous=prev), packet(a, "two", prev)):
            self.assertNotEqual(one["task_id"], other["task_id"])
            self.assertNotIn("previous_id", other)
        self.assertNotEqual(packet(a, "first")["task_id"], packet(a, "second")["task_id"])

    def test_limits_and_accounting(self):
        c = self.contract()
        a = self.attempt(c, content="", stop="length")
        self.assertEqual(self.run_case(c, a)["next"], "split")
        self.assertEqual(self.run_case(c, dict(a, content="def add("))["next"], "continue")
        failed = self.run_case(c, a, a)
        self.assertEqual(failed["next"], "stop")
        passed = self.run_case(c, self.attempt(c), execute=True)
        failed["id"] = failed["task_id"] = "other"
        totals = summary(dict(tasks=[failed, passed], leader=[self.usage]))
        self.assertEqual(totals["executor"]["per_accepted"], dict(totalTokens=54, uncached=42))
        self.assertEqual(totals["leader"]["per_accepted"], dict(totalTokens=18, uncached=14))
        self.assertEqual(totals["retries"], 1)
        none = summary(dict(tasks=[failed], leader=[self.usage]))
        self.assertIsNone(none["leader"]["per_accepted"])
        self.assertIsNone(summary(dict(tasks=[failed]))["executor"]["per_accepted"])
        self.assertFalse(summary(dict(tasks=[passed]))["complete"])
        with self.assertRaises(ValueError):
            summary(dict(tasks=[passed, passed]))

    def test_exact_interventions_and_automatic_acceptance_rates(self):
        c = self.contract()
        first = self.run_case(c, self.attempt(c), execute=True)
        second = evaluate(self.root, c, {"attempts": [self.attempt(c)], "manual_edits": 2}, True)
        second["id"] = second["task_id"] = "other"
        failed = dict(first, id="failed", task_id="failed", accepted=False, status="length")
        total = summary({"tasks": [first, second, failed], "leader": [self.usage]})
        self.assertEqual(total["manual_edits"], 2)
        self.assertEqual(total["leader"]["per_accepted"], dict(totalTokens=9, uncached=7))
        self.assertEqual(total["accepted_without_edits"], 1)
        self.assertEqual(total["automatic_share_of_accepted"], 0.5)
        self.assertEqual(total["automatic_share_of_tasks"], 1 / 3)
        self.assertIsNone(summary({"tasks": [failed]})["automatic_share_of_accepted"])
        for bad in ({"manual_edits": -1}, {"manual_edits": True},
                    {"manual_edits": 2, "manual_edit": False}):
            with self.assertRaises(ValueError):
                evaluate(self.root, c, dict(bad, attempts=[self.attempt(c)]))

    def test_compaction_invalidates_the_whole_delivery(self):
        agents.save(self.root, "tasks", agents.choice("worker"))
        c = self.contract()
        first = self.run_case(c, self.attempt(c))
        c["delivery"] = self.packet(previous=first["receipt"])["delivery"]
        next_attempt = self.attempt(c, reads=[])
        for broken in (dict(compacted=True), dict(reads=[dict(self.reads[0], sha256="stale")])):
            with self.subTest(broken=broken), patch("spydell.delegate.check", side_effect=AssertionError):
                result = self.run_case(c, dict(next_attempt, **broken), next_attempt, execute=True)
                self.assertFalse(result["accepted"])
                self.assertFalse(result["receipt"]["loaded"])
                self.assertEqual(result["next"], "stop")
                self.assertEqual(result["usage"]["totalTokens"], 36)
                with self.assertRaisesRegex(ValueError, "другому поручению"):
                    self.run_case(c, dict(next_attempt, **broken), dict(next_attempt, delivery_id="other"))
                late = self.run_case(c, dict(next_attempt, **broken), self.attempt(c))
                self.assertFalse(late["receipt"]["loaded"])
                self.assertCountEqual(late["receipt"]["missing"], self.names)

    def test_retry_preserves_reads_and_stops(self):
        c = self.contract()
        abort = self.attempt(c, stop="length", content="")
        ok = self.attempt(c)
        r = self.run_case(c, abort, dict(ok, reads=[]), execute=True)
        self.assertTrue(r["accepted"])
        self.assertEqual(r["repeats"], 0)
        self.assertEqual(self.run_case(c, abort, ok)["repeats"], len(self.reads))
        with patch("spydell.delegate.check", side_effect=AssertionError):
            excess = self.run_case(c, abort, abort, ok, execute=True)
        self.assertFalse(excess["accepted"])
        self.assertEqual(excess["next"], "stop")
        self.assertEqual(excess["usage"]["totalTokens"], 54)

    def test_refresh_is_one_task_and_both_costs(self):
        c = self.contract()
        first = self.run_case(c, self.attempt(c, compacted=True))
        c["delivery"] = self.packet(previous=first["receipt"], generation=1, pin=["demo.py"])["delivery"]
        last = self.run_case(c, self.attempt(c), execute=True)
        self.assertNotEqual(first["id"], last["id"])
        self.assertEqual(self.run_case(c, self.attempt(c, stop="length"))["next"], "stop")
        corrected = summary(dict(tasks=[dict(first, manual_edit=True, manual_edits=2), last], leader=[self.usage]))
        self.assertEqual(corrected["accepted_without_edits"], 0)
        self.assertEqual(corrected["accepted_after_retry"], 1)
        self.assertEqual(corrected["accepted_after_retry_without_edits"], 0)
        self.assertEqual(corrected["manual_edits"], 2)
        self.assertTrue(last["accepted"])
        for tasks in ([first, last], [last, first]):
            totals = summary(dict(tasks=tasks, leader=[self.usage]*2))
            self.assertTrue(totals["complete"])
            self.assertEqual(totals["accepted_after_retry"], 1)
            self.assertEqual(totals["accepted_after_retry_without_edits"], 1)
            self.assertEqual((totals["tasks"], totals["accepted"], totals["retries"]), (1,1,1))
            for who in ("executor", "leader"):
                self.assertEqual(totals[who]["per_accepted"]["totalTokens"], 36)
        gap = summary(dict(tasks=[last], leader=[self.usage]))
        self.assertFalse(gap["complete"])
        self.assertIsNone(gap["accepted_after_retry"])
        self.assertIsNone(gap["accepted_after_retry_without_edits"])
        self.assertIsNone(gap["executor"]["per_accepted"])
        with self.assertRaises(ValueError):
            summary(dict(tasks=[first, last, dict(last, id="other")]))
        with self.assertRaises(ValueError):
            summary(dict(tasks=[first, dict(last, task_id="other")]))
        with self.assertRaisesRegex(ValueError, "лимита"):
            summary(dict(tasks=[first, dict(last, attempts=2)]))
        excess = self.run_case(c, self.attempt(c), self.attempt(c))
        totals = summary(dict(tasks=[first, excess], leader=[self.usage]))
        self.assertEqual((totals["accepted"], totals["retries"], totals["executor"]["totalTokens"]), (0, 2, 54))

    def test_return_annotation_and_type_parameters(self):
        for before, after in (("x: int) -> int", "x: int) -> str"),
                              ("x) -> int", "x)"), ("x)", "x) -> str")):
            self.file.write_text(f"def add({before}: return x")
            c = self.contract()
            self.assertEqual(self.run_case(c, self.attempt(c, content=f"def add({after}: return x+1"))["status"], "wrong_scope")
        self.file.write_text("def add[T](x: T) -> T: return x")
        c = self.contract()
        a = self.attempt(c, content="def add[T: int](x: T) -> T: return x+1")
        self.assertEqual(self.run_case(c, a)["status"], "wrong_scope")

    def test_trial_pins_all_inputs_before_execution(self):
        c = self.contract()
        wrong = self.attempt(c, content="def add(x): return x")
        self.assertEqual(self.run_case(c, wrong, execute=True)["status"], "test_failed")
        test = self.root / "demo.py"
        original = test.read_text()
        test.write_text(original.replace("source.add(2),3", "source.add(2),2"))
        with patch("spydell.trial.subprocess.run", side_effect=AssertionError):
            self.assertEqual(self.run_case(c, wrong, execute=True)["status"], "stale_source")
        test.write_text(original)
        extra = self.root / "helper.py"
        extra.write_text("limit = 3")
        c["trial"]["files"].append(extra.name)
        with self.assertRaises(ValueError):
            self.run_case(c, self.attempt(c), execute=True)
        c["trial"]["hashes"] = {extra.name: hashlib.sha256(extra.read_bytes()).hexdigest()}
        self.assertTrue(self.run_case(c, self.attempt(c), execute=True)["accepted"])
        extra.write_text("limit = 2")
        self.assertEqual(self.run_case(c, self.attempt(c), execute=True)["status"], "stale_source")
        c["trial"]["hashes"][test.name] = "0"*64
        with self.assertRaises(ValueError):
            self.run_case(c, self.attempt(c), execute=True)

    def test_trial_rechecks_pinned_files_after_execution(self):
        import subprocess
        c = self.contract()
        run = subprocess.run
        def change_test(*args, **kwargs):
            result = run(*args, **kwargs)
            (self.root / "demo.py").write_text("# later change")
            return result
        with patch("spydell.trial.subprocess.run", side_effect=change_test):
            result = self.run_case(c, self.attempt(c), execute=True)
        self.assertEqual(result["status"], "stale_source")
        self.assertFalse(result["accepted"])

    def test_trial_private_test_requires_leader_hash(self):
        c = self.contract()
        c["delivery"] = self.packet()["delivery"]
        with self.assertRaises(ValueError):
            self.run_case(c, self.attempt(c), execute=True)
        c["trial"]["hashes"] = {"demo.py": hashlib.sha256((self.root / "demo.py").read_bytes()).hexdigest()}
        self.assertTrue(self.run_case(c, self.attempt(c), execute=True)["accepted"])
