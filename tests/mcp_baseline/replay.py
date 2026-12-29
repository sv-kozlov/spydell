"""Replay the frozen public calls against dbc3cfc. See README.md."""

import asyncio
import hashlib
import json
import os
import sys
import tempfile
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent


@asynccontextmanager
async def connect(root, source, home):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-B", "-m", "spydell", "--root", str(root), "mcp"],
        cwd=str(source),
        env={
            "HOME": str(home),
            "PATH": os.environ["PATH"],
            "SPYDELL_TEST_HOME": str(home),
            "OPENSPEC_TELEMETRY": "0",
            "DO_NOT_TRACK": "1",
        },
    )
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        info = await client.initialize()
        yield client, info


async def list_pages(client):
    pages, cursor = [], None
    while True:
        page = await client.list_tools(cursor=cursor)
        pages.append(page.model_dump(mode="json", by_alias=True, exclude_none=True))
        cursor = page.nextCursor
        if not cursor:
            return pages
        if any(previous.get("nextCursor") == cursor for previous in pages[:-1]):
            raise ValueError("Repeated tools/list cursor")


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def verify_pages(pages):
    import tiktoken

    for package, pin in {
        "mcp": "1.30.0",
        "pydantic": "2.14.4",
        "tiktoken": "0.14.0",
    }.items():
        check(version(package) == pin, f"Expected {package}=={pin}")
    tools = [tool for page in pages for tool in page["tools"]]
    array = json.dumps(tools, ensure_ascii=False, separators=(",", ":"))
    size = len(array.encode()), len(tiktoken.get_encoding("o200k_base").encode(array))
    check(size == (19950, 4850), f"Baseline changed: {size}")
    check(
        json.dumps(pages) == json.dumps(json.loads((HERE / "pages.json").read_text())),
        "tools/list changed",
    )
    print(f"{len(tools)} tools, {size[0]} bytes, {size[1]} tokens", flush=True)


def snapshot(root, home):
    # The existing server may create a coordination lock even on rejection.
    return {
        (place, str(p.relative_to(place))): hashlib.sha256(p.read_bytes()).digest()
        for place in (root, home)
        for p in place.rglob("*")
        if p.is_file()
        and ".git" not in p.parts
        and str(p.relative_to(place)) != "docs/.spydell/.resources.lock"
    }


def expand(data, variables):
    if isinstance(data, dict):
        return {k: expand(v, variables) for k, v in data.items()}
    if isinstance(data, str) and data.startswith("$"):
        return variables[data[1:]]
    return data


def matches(data, fields):
    for path, expected in fields.items():
        value = data
        for key in path.split("/"):
            value = value[int(key)] if isinstance(value, list) else value[key]
        check(
            type(value) is type(expected) and value == expected,
            f"{path}: {value!r} != {expected!r}",
        )


def request(row, args, *, compact):
    """Build either wire request after expanding the fixture variables."""
    name, _, op = row["call"].partition(".")
    if compact and name not in ("ask", "test_run", "show_interview"):
        return "execute", {"operation": row["key"], "arguments": args}
    return name, {"operation": op, **args} if op else args


async def invoke(client, cases, key, args, *, compact=False):
    return await client.call_tool(*request(cases[key], args, compact=compact))


def body(response):
    check(not response.isError, response.content)
    return response.structuredContent or json.loads(response.content[0].text)


async def prepare_versions(call, row, variables):
    key = row["call"]
    args = row["args"]
    if key == "move_apply":
        preview = body(await call("move_preview", {"request": args["request"]}))
        variables["move"] = preview["version"]
    if key == "execute.resource_edit":
        dest = {k: args["resource"][k] for k in ("kind", "path", "id")}
        preview = body(
            await call(key, {"change": "demo", "resource": dict(dest, mode="read")})
        )
        variables["edit"] = preview["revision"]
    if key in ("test_record.publish", "test_record.sync"):
        field = "expected" if key.endswith("publish") else "revision"
        query = expand({k: v for k, v in args.items() if k != field}, variables)
        preview = body(await call(key.replace("test_record", "test_query"), query))
        variables[args[field][1:]] = preview[field]
        if field == "expected":
            variables["preview"] = preview["preview"]


def cli(source, root, home, *args):
    import subprocess

    result = subprocess.run(
        [sys.executable, "-B", "-m", "spydell", "--root", str(root), *args],
        check=False,
        cwd=source,
        text=True,
        capture_output=True,
        timeout=40,
        env={
            "HOME": str(home),
            "PATH": os.environ["PATH"],
            "SPYDELL_TEST_HOME": str(home),
            "OPENSPEC_TELEMETRY": "0",
            "DO_NOT_TRACK": "1",
        },
    )
    check(result.returncode in (0, 1) and result.stdout, result.stderr)
    return json.loads(result.stdout)


def verify_read(command, row, args):
    key = row["call"]
    if key == "ask":
        result = command("ask", args["question"])
    else:
        name, _, op = key.partition(".")
        argv = {"execute": ["check", op], "test_query": ["test", op]}.get(
            name, [name.replace("_", "-")]
        )
        with tempfile.TemporaryDirectory() as tmp:
            for field, value in args.items():
                option = "--" + field.replace("_", "-")
                if field in ("left", "right", "request"):
                    path = Path(tmp) / field
                    path.write_text(json.dumps(value))
                    value = str(path)
                elif field == "plan":
                    value = json.dumps(value)
                elif field == "paths":
                    option, value = "--path", value[0]
                argv.extend([option, value])
            result = command(*argv)
    matches(result, row["expect"])


def verify_write(command, root, key, result, variables):
    def contains(path, text):
        check(text in (root / path).read_text(), f"{text} missing in {path}")

    demo = "openspec/changes/demo/"
    acceptance = "openspec/changes/retry-save/acceptance/"
    if key == "execute.questions":
        check((root / result["map"]).read_text().count("Repeat?") == 1, key)
        contains(result["map"], "R2_Q12")
    elif key == "execute.resource":
        contains(demo + "tasks.md", "1.8")
        contains(demo + "tasks.md", "Produce a result.")
    elif key == "execute.resource_edit":
        contains(demo + "tasks.md", "Revised")
    elif key == "bundle_create":
        contains(
            demo + "acceptance/spec-matrix.md",
            "| core | T10 New result | New scenario | — | Q13 | 1.9 |",
        )
        for item in result["resources"]:
            contains(item["path"], item["id"])
    elif key == "init":
        for path in [*result["created"], ".gitignore"]:
            check((root / path).stat().st_size, path)
    elif key == "transaction_recover":
        for name in ("a", "b"):
            check((root / demo / f"{name}.md").read_text() == name + "\n", name)
        check(not (root / "docs/.spydell/.transaction.json").exists(), key)
        contains("docs/unrelated.md", "Keep this change.")
    elif key == "move_apply":
        contains(result["destination"], "### Requirement: T10")
        check("### Requirement: T10" not in (root / result["source"]).read_text(), key)
        contains("docs/notes.md", result["inbound"][0]["new"])
    elif key == "test_record.publish":
        check(
            json.loads((root / acceptance / "results.json").read_text())
            == variables["preview"],
            key,
        )
    elif key == "test_record.sync":
        contains(acceptance + "qa-plan.md", 'id="qa-q01"')
        contains(acceptance + "testing.yaml", "projection_digest")
    elif key in ("test_record.reconcile", "test_run"):
        status = command(
            "test",
            "status",
            "--change",
            "retry-save",
            "--request-id",
            result["request_id"],
        )
        matches(
            status, {field: result[field] for field in ("run_id", "state", "cleanup")}
        )
    elif key in ("test_record.import", "test_record.record"):
        status = command(
            "test", "status", "--change", "retry-save", "--build", "build-18"
        )
        matches(status, {"attempts": result["attempts"]})
        if key == "test_record.record":
            matches(status, {"counts/blocked": 1})
    else:
        raise ValueError(key)


def original_error(response, row):
    return response.content[0].text == row["error"]


async def exercise(
    call, command, root, home, row, variables, *, error_matches=original_error, verify_effect=verify_write
):
    key = row["call"]
    before = snapshot(root, home)
    await prepare_versions(call, row, variables)
    rejected = await call(key, expand(row["reject"], variables))
    check(
        rejected.isError and error_matches(rejected, row),
        (key, rejected.content),
    )
    check(snapshot(root, home) == before, f"{key} changed state on rejection")
    args = expand(row["args"], variables)
    if key == "test_run":
        check(
            (await call(key, {**args, "operation": "review"})).isError,
            "Q60: review through test_run",
        )
        check(snapshot(root, home) == before, "Q60: unexpected run")
    response = await call(key, args)
    result = body(response)
    matches(result, row["expect"])
    if row["effect"] == "read":
        check(snapshot(root, home) == before, f"{key} changed state on read")
        if key == "config_check":
            matches(result, {"root": str(root), "planning": str(root)})
        elif key == "show_interview":
            check(
                "№17" in response.content[0].text
                and "Что учесть?" in response.content[0].text,
                key,
            )
        else:
            verify_read(command, row, args)
    else:
        check(snapshot(root, home) != before, f"{key} did not change state")
        verify_effect(command, root, key, result, variables)
        retries = {
            "execute.questions": {"created": False, "id": "R2_Q12"},
            "execute.resource": {"created": False, "id": "1.8"},
            "bundle_create": {"changed": []},
            "test_record.import": {"result": "duplicate"},
            "test_run": {"run_id": result.get("run_id"), "replayed": True},
        }
        if key in retries:
            after = snapshot(root, home)
            matches(body(await call(key, args)), retries[key])
            if key not in ("test_record.import", "test_run"):
                check(snapshot(root, home) == after, f"{key} duplicated a write")


async def collect(source):
    from functools import partial
    from itertools import groupby

    from fixtures import project

    with project("C", source) as (root, home, _):
        async with connect(root, source, home) as (client, info):
            check(info.serverInfo.version == BUILD, info.serverInfo)
            pages = await list_pages(client)
            verify_pages(pages)
            check(await list_pages(client) == pages, "Q60: changed tools/list")
            card = next(
                t for p in pages for t in p["tools"] if t["name"] == "show_interview"
            )
            uri = card["_meta"]["ui"]["resourceUri"]
            resource = (await client.read_resource(uri)).contents[0]
            check(resource.mimeType == "text/html;profile=mcp-app", uri)
            before = snapshot(root, home)
            for name, args in [("review", {}), ("execute", {"operation": "review"})]:
                check((await client.call_tool(name, args)).isError, name)
            check(snapshot(root, home) == before, "Q60: review changed state")
    rows = json.loads((HERE / "cases.json").read_text())
    wire = {
        tool["name"] + ("." + op if op else "")
        for page in pages
        for tool in page["tools"]
        for op in tool["inputSchema"]["properties"]
        .get("operation", {})
        .get("enum", [None])
    }
    check(
        len(rows) == len(wire) == 39 and {row["call"] for row in rows} == wire,
        "incomplete baseline",
    )
    cases = {row["call"]: row for row in rows}
    for name, group in groupby(
        sorted(rows, key=lambda x: x["fixture"]), key=lambda x: x["fixture"]
    ):
        with project(name, source) as (root, home, variables):
            async with connect(root, source, home) as (client, info):
                check(info.serverInfo.version == BUILD, info.serverInfo)
                for row in group:
                    print(row["call"], flush=True)
                    await exercise(
                        partial(invoke, client, cases),
                        partial(cli, source, root, home),
                        root,
                        home,
                        row,
                        variables,
                    )
    print("39 accepted, 39 rejected")


BUILD = "0.11.1+3d9c32b8e9b6afb59ace85ee514a79ae9f4f9d5faa640a1fbf7f36446399c060"
if __name__ == "__main__":
    source = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(source))
    asyncio.run(collect(source))
