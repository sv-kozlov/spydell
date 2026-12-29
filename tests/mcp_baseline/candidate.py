"""Portable stdio collection for the four-tool server."""

import asyncio
import json
import re
import subprocess
from functools import partial
from itertools import groupby
from unittest.mock import patch

from spydell import mcp_access
from spydell.state import Project
from tests.test_mcp_writes_guard import configure

from .fixtures import project
from .replay import (
    HERE,
    body,
    check,
    cli,
    connect,
    exercise,
    expand,
    invoke,
    list_pages,
    matches,
    prepare_versions,
    request,
    snapshot,
    verify_write,
)

SOURCE = HERE.parents[1]
CASES = {row["call"]: row for row in json.loads((HERE / "cases.json").read_text())}


def git_snapshot(root):
    for args in (
        ["init", "-q"],
        ["add", "."],
        [
            "-c",
            "user.name=QA",
            "-c",
            "user.email=qa@example.org",
            "commit",
            "-qm",
            "fixture",
        ],
    ):
        subprocess.run(["git", *args], cwd=root, check=True, timeout=10)


def grant(root, home, *keys):
    with patch.dict("os.environ", HOME=str(home)):
        scope = Project(root)
        configure(scope, keys)
        with mcp_access.locked(scope) as policy:
            check(not policy.error, policy.error)


def error_matches(response, row):
    text = response.content[0].text
    if text == row["error"]:
        return True
    # Only argument validation may change its envelope. In particular,
    # access_denied is never a substitute for a conflict or a failed trust check.
    if not (
        row["error"].startswith("Input validation error:")
        or row["error"] == "Недопустимый идентификатор"
        or row["key"] in ("questions", "test.inventory", "test.status")
        or (row["key"], row["error"]) in {
            ("test.report", "source: invalid value"),
            ("test.render", "format"),
            ("test.publish_preview", "selection.incomplete: invalid value"),
        }
    ):
        return False
    try:
        diagnostic = json.loads(text)
    except ValueError:
        return False
    return (
        diagnostic.get("code") == "invalid_arguments"
        and diagnostic.get("operation") == row["key"]
        and bool(diagnostic.get("field"))
    )


async def execute(client, key, **args):
    return body(
        await client.call_tool("execute", {"operation": key, "arguments": args})
    )


PUBLIC = {"ask", "execute", "show_interview", "test_run"}


async def new_routes(client, root, home):
    pages = await list_pages(client)
    tools = [t for page in pages for t in page["tools"]]
    check(
        len(tools) == 4 and {t["name"] for t in tools} == PUBLIC,
        [t["name"] for t in tools],
    )
    for tool in tools:
        hints = tool["annotations"]
        name = tool["name"]
        check(hints["readOnlyHint"] is (name in {"ask", "show_interview"}), name)
        check(hints["openWorldHint"] is (name == "test_run"), name)
    before = snapshot(root, home)

    async def catalog(**params):
        return await client.call_tool("ask", {"source": "catalog", **params})

    check(
        (await catalog(operation="absent")).isError, "accepted an unknown catalog key"
    )
    query = body(await catalog(question="сохранить протокол тестирования"))
    keys = {item["operation"] for item in query["items"]}
    check({"test.publish_preview", "test.publish"} <= keys, keys)
    for key in [
        "test.publish_preview",
        "test.publish",
        "test.sync_preview",
        "test.sync",
    ]:
        contract = body(await catalog(operation=key))
        check(contract["operation"] == key and contract["contract"], key)
        check(
            contract["effect"] == ("read" if key.endswith("_preview") else "write"), key
        )
        if key.startswith("test.publish"):
            check(
                ("expected" in contract["schema"]["required"])
                == (key == "test.publish"),
                key,
            )
    summary = await execute(client, "summary", change="records", build="red")
    matches(
        summary,
        {
            "build": "red",
            "change": "records",
            "progress/remaining": 2,
            "authorized": False,
        },
    )
    check(
        (
            await client.call_tool(
                "execute", {"operation": "summary", "arguments": {"change": "records"}}
            )
        ).isError,
        "summary without build",
    )
    check(snapshot(root, home) == before, "catalog or summary modified project state")


async def check_removed(client, call, row, variables, root, home, removed):
    name = row["call"].split(".")[0]
    if name in PUBLIC or name in removed:
        return
    before = snapshot(root, home)
    await prepare_versions(call, row, variables)
    args = expand(row["args"], variables)
    for compact in (False, True):
        _, payload = request(row, args, compact=compact)
        result = await client.call_tool(name, payload)
        error = result.content[0].text
        check(
            result.isError
            and any(
                marker in error.lower()
                for marker in ("unknown_tool", "unknown_operation", "unknown tool")
            ),
            (name, error),
        )
    check(before == snapshot(root, home), f"removed tool {name} changed state")
    removed.add(name)


def candidate_effect(command, root, key, result, variables):
    if key != "bundle_create":
        return verify_write(command, root, key, result, variables)
    requirement, task, qa = result["resources"]
    stable = requirement["scenario_id"]
    check(re.fullmatch(r"SC-[0-9a-f]{16}", stable), stable)
    for resource in (requirement, task, qa):
        check(resource["id"] in (root / resource["path"]).read_text(), key)
    title = f"{stable} New scenario"
    check(f"#### Scenario: {title}" in (root / requirement["path"]).read_text(), key)
    check(f"| {title} |" in (root / qa["path"]).read_text(), key)
    matrix = root / "openspec/changes/demo/acceptance/spec-matrix.md"
    check(f"| core | T10 New result | {title} | — | Q13 | 1.9 |" in matrix.read_text(), key)


async def collection(keys, *, full=False):
    removed = set()
    builds = set()
    selected = [row for row in CASES.values() if row["key"] in keys]
    check(len(selected) == len(keys), "unknown or duplicated operation")

    def fixture(row):
        return row["fixture"]

    for name, rows in groupby(sorted(selected, key=fixture), key=fixture):
        with project(name, SOURCE) as (root, home, variables):
            async with connect(root, SOURCE, home) as (client, info):
                call = partial(invoke, client, CASES, compact=True)
                if full:
                    builds.add(info.serverInfo.version)
                    if name == "A":
                        await new_routes(client, root, home)
                for row in rows:
                    if row["effect"] == "write":
                        rule = row["key"]
                        if rule == "resource_edit":
                            rule = "resource_edit.update.task"
                        grant(root, home, rule)
                    if full:
                        print(row["key"], flush=True)
                        await check_removed(
                            client, call, row, variables, root, home, removed
                        )
                    await exercise(
                        call,
                        partial(cli, SOURCE, root, home),
                        root,
                        home,
                        row,
                        variables,
                        error_matches=error_matches,
                        verify_effect=candidate_effect,
                    )

    if full:
        check(len(removed) == 10 and len(builds) == 1, (removed, builds))
        print(
            f"{builds.pop()}: 39 pairs, catalog + summary, rejected {len(removed)} retired names"
        )


def run_cases(keys):
    asyncio.run(collection(keys))


async def rejected(client, key, reason, **args):
    response = await client.call_tool("execute", {"operation": key, "arguments": args})
    check(
        response.isError and reason in response.content[0].text, (key, response.content)
    )


if __name__ == "__main__":
    check(len(CASES) == 39, "incomplete baseline")
    asyncio.run(collection({row["key"] for row in CASES.values()}, full=True))
