"""REQ6. Independent project examples through render, import and status."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import yaml

from tests.test_testing_history import HistoryProject

DIRECT = Path(__file__).parent / "direct"


class Direct(HistoryProject):
    def submit(self, attempt, run_id=None):
        self.run_doc.update(
            run_id=run_id or attempt["execution_id"], attempts=[attempt]
        )
        self.trust()
        self.assertTrue(self.deliver()["trusted"])
        return self.query("status", build=self.build)["obligations"][0]


@unittest.skipUnless(os.getenv("SPYDELL_BROWSER") == "1", "See tests/direct/README.md")
class Browser(Direct):
    def invoke(self, mode):
        (card,) = self.query("render", case="Q01", recipient="agent")["cards"]
        return subprocess.run(
            ["node", str(DIRECT / "browser.cjs"), mode],
            cwd=self.root,
            input=json.dumps(card),
            capture_output=True,
            text=True,
            timeout=35,
        )

    def browser(self, mode="normal"):
        result = self.invoke(mode)
        self.assertEqual(result.returncode, 0, result.stderr)
        attempt = json.loads(result.stdout)
        for step in attempt["steps"]:
            self.assertTrue(
                (self.root / step["proof"]).read_bytes().startswith(b"\x89PNG")
            )
        return attempt

    def test_browser_steps(self):
        attempt = self.browser()
        save, retry, reopen = attempt["steps"]
        self.assertIn("Нет подтверждения", save["observed"])
        self.assertEqual(retry["observed"], "Сохранено")
        self.assertIn("1 · Запись ", reopen["observed"])
        # Separate E2E receipt from the fixture. A relabelled execution cannot count twice.
        flow = self.run_doc["attempts"][0]
        flow.update(adapter="web-tests", test="records.retry.e2e")
        self.submit(flow)
        copy = dict(attempt, execution_id=flow["execution_id"])
        self.assertEqual(self.submit(copy, "copy")["reason"], "shared_execution")
        self.assertEqual(self.submit(attempt)["status"], "passed")
        self.assertTrue(self.query("status", build=self.build)["complete"])

    def test_ui_substitution(self):
        attempt = self.browser("api")
        row = self.submit(attempt)
        self.assertEqual((row["reason"], row["step_id"]), ("wrong_channel", "save"))

    def test_missing_step(self):
        attempt = self.browser("drop")
        row = self.submit(attempt)
        self.assertEqual(row["reason"], "missing_step")
        self.assertEqual(row["step_id"], "retry")

    def test_resume_unknown(self):
        attempt = self.browser("interrupt")
        row = self.submit(attempt)
        self.assertEqual(row["status"], "blocked")
        self.assertEqual((row["step_id"], row["reason"]), ("retry", "ack_unknown"))
        self.assertEqual(attempt["unverified"], ["retry", "reopen"])
        self.assertEqual(attempt["data_state"], {"records": 1, "writes": 2})
        self.assertIn("Нет подтверждения", attempt["steps"][0]["observed"])
        self.assertIn("Запись ", attempt["steps"][1]["observed"])

    def test_change_card(self):
        self.submit(self.browser())
        self.card["steps"][1]["expect"] = "Видно время подтверждения"
        self.save()
        row = self.query("status", build=self.build)["obligations"][0]
        self.assertEqual(row["reason"], "stale_card")
        rejected = self.invoke("normal")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("stale_card", rejected.stderr)
        self.assertFalse(rejected.stdout)

    def test_human_required(self):
        self.plan["checks"]["Q03"] = dict(
            rule="records/retry",
            case="records.retry",
            environments=["lab-chromium"],
            method="direct_ui",
            stage="integrated",
            executor="human",
        )
        matrix = self.accept / "spec-matrix.md"
        matrix.write_text(matrix.read_text().replace("Q01 |", "Q01; Q03 |"))
        qa = self.accept / "qa-plan.md"
        qa.write_text(qa.read_text() + "| Q03 | Retry |\n")
        self.save()
        self.run_doc["revision"] = self.query()["revision"]
        automatic = self.browser()
        self.assertEqual(self.submit(automatic)["status"], "passed")
        for executor in ("runner", "agent"):
            self.submit(
                dict(
                    automatic, check_id="Q03", executor=executor, execution_id=executor
                )
            )
        result = self.query("status", build=self.build)
        direct, human, _ = result["obligations"]
        self.assertEqual(direct["status"], "passed")
        self.assertEqual((human["executor"], human["status"]), ("human", "missing"))
        self.assertEqual(
            [x["reason"] for x in human["attempts"]], ["wrong_executor"] * 2
        )
        self.assertEqual(result["next_check"], "Q03")
        self.assertFalse(result["complete"])


class Command(Direct):
    def test_direct_cli(self):
        self.card = yaml.safe_load((DIRECT / "cli.yaml").read_text())
        self.catalog.update(
            fixtures={"test_project": {"setup": "prepare", "resource": "project"}},
            cleanups={
                "remove_test_project": {"runner": "remove", "resource": "project"}
            },
            environments={"lab-cli": {"target": "lab"}},
        )
        self.catalog["bindings"]["retry.card"].update(
            method="direct_cli", runner="commands", test="records.plan"
        )
        for check in self.plan["checks"].values():
            check["environments"] = ["lab-cli"]
        self.save()
        self.run_doc["revision"] = self.query()["revision"]
        (card,) = self.query("render", case="Q01", recipient="agent")["cards"]
        result = subprocess.run(
            [sys.executable, str(DIRECT / "cli.py"), str(self.root)],
            text=True,
            input=json.dumps(card),
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        attempt = json.loads(result.stdout)
        (step,) = attempt["steps"]
        self.assertEqual(step["observed"], "0 · Q01, test_retry_e2e")
        self.assertIn(
            "obligations", json.loads((self.root / step["proof"]).read_text())
        )
        internal = dict(attempt, execution_id="function", channel="function")
        self.assertEqual(self.submit(internal)["reason"], "wrong_channel")
        self.assertEqual(self.submit(attempt)["status"], "passed")
