"""Public MCP document operations on private copies."""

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
from tests.mcp_baseline.replay import cli, connect, snapshot


class Writes(unittest.TestCase):
    def test_document_effects(self):
        run_cases(
            {
                "questions",
                "resource",
                "resource_edit",
                "project.init",
                "bundle.create",
                "transaction.recover",
                "move.preview",
                "move.apply",
            }
        )


class Conflicts(unittest.IsolatedAsyncioTestCase):
    async def test_lost_batch_answer(self):
        with project("A", SOURCE) as (root, home, _):
            grant(root, home, "questions")
            path = "docs/.spydell/work/map.md"
            batch = {
                "paths": [path],
                "questions": [{"text": "Retry?"}, {"text": "Reopen?"}],
            }
            async with connect(root, SOURCE, home) as (client, _):
                await execute(client, "questions", **batch)
            saved = (root / path).read_bytes()
            async with connect(root, SOURCE, home) as (client, _):
                reply = await execute(client, "questions", **batch)
                self.assertEqual(
                    [(q["id"], q["created"]) for q in reply["questions"]],
                    [("R2_Q12", False), ("R2_Q13", False)],
                )
                self.assertEqual(saved, (root / path).read_bytes())
                next_item = await execute(
                    client, "questions", paths=[path], question="Finish?"
                )
                self.assertEqual(next_item["number"], 14)

    async def test_other_client_wins(self):
        with project("A", SOURCE) as (root, home, _):
            grant(root, home, "resource_edit.update.task")
            path = "openspec/changes/records/tasks.md"
            resource = {"kind": "task", "id": "1.1", "path": path, "mode": "read"}
            args = {"change": "records", "resource": resource}
            async with (
                connect(root, SOURCE, home) as (a, _),
                connect(root, SOURCE, home) as (b, _),
            ):
                first = await execute(a, "resource_edit", **args)
                self.assertEqual(first, await execute(b, "resource_edit", **args))

                def update(text):
                    return {
                        **args,
                        "resource": {
                            **resource,
                            "mode": "update",
                            "revision": first["revision"],
                            "replacements": [{"old": "Retry.", "new": text}],
                        },
                    }

                before = (root / path).read_text()
                await execute(b, "resource_edit", **update("Kept."))
                winner = (root / path).read_text()
                self.assertIn("Kept. Depends on none.", winner)
                self.assertEqual(winner.splitlines()[1:], before.splitlines()[1:])
                await rejected(a, "resource_edit", "изменилась", **update("Lost."))
                self.assertEqual((root / path).read_text(), winner)
                current = await asyncio.to_thread(
                    cli,
                    SOURCE,
                    root,
                    home,
                    "check",
                    "resource_edit",
                    "--change",
                    "records",
                    "--resource",
                    json.dumps(resource),
                )
                self.assertEqual(current, await execute(a, "resource_edit", **args))
                self.assertNotEqual(first["revision"], current["revision"])

    async def test_changed_destination_and_pending_transaction(self):
        with project("A1", SOURCE) as (root, home, _):
            grant(root, home, "move.apply")
            args = CASES["move_preview"]["args"]
            async with connect(root, SOURCE, home) as (client, _):
                preview = await execute(client, "move.preview", **args)
                target = root / preview["destination"]
                target.write_text(target.read_text() + "Unrelated edit.\n")
                before = snapshot(root, home)
                await rejected(
                    client,
                    "move.apply",
                    "изменились",
                    version=preview["version"],
                    **args,
                )
                self.assertEqual(snapshot(root, home), before)
        with project("A2", SOURCE) as (root, home, _):
            grant(root, home, "transaction.recover", "questions")
            async with connect(root, SOURCE, home) as (client, _):
                before = snapshot(root, home)
                await rejected(
                    client,
                    "questions",
                    "transaction_recover",
                    paths=["docs/.spydell/work/map.md"],
                    question="Wait?",
                )
                self.assertEqual(snapshot(root, home), before)
                result = await execute(client, "transaction.recover")
                self.assertEqual(result["recovered"], ["openspec/changes/demo/a.md"])
                second = await asyncio.to_thread(
                    cli, SOURCE, root, home, "transaction-recover"
                )
                self.assertEqual(second["recovered"], [])
                self.assertEqual(
                    (root / "docs/unrelated.md").read_text(), "Keep this change.\n"
                )

    async def test_init_preserves_owner_text_and_repeated_bundle_has_same_ids(self):

        with project("C", SOURCE) as (root, home, _):
            grant(root, home, "project.init")
            async with connect(root, SOURCE, home) as (client, _):
                first = await execute(client, "project.init")
                product = root / first["product_map"]
                product.write_text(product.read_text() + "\nOwner change.\n")
                before = snapshot(root, home)
                again = await execute(client, "project.init")
                self.assertEqual(again["created"], [])
                self.assertEqual(before, snapshot(root, home))
        with project("bundle", SOURCE) as (root, home, _):
            await asyncio.to_thread(git_snapshot, root)
            grant(root, home, "bundle.create")
            async with connect(root, SOURCE, home) as (client, _):
                args = CASES["bundle_create"]["args"]
                created = await execute(client, "bundle.create", **args)
                ids = await execute(client, "ids.export")
                repeated = await execute(client, "bundle.create", **args)
                self.assertEqual(
                    [x["id"] for x in created["resources"]],
                    [x["id"] for x in repeated["resources"]],
                )
                self.assertEqual(repeated["changed"], [])
                after = await execute(client, "ids.export")
                self.assertEqual(ids, after)
                self.assertTrue(ids["complete"], ids["issues"])
                self.assertEqual(len(ids["records"]), 3)
                comparison = await execute(client, "ids.compare", left=ids, right=after)
                self.assertTrue(comparison["complete"])
                self.assertEqual(comparison["conflicts"], [])
                self.assertEqual(
                    ids, await asyncio.to_thread(cli, SOURCE, root, home, "ids-export")
                )
