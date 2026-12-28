"""Offline checks of the routing eval: descriptions, prompt and answer parsing (no network)."""

import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("run_routing", ROOT / "evals/run_routing.py")
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


class RoutingEvalTests(unittest.TestCase):
    def test_handoffs_use_current_role_and_linked_criteria_without_answer_keys(self):
        cases = json.loads((ROOT / "evals/routing-handoffs.json").read_text())["cases"]
        for case in cases:
            role = case["handoff_from"]
            text = routing.handoff_prompt(role, case["prompt"])
            alone = routing.handoff_prompt(role, case["prompt"], role_only=True)
            self.assertNotIn("## When to run", alone)
            self.assertIn((ROOT / "skills" / role / "SKILL.md").read_text(), alone)
            self.assertIn(case["prompt"], alone)
            self.assertIn((ROOT / "skills" / role / "SKILL.md").read_text(), text)
            self.assertIn(case["prompt"], text)
            if role == "spydell":
                self.assertIn("## When to run", text)
                self.assertNotIn("## Reviewer and inputs", text)
            else:
                self.assertEqual(alone, text)
        with self.assertRaises(ValueError):
            routing.handoff_prompt("../", "hello")

    def test_followups_have_direct_and_in_process_routes(self):
        cases = json.loads((ROOT / "evals/routing.json").read_text())["cases"]
        for group, skill, contrast in [
            ("retro-followup", "spydell-retro", "spydell-implement"),
            ("screen-followup", "spydell-ui-review", "spydell-pencil"),
        ]:
            with self.subTest(group=group):
                choices = [c["expect"] for c in cases if c.get("group") == group]
                self.assertGreaterEqual(choices.count(skill), 2)
                self.assertIn(contrast, choices)
                for source in ("spydell", "spydell-verify"):
                    body = (ROOT / "skills" / source / "SKILL.md").read_text()
                    self.assertIn(f"(../{skill}/SKILL.md", body, source)

    def test_only_complete_correct_groups_pass(self):
        ok = dict(model="local", ok=True)
        cases = [{"group": name, "prompt": str(i)} for i, name in enumerate("ababcc")] + [{}]
        report = routing.group_results(cases, [ok, ok, ok, dict(ok, ok=False), ok, dict(model=None, ok=False), ok])
        self.assertEqual(report, {
            "a": dict(total=2, answered=2, passed=True),
            "b": dict(total=2, answered=2, passed=False),
            "c": dict(total=2, answered=1, passed=False),
        })

    def test_group_requires_distinct_prompts_and_the_same_model(self):
        case = dict(group="pair", prompt="one")
        other = dict(case, prompt="two")
        ok = dict(model="a", ok=True)
        for cases, rows in (([case], [ok]), ([case, case], [ok, ok]),
                            ([case, other], [ok, dict(ok, model="b")])):
            self.assertFalse(routing.group_results(cases, rows)["pair"]["passed"])

    def test_openrouter_reasoning_and_free_price_limit(self):
        body = b'{"choices":[{"finish_reason":"stop","message":{"content":"spydell"}}]}'
        for model in ("subquadratic/subq-savant-1.5", "meta/muse-ember-1.1",
                      "nvidia/nemotron-3.5-super-vl:free", "~z-ai/glm-latest:free"):
            with self.subTest(model=model), patch.object(routing.urllib.request, "urlopen") as send:
                send.return_value.__enter__.return_value = io.BytesIO(body)
                self.assertEqual(routing.ask("https://openrouter.ai/api/v1", "test", model, "task"), "spydell")
                payload = json.loads(send.call_args.args[0].data)
                self.assertEqual(payload["model"], model)
                self.assertEqual(payload["reasoning"].get("exclude"), True)
                self.assertNotEqual(payload["reasoning"].get("enabled"), False)
                if model.endswith(":free"):
                    self.assertEqual(payload["provider"]["max_price"], {"prompt": 0, "completion": 0})

    def test_every_skill_has_a_description_and_a_case(self):
        skills = routing.descriptions()
        cases = json.loads((ROOT / "evals/routing.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(sorted(skills), sorted(path.parent.name for path in ROOT.glob("skills/*/SKILL.md")))
        for name, text in skills.items():
            with self.subTest(skill=name):
                self.assertGreater(len(text), 80)
                self.assertIn(name, {case["expect"] for case in cases})

    def test_parse_requires_one_choice(self):
        names = ["spydell", "spydell-qa", "grilling", "spydell-grilling"]
        self.assertEqual(routing.parse("`spydell-qa`", names), "spydell-qa")
        self.assertEqual(routing.parse("Skill: spydell-grilling.", names), "spydell-grilling")
        self.assertEqual(routing.parse("spydell", names), "spydell")
        self.assertEqual(routing.parse("none", names), "none")
        self.assertEqual(routing.parse("I would ask a question first", names), "?")
        for answer in (
            "Не spydell-qa, используй spydell",
            "Не spydell-qa",
            "spydell-qa или spydell",
            "spydell-qa, none",
            "none, use spydell-qa",
        ):
            with self.subTest(answer=answer):
                self.assertEqual(routing.parse(answer, names), "?")

    def test_prompt_lists_rules_and_all_skills(self):
        text = routing.prompt({"a": "x"}, {"b": "y"}, "RULES", "do it")
        for part in ("RULES", "- a: x", "- b: y", "Request: do it"):
            self.assertIn(part, text)

    def test_eval_does_not_count_negated_choice_as_correct(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "rules.md").write_text("Правила", encoding="utf-8")
            cases = root / "cases.json"
            cases.write_text(json.dumps({
                "project_rules": "rules.md",
                "competitors": {},
                "cases": [{"prompt": "Проверь", "expect": "spydell-qa"}],
            }), encoding="utf-8")
            output = io.StringIO()
            with patch.object(routing, "ROOT", root), \
                 patch.object(routing, "descriptions", return_value={"spydell-qa": "QA"}), \
                 patch.object(routing, "ask", return_value="Не spydell-qa"), \
                 patch.dict("os.environ", {"OPENROUTER_API_KEY": "test"}), \
                 patch("sys.argv", ["run_routing.py", "--cases", str(cases)]), \
                 redirect_stdout(output), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    routing.main()
            self.assertEqual(result.exception.code, 1)
            report = json.loads(output.getvalue())
            self.assertEqual(report["accuracy"], 0)
            self.assertEqual(report["misses"][0]["got"], "?")

    def test_pi_uses_an_isolated_noninteractive_session(self):
        with patch.object(routing.subprocess, "run", return_value=SimpleNamespace(
            returncode=0, stdout="spydell-qa\n", stderr=""
        )) as run:
            self.assertEqual(routing.ask_pi("pi", "provider/free", "запрос", 7), "spydell-qa\n")
        command = run.call_args.args[0]
        self.assertEqual(command[:3], ["pi", "--model", "provider/free"])
        for flag in ("--no-session", "--no-extensions", "--no-mcp", "--no-skills",
                     "--no-prompt-templates", "--no-context-files", "--no-tools", "--no-approve"):
            self.assertIn(flag, command)
        role = command[command.index("--system-prompt") + 1]
        self.assertIn("Классифицируй", role)
        self.assertNotIn("spydell", role.lower())
        self.assertEqual(command[command.index("--thinking") + 1], "medium")
        self.assertEqual(command[-2:], ["-p", "запрос"])
        self.assertEqual(run.call_args.kwargs["timeout"], 7)

    def test_pi_without_api_key_reports_model_and_partial_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "rules.md").write_text("Правила", encoding="utf-8")
            cases = root / "cases.json"
            cases.write_text(json.dumps({
                "project_rules": "rules.md", "competitors": {}, "cases": [
                    {"prompt": "Первый", "expect": "spydell-qa"},
                    {"prompt": "Второй", "expect": "spydell-qa"},
                ],
            }), encoding="utf-8")

            def answer(_executable, _model, content, _timeout):
                if "Второй" in content:
                    raise ValueError("unavailable")
                return "spydell-qa"

            output = io.StringIO()
            with patch.object(routing, "ROOT", root), \
                 patch.object(routing, "descriptions", return_value={"spydell-qa": "QA"}), \
                 patch.object(routing, "ask_pi", side_effect=answer), \
                 patch.dict("os.environ", {}, clear=True), \
                 patch("sys.argv", ["run_routing.py", "--transport", "pi", "--model", "provider/free",
                                    "--cases", str(cases)]), \
                 redirect_stdout(output), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    routing.main()
            self.assertEqual(result.exception.code, 2)
            report = json.loads(output.getvalue())
            self.assertEqual((report["answered"], report["total"]), (1, 2))
            self.assertEqual(report["transport"], "pi")
            self.assertEqual(report["models_used"], ["provider/free"])
            self.assertEqual(report["misses"][0]["error"], "provider/free: unavailable")

    def test_pi_requires_an_explicit_provider_and_model(self):
        for extra in ([], ["--model", "unqualified-model"]):
            with self.subTest(extra=extra), patch("sys.argv", ["run_routing.py", "--transport", "pi", *extra]), \
                 redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
                routing.main()
            self.assertEqual(result.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
