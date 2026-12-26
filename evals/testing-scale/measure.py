"""Compare a fixed assignment across growing catalogs, offline."""

import argparse
import asyncio
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import tomllib
from importlib.metadata import version
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tests.test_testing_launch_cli import LaunchCLI


def prepare(p, size):
    p.catalog["suites"]["quick"] = ["records/retry"]
    p.save()  # Pin only the active slice.
    p.args["revision"] = p.profile["revision"] = p.query()["revision"]
    p.adapter()
    (p.root / "foreign-proof.log").write_text("FOREIGN_PROOF_CONTENT")
    p.run_doc.update(
        revision=p.args["revision"],
        build="older-build",
        attempts=p.run_doc["attempts"][:1],
    )
    p.run_doc["attempts"][0].update(proof="foreign-proof.log", check_id="test_item_1")
    (p.root / "older.json").write_text(json.dumps(p.run_doc))
    earlier = dict(p.run_doc, run_id="other-check", build=p.build, revision="earlier")
    (p.root / "earlier.json").write_text(json.dumps(earlier))
    for i in range(1, size):
        component = f"item{i}"
        p.catalog["components"][component] = {
            "paths": [component],
            "consumers": "complete",
        }
        p.catalog["rules"]["other/" + component] = {
            "components": [component],
            "surfaces": ["internal"],
            "risk": "ordinary",
            "reason": "unrelated",
            "checks": [f"test_item_{i}"],
        }
    catalog = p.qa / "testing.yaml"
    catalog.write_text(json.dumps(p.catalog, ensure_ascii=False, separators=(",", ":")))
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "scale"]):
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=QA",
                "-c",
                "user.email=qa@example.org",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=p.root,
            check=True,
            env={"PATH": os.environ["PATH"], "HOME": str(p.home)},
        )
    (p.root / "server/store").mkdir(parents=True)
    (p.root / "server/store/save").touch()
    return catalog.stat().st_size


def check(condition, message):
    if not condition:
        raise ValueError(message)


async def measure(p, size, transport):
    log = p.home / transport
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(p.home),
        "SPYDELL_TEST_HOME": str(p.home),
        "SCALE_LOG": str(log),
    }
    cmd = ["-B", str(Path(__file__).with_name("probe.py")), "--root", str(p.root)]
    elapsed, providers, attachments, sizes, foreign_runs = {}, {}, {}, {}, {}

    async def request(name, operation, **args):
        args.update(change=p.change)
        start = time.perf_counter()
        if transport == "cli":
            flags = [
                x for k, v in args.items() for x in ("--" + k.replace("_", "-"), v)
            ]
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, *cmd, "test", operation, *flags],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            check(not result.returncode, result.stderr)
            response = json.loads(result.stdout)
        else:
            result = await client.call_tool(
                "execute", {"operation": "test." + operation + ("_preview" if operation in ("sync","publish") else ""), "arguments": args}
            )
            check(not result.isError, result.content)
            response = json.loads(result.content[0].text)
        elapsed[name] = round(1000 * (time.perf_counter() - start), 3)
        sizes[name] = len(
            json.dumps(response, ensure_ascii=False, separators=(",", ":")).encode()
        )
        events = log.read_text().splitlines()
        providers[name] = events.count("provider") - sum(providers.values())
        attachments[name] = events.count("attachment") - sum(attachments.values())
        if operation != "import":
            foreign_runs[name] = events.count("foreign_run") - sum(
                foreign_runs.values()
            )
        check(not providers[name] and not attachments[name], name)
        return response

    async def scenario():
        if transport == "cli":
            imported = await request(
                "import",
                "import",
                source="ci",
                path="older.json",
                build="older-build",
                revision=p.args["revision"],
            )
            check(imported["result"] == "stored", "import")
            earlier = await request(
                "import_earlier",
                "import",
                source="ci",
                path="earlier.json",
                build=p.build,
                revision=p.args["revision"],
            )
            check(earlier["result"] == "stored", "import_earlier")
        plan = await request("cold_plan", "plan")
        check(plan == await request("repeat_plan", "plan"), "unstable plan")
        selected = [r["check_id"] for r in plan["obligations"]]
        check(selected == ["Q01", "test_retry_e2e"] and not plan["gaps"], "selection")
        changed = await request("plan_change", "plan", view="change")
        check(
            changed["obligations"] == plan["obligations"] and not changed["gaps"],
            "changed selection",
        )
        check(
            changed["affected"]
            == {"records/retry": ["server/store/save", "store", "records"]},
            "impact",
        )
        card = await request("render", "render", recipient="agent", suite="regression")
        check([c["check_id"] for c in card["cards"]] == ["Q01"], "assignment")
        for key in ("Q01", "test_retry_e2e"):
            check(
                {"suite:regression", "suite:release", "suite:quick"}
                <= set(plan["reasons"][key]),
                "lost suite",
            )
        if transport == "cli":
            inventory = await request("inventory", "inventory")
            check(
                len(inventory["checks"]) == size
                and list(inventory["affected"]) == ["records/retry"],
                "inventory",
            )
            run = await request("run", "run", **p.args)
            check(run["state"] == "completed" and run["attempts"] == 2, run)
        status = await request("status", "status", build=p.build, source="local")
        report = await request("report", "report", build=p.build, source="local")
        check(
            status["complete"]
            and status["counts"]["passed"] == 2
            and status["counts"] == report["counts"],
            "report",
        )
        check(
            "FOREIGN_PROOF_CONTENT"
            not in json.dumps([plan, changed, card, status, report]),
            "foreign content",
        )
        return plan, changed, card, status, report

    if transport == "cli":
        result = await scenario()
    else:
        params = StdioServerParameters(
            command=sys.executable, args=[*cmd, "mcp"], env=env
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            result = await scenario()
    events = log.read_text().splitlines()
    check("provider" not in events and "attachment" not in events, "unexpected access")
    peak = max(int(v.split()[1]) for v in events if v.startswith("rss "))
    for event in events:
        if event.startswith("stage "):
            _, name, value = event.split()
            elapsed[name] = round(elapsed.get(name, 0) + float(value), 3)
    return result, {
        "ms": elapsed,
        "response_bytes": sizes,
        "peak_rss_bytes": peak,
        "providers": providers,
        "attachments": attachments,
        "foreign_runs": foreign_runs,
    }


async def sample(size):
    p = LaunchCLI()
    try:
        p.setUp()
        length = prepare(p, size)
        first, cli = await measure(p, size, "cli")
        second, mcp = await measure(p, size, "mcp")
        check(first == second, "CLI/MCP mismatch")
        for channel, metrics in (("cli", cli), ("mcp", mcp)):
            reads = metrics["foreign_runs"]
            check(not any(reads.values()), f"{channel} decoded unrelated runs: {reads}")
        plan, _, _, _, report = first
        return {
            "cases": size,
            "counts": report["counts"],
            "catalog_bytes": length,
            "cli": cli,
            "mcp": mcp,
            "methods": [r["method"] for r in plan["obligations"]],
            "suites": [
                r.removeprefix("suite:")
                for r in plan["reasons"]["Q01"]
                if r.startswith("suite:")
            ],
            "selected": [r["check_id"] for r in plan["obligations"]],
            "assignment_bytes": cli["response_bytes"]["render"],
        }
    finally:
        p.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", type=int, nargs="*", default=[100, 1000, 10000])
    args = parser.parse_args()
    if min(args.sizes) < 2:
        parser.error("at least two cases required")
    source = hashlib.sha256()
    for path in sorted((ROOT / "spydell").rglob("*.py")):
        source.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        source.update(hashlib.sha256(path.read_bytes()).digest())
    result = {
        "spydell_version": tomllib.loads((ROOT / "pyproject.toml").read_text())[
            "project"
        ]["version"],
        "spydell_sha256": source.hexdigest(),
        "system": platform.platform(),
        "python": platform.python_version(),
        "mcp": version("mcp"),
        "yaml": version("PyYAML"),
        "profile": "local_synthetic",
        "samples": [asyncio.run(sample(n)) for n in args.sizes],
    }
    check(
        len({s["assignment_bytes"] for s in result["samples"]}) == 1, "assignment grew"
    )
    print(json.dumps(result, indent=2))
