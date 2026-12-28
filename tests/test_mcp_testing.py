"""QA reads, previews and effects through the compact public API."""

import asyncio
import json
import unittest

from tests.mcp_baseline.candidate import (
    CASES,
    SOURCE,
    execute,
    git_snapshot,
    grant,
    rejected,
    run_cases,
)
from tests.mcp_baseline.fixtures import project
from tests.mcp_baseline.replay import cli, connect, expand, snapshot


class Testing(unittest.TestCase):
    def test_testing_effects(self):
        run_cases(
            {
                "test.plan",
                "test.publish_preview",
                "test.report",
                "test.inventory",
                "test.retest",
                "test.sync_preview",
                "test.status",
                "test.render",
                "test.publish",
                "test.sync",
                "test.reconcile",
                "test.record",
                "test.import",
            }
        )


class TestingAccess(unittest.IsolatedAsyncioTestCase):
    async def test_publish_is_separate_from_preview_import_and_move(self):
        with project("qa", SOURCE) as (root, home, variables):
            preview_args = expand(CASES["test_query.publish"]["args"], variables)
            async with connect(root, SOURCE, home) as (client, _):
                initial = snapshot(root, home)
                preview = await execute(client, "test.publish_preview", **preview_args)
                args = {**preview_args, "expected": preview["expected"]}
                await rejected(client, "test.publish", "access_denied", **args)
                self.assertEqual(initial, snapshot(root, home))
                grant(root, home, "test.publish")
                second = await execute(client, "test.publish_preview", **preview_args)
                self.assertEqual(second["expected"], preview["expected"])
                grant(root, home)
                before = snapshot(root, home)
                await rejected(client, "test.publish", "access_denied", **args)
                self.assertEqual(before, snapshot(root, home))
                grant(root, home, "test.publish")
                written = await execute(client, "test.publish", **args)
                self.assertTrue(written["written"])
                result = await asyncio.to_thread(
                    cli,
                    SOURCE,
                    root,
                    home,
                    "test",
                    "report",
                    "--change",
                    "retry-save",
                    "--source",
                    "published",
                    "--build",
                    "build-18",
                )
                self.assertFalse(result["authorized"])
                self.assertEqual(result["counts"], preview["counts"])
                await rejected(client, "test.publish", "publication_conflict", **args)
        for group, key, legacy in [
            ("import", "test.import", "test_record.import"),
            ("A1", "move.apply", "move_apply"),
        ]:
            with project(group, SOURCE) as (root, home, variables):
                grant(root, home, "test.publish")
                async with connect(root, SOURCE, home) as (client, _):
                    if group == "A1":
                        plan = await execute(
                            client, "move.preview", **CASES["move_preview"]["args"]
                        )
                        variables["move"] = plan["version"]
                    args = expand(CASES[legacy]["args"], variables)
                    before = snapshot(root, home)
                    await rejected(client, key, "access_denied", **args)
                    self.assertEqual(snapshot(root, home), before)

    async def test_failed_step_has_same_id_in_sheet_assignment_and_retest(self):
        with project("record", SOURCE) as (root, home, variables):
            grant(root, home, "test.record")
            path = root / "qa.json"
            doc = json.loads(path.read_text())
            attempt = doc["attempts"][0]
            attempt.update(
                status="failed",
                defect="bug-1",
                steps=[
                    {
                        "id": "save",
                        "status": "passed",
                        "observed": "Saved",
                        "proof": "first",
                    },
                    {
                        "id": "retry",
                        "status": "failed",
                        "observed": "Two rows",
                        "proof": "second",
                        "defect": "bug-1",
                    },
                ],
            )
            attempt.pop("reason")
            path.write_text(json.dumps(doc))
            await asyncio.to_thread(git_snapshot, root)
            edit = root / "server/store/write"
            edit.parent.mkdir(parents=True)
            edit.touch()
            async with connect(root, SOURCE, home) as (client, _):
                params = {"change": "retry-save", "case": "Q01"}
                sheet = await execute(
                    client, "test.render", **params, recipient="human"
                )
                assignment = await execute(
                    client, "test.render", **params, recipient="agent"
                )
                (card,) = assignment["cards"]
                self.assertIn(card["case_revision"], sheet["markdown"])
                self.assertEqual(sheet["revision"], assignment["revision"])
                for step in card["steps"]:
                    self.assertIn(step["id"], sheet["markdown"])
                stored = await execute(
                    client,
                    "test.record",
                    **expand(CASES["test_record.record"]["args"], variables),
                )
                self.assertTrue(stored["trusted"])
                self.assertEqual(stored["first_unchecked"], "retry")
                status = await execute(
                    client,
                    "test.report",
                    change="retry-save",
                    build="build-18",
                    source="local",
                )
                self.assertEqual(status["counts"]["failed"], 1)
                self.assertEqual(
                    status,
                    await asyncio.to_thread(
                        cli,
                        SOURCE,
                        root,
                        home,
                        "test",
                        "report",
                        "--source",
                        "local",
                        "--build",
                        "build-18",
                        "--change",
                        "retry-save",
                    ),
                )
                before = snapshot(root, home)
                repeat = await execute(
                    client,
                    "test.retest",
                    **{**CASES["test_query.retest"]["args"], "run_id": doc["run_id"]},
                )
                self.assertEqual(
                    (repeat["defect"], repeat["step_id"], repeat["status"]),
                    ("bug-1", "retry", "open"),
                )
                self.assertIn("Q01", [item["check_id"] for item in repeat["repeat"]])
                self.assertEqual(before, snapshot(root, home))

    async def test_sync_applies_one_preview(self):
        with project("sync", SOURCE) as (root, home, _):
            grant(root, home, "test.sync")
            args = CASES["test_query.sync"]["args"]
            async with connect(root, SOURCE, home) as (client, _):
                before = snapshot(root, home)
                plan = await execute(client, "test.sync_preview", **args)
                self.assertEqual(before, snapshot(root, home))
                saved = await execute(
                    client, "test.sync", **args, revision=plan["revision"]
                )
                self.assertEqual(plan["changed"], saved["changed"])
                result = await asyncio.to_thread(
                    cli, SOURCE, root, home, "test", "plan", "--change", "retry-save"
                )
                self.assertEqual(result["revision"], saved["package_revision"])
                stable = await execute(client, "test.sync_preview", change="retry-save")
                self.assertEqual(stable["changed"], [])
