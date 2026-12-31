"""Run documented skill commands on the isolated retry-save example."""

import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import unittest

from tests.test_testing import digest
from tests.test_testing_history import HistoryProject
from tests.test_testing_publish import AcceptanceProject

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def skill(name):
    return (SKILLS / f"spydell-{name}/SKILL.md").read_text()


class SkillContracts(unittest.TestCase):
    def test_section_links_use_english_anchors_and_resolve(self):
        from spydell import links, trace

        pages = [*SKILLS.rglob("*.md"), *(ROOT / "docs").glob("*.md")]
        for page in pages:
            prose = "\n".join(line for _, line in trace.acceptance_lines(page.read_text()))
            for _, destination in links.links(prose):
                path, _, anchor = destination.partition("#")
                if not anchor or "://" in path or (path and not path.endswith(".md")):
                    continue
                target = page.parent / path if path else page
                with self.subTest(page=page, destination=destination):
                    self.assertTrue(anchor.isascii())
                    text = target.read_text()
                    parts = list(links.parse(str(target), text))
                    self.assertTrue(links.address(str(target), text, parts, anchor))

    def test_conflict_rules_keep_the_previous_address(self):
        from spydell import links

        path = "skills/spydell/references/entry.md"
        text = (ROOT / path).read_text()
        parts = list(links.parse(path, text))
        rules = links.address(path, text, parts, "choosing-when-sources-conflict")
        self.assertEqual(rules[0].heading, "Choosing when sources conflict")
        self.assertEqual(links.address(path, text, parts, "выбор-при-конфликте"), rules)

    def test_roadmap_card_keeps_machine_fields_readable(self):
        from skills.spydell.scripts.check import CLASSES, EFFORTS, parse_roadmap

        text = skill("roadmap")
        template = text.split("```text\n", 1)[1].split("```", 1)[0]
        example = re.search(r"`Execution: ([^<`]+)`", text)[1]
        card = template.replace("<class>/<effort>", example).replace("<slice IDs>", "S2")
        row = parse_roadmap("### S1 — Save\n" + card)["S1"]
        self.assertEqual(row["parallel"], ["S2"])
        self.assertEqual(row["execution"], example)
        model, effort = example.split("/")
        self.assertIn(model, CLASSES)
        self.assertIn(effort, EFFORTS)

    def test_review_example_binds_to_the_checked_revision(self):
        from spydell.readiness import _review_status

        text = skill("spec-review")
        fields = re.findall(r"`(Independent review: pass|Reviewed revision: <revision>)`", text)
        self.assertIn("`Independent review: open`", text)
        self.assertIn("`Verified 1.1: <revision> <link>`", text)
        revision = "a" * 64
        report = "\n".join(fields).replace("<revision>", revision)
        self.assertEqual(_review_status(ROOT, report, revision), {})
        self.assertIn("review_issue", _review_status(ROOT, report, "b" * 64))


class Examples:
    def example(self, role, operation, **values):
        # Only pass arguments from the documented example to the project CLI.
        matches = re.findall(rf"`spydell test {operation} ([^`\n]+)`", skill(role))
        self.assertEqual(len(matches), 1, (role, operation))
        replacements = dict(NAME=self.change, BUILD=self.build, **values)
        args = [replacements.get(arg, arg) for arg in shlex.split(matches[0])]
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "spydell",
                "--root",
                str(self.root),
                "test",
                operation,
                *args,
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout


class Workflow(Examples, HistoryProject):
    def test_direct_missing_and_same_card(self):
        flow = self.run_doc["attempts"][0]
        flow.update(adapter="web-tests", test="records.retry.e2e")
        self.run_doc["attempts"] = [flow]
        self.trust()
        self.assertTrue(self.deliver()["trusted"])
        status = json.loads(self.example("qa", "status"))
        self.assertEqual(status["counts"]["passed"], 1)
        self.assertEqual(status["scenarios"]["passed"], 0)
        self.assertEqual(status["next_check"], "Q01")
        case = status["next_check"]
        sheet = self.example("qa", "render", ID=case, ROLE="human")
        assignment = self.example("qa", "render", ID=case, ROLE="agent")
        (card,) = json.loads(assignment)["cards"]
        self.assertEqual(card["check_id"], "Q01")
        self.assertEqual(card["unchecked"], ["save", "retry", "reopen"])
        self.assertNotIn("test_retry_e2e", sheet + assignment)
        for step in card["steps"]:
            self.assertIn(step["action"], sheet)
            self.assertIn(step["expect"], sheet)
        self.assertFalse(self.query("status", build=self.build)["complete"])

    def test_human_required(self):
        check = self.plan["checks"]["Q01"]
        check.pop("binding")
        self.catalog["bindings"].pop("retry.card")
        check.update(executor="human", method="direct_ui")
        self.save()
        self.run_doc["revision"] = self.query()["revision"]
        direct = self.run_doc["attempts"].pop()
        self.run_doc["attempts"][0].update(
            adapter="web-tests", test="records.retry.e2e"
        )
        self.trust()
        self.assertTrue(self.deliver()["trusted"])
        direct.update(actor="qa", executor="human")
        direct["steps"].append(
            dict(
                id="reopen",
                status="passed",
                observed="Одна запись",
                proof="artifact:shot",
            )
        )
        self.run_doc.update(run_id="manual-42", attempts=[direct])
        (self.root / "manual.json").write_text(json.dumps(self.run_doc))
        policy = self.home / "policy.json"
        config = json.loads(policy.read_text())
        actor = dict(executor="human", channels=["cli"])
        config["projects"][str(self.root)]["actors"] = {"qa": actor}

        def record():
            policy.write_text(json.dumps(config))
            output = self.example(
                "qa", "record", REV=self.run_doc["revision"], FILE="manual.json"
            )
            return json.loads(output)["trusted"]

        self.assertFalse(record())
        self.assertFalse(self.query("status", build=self.build)["complete"])
        actor["confirmation"] = digest(self.run_doc)
        self.assertTrue(record())
        self.assertTrue(self.query("status", build=self.build)["complete"])

    def test_eval_exploration(self):
        sample = json.loads(
            (ROOT / "evals/test-design/workflow/reopen.json").read_text()
        )
        finding = sample["finding"]
        check = self.plan["checks"][finding["check_id"]]
        check["parameters"] = {"exploration": sample["exploration"]}
        self.save()

        def assignment():
            view = self.query("render", case=finding["check_id"], recipient="agent")
            return view["cards"][0]

        before = assignment()
        self.assertEqual(before["exploration"]["actions"], [finding["step_id"]])
        self.assertNotIn(finding["hypothesis"], str(before))
        # Simulate the approved change to the card, beyond the retro's authority.
        self.card["steps"].append(sample["regression_step"])
        del check["parameters"]
        self.save()
        after = assignment()
        self.assertNotEqual(before["case_revision"], after["case_revision"])
        self.assertEqual(
            after["unchecked"], ["save", "retry", "reopen", "reopen_again"]
        )
        self.assertEqual(after["steps"][-1]["expect"], before["steps"][-1]["expect"])
        self.assertIn("testing-render.md#exploration-after-instructions", skill("qa"))
        self.assertIn("spydell-qa/SKILL.md#exploration", skill("retro"))


class Approval(Examples, AcceptanceProject):
    def test_release_separation(self):
        self.publish(self.publish())
        report = json.loads(self.example("verify", "report"))
        self.assertTrue(report["complete"])
        self.assertFalse(report["authorized"])
        for decision in ("content", "independent", "qa", "owner", "release"):
            self.assertEqual(report["reviews"][decision], "pending")
        for path in (self.accept / "qa-report.md", self.package / "acceptance.md"):
            path.write_text("")
            with self.assertRaisesRegex(ValueError, "mixed_results"):
                self.query("plan")
            path.unlink()
        self.assertTrue(self.query("report", build=self.build)["complete"])
        wave = (SKILLS / "spydell/references/wave-review.md").read_text()
        self.assertIn("spydell-verify/SKILL.md#v2-acceptance", wave)


class Defects(unittest.TestCase):
    def test_defect_retest(self):
        from tests.test_testing_retest import Retest

        project = Retest()
        self.addCleanup(project.doCleanups)
        project.setUp()
        project.prepare()
        result = project.query("retest", **project.args)
        self.assertEqual((result["status"], result["step_id"]), ("open", "retry"))
        self.assertEqual(len(result["repeat"]), 3)
        self.assertIn("testing.md#retest-after-fix", skill("qa"))

    def test_eval_semantic_mismatch(self):
        from tests.test_testing_collections import ApiCollections

        client = ApiCollections()
        self.addCleanup(client.doCleanups)
        expected = {"key": "qa", "delay_ms": 30000}
        for flags, value in ((("--wrong-units",), 30), ((), 30000)):
            url = client.start_server(*flags)
            self.assertEqual(
                client.request(url, "POST", "/delays", expected), (201, expected)
            )
            status, records = client.request(url, "GET", "/delays")
            self.assertEqual(status, 200)
            self.assertIs(type(records[0]["delay_ms"]), int)
            self.assertEqual(records[0]["delay_ms"], value)
            self.assertEqual(client.request(url, "DELETE", "/delays/qa"), (204, None))
        self.assertIn("references/api.md", skill("qa"))
        self.assertIn("docs/testing-contracts.md", skill("qa"))
