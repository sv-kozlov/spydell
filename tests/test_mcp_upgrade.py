"""Offline plugin cutover. Supply SPYDELL_UPGRADE_BASE and SPYDELL_UPGRADE_WHEELS.

Run the local Codex CLI and uv in a network-disabled sandbox. Writable state
belongs to disposable test homes.
"""

import asyncio
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path

from tests.mcp_baseline.candidate import (
    CASES,
    PUBLIC,
    execute,
    git_snapshot,
    grant,
    rejected,
)
from tests.mcp_baseline.fixtures import project
from tests.mcp_baseline.replay import HERE, body, list_pages, snapshot

ROOT = HERE.parents[1]
BASE = os.environ.get("SPYDELL_UPGRADE_BASE")
WHEELS = os.environ.get("SPYDELL_UPGRADE_WHEELS")
OLD = {
    tool["name"]
    for page in json.loads((HERE / "pages.json").read_text())
    for tool in page["tools"]
}


class EntryPoint(unittest.TestCase):
    def test_one_mcp_entry_point(self):
        codex = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(codex["mcpServers"], "./.mcp.json")
        self.assertEqual(
            set(json.loads((ROOT / codex["mcpServers"]).read_text())["mcpServers"]),
            {"spydell"},
        )


@unittest.skipUnless(
    BASE and WHEELS, "requires offline plugin bundles and local wheels"
)
class Upgrade(unittest.TestCase):
    def call(self, *args, cwd=None):
        result = subprocess.run(
            args,
            cwd=cwd or self.work,
            env=self.env,
            check=False,
            text=True,
            capture_output=True,
            timeout=90,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        return result.stdout

    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.work = folder / "work"
        self.work.mkdir()
        self.home = folder / "home"
        self.home.mkdir(mode=0o700)
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.home),
            "TMPDIR": str(folder),
            "CODEX_HOME": str(self.home / ".codex"),
            "UV_CACHE_DIR": str(folder / "uv"),
            "UV_NO_CONFIG": "1",
            "UV_DEFAULT_INDEX": self.work.as_uri(),
            "UV_FIND_LINKS": str(Path(WHEELS).resolve(strict=True)),
            "UV_PYTHON_DOWNLOADS": "never",
            "UV_PYTHON_PREFERENCE": "only-system",
            "DISABLE_TELEMETRY": "1",
            "OPENSPEC_TELEMETRY": "0",
            "DO_NOT_TRACK": "1",
            "GIT_CONFIG_NOSYSTEM": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        Path(self.env["CODEX_HOME"]).mkdir(mode=0o700)
        self.market = folder / "market"

    def install(self, source):
        updating = self.market.exists()
        if updating:
            self.call("codex", "plugin", "remove", "spydell@spydell")
            self.market.rename(
                Path(tempfile.mkdtemp(dir=self.market.parent)) / "previous"
            )
        shutil.copytree(
            source,
            self.market,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"),
        )
        if not updating:
            self.call("codex", "plugin", "marketplace", "add", str(self.market))
        self.call("codex", "plugin", "add", "spydell@spydell")
        listing = json.loads(
            self.call("codex", "plugin", "list", "--marketplace", "spydell", "--json")
        )
        (row,) = [
            r for r in listing["installed"] if r["name"] == "spydell" and r["enabled"]
        ]
        self.plugin = (
            Path(self.env["CODEX_HOME"])
            / "plugins/cache/spydell/spydell"
            / row["version"]
        )
        self.assertTrue(self.plugin.resolve().is_relative_to(self.home.parent))
        (server,) = json.loads((self.plugin / ".mcp.json").read_text())[
            "mcpServers"
        ].items()
        self.assertEqual(server[0], "spydell")
        self.server = server[1]
        doctor = json.loads(
            self.call(
                "uv",
                "run",
                "--no-project",
                "--python",
                ">=3.12",
                "--refresh-package",
                "spydell",
                "--with",
                str(source),
                "--",
                "spydell",
                "doctor",
            )
        )
        running = doctor["running"]
        self.cli = Path(running["package"]).parents[3] / "bin/spydell"
        self.expected = running["version"] + "+" + running["build"]
        self.assertEqual(running["version"], row["version"])

    @asynccontextmanager
    async def session(self, root, old=False):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(
            command=self.server["command"],
            args=self.server["args"],
            env=self.env,
            cwd=str(root),
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            info = await client.initialize()
            self.assertEqual(info.serverInfo.version, self.expected)
            pages = await list_pages(client)
            self.assertCountEqual(
                [t["name"] for p in pages for t in p["tools"]], OLD if old else PUBLIC
            )
            before = snapshot(root, root)
            if old:
                result = await client.call_tool("config_check", {})
            else:
                result = await client.call_tool(
                    "execute", {"operation": "config.check", "arguments": {}}
                )
                self.assertTrue((await client.call_tool("config_check", {})).isError)
            config = body(result)
            self.assertEqual(config["root"], str(root))
            self.assertEqual(config["planning"], str(root))
            self.assertEqual(snapshot(root, root), before)
            yield client

    async def inspect(self, root, old=False):
        async with self.session(root, old):
            pass

    async def verify_lease(self, root, old):
        async with self.session(root, old) as client:
            args = {"change": "retry-save", "request_id": "req-a"}
            if old:
                result = body(
                    await client.call_tool(
                        "test_query", {"operation": "status", **args}
                    )
                )
            else:
                result = await execute(client, "test.status", **args)
                await rejected(client, "project.init", "access_denied")
            status = json.loads(
                self.call(
                    str(self.cli),
                    "test",
                    "status",
                    "--change",
                    "retry-save",
                    "--request-id",
                    "req-a",
                    cwd=root,
                )
            )
            self.assertEqual(status, result)
            self.assertEqual(status["state"], "outcome_unknown")
            return status

    async def init_and_bundle(self):
        with (
            project("C", ROOT) as (root, _, _),
            project("bundle", ROOT) as (bundle, _, _),
        ):
            git_snapshot(root)
            grant(root, self.home, "project.init")
            async with self.session(root) as client:
                first = await execute(client, "project.init")
                owner = root / first["product_map"]
                owner.write_text(owner.read_text() + "Owner change.\n")
                before = snapshot(root, root)
                self.assertEqual((await execute(client, "project.init"))["created"], [])
                self.assertEqual(snapshot(root, root), before)
                shutil.copytree(
                    bundle / "openspec/changes",
                    root / "openspec/changes",
                    dirs_exist_ok=True,
                )
                payload = CASES["bundle_create"]["args"]
                await rejected(client, "bundle.create", "access_denied", **payload)
                grant(root, self.home, "bundle.create")
                created = await execute(client, "bundle.create", **payload)
                self.assertTrue(created["complete"])
                again = await execute(client, "bundle.create", **payload)
                self.assertEqual(again["changed"], [])
                ids = await execute(client, "ids.export")
                self.assertTrue(ids["complete"])
                self.assertEqual(len(ids["records"]), 3)
                clone = self.work.parent / "copy"
                git_snapshot(root)
                self.call("git", "clone", "-q", "--no-hardlinks", str(root), str(clone))
                copy = json.loads(self.call(str(self.cli), "ids-export", cwd=clone))
                self.assertEqual(ids, copy)
                result = await execute(client, "ids.compare", left=ids, right=copy)
                self.assertTrue(result["complete"])
                self.assertEqual(result["conflicts"], [])

    def test_clean(self):
        self.install(ROOT)
        asyncio.run(self.inspect(self.work))
        asyncio.run(self.init_and_bundle())

    def test_upgrade_rollback(self):
        with project("lease", ROOT) as (root, history, _):
            self.env["SPYDELL_TEST_HOME"] = str(history)
            grant(root, self.home, "test.record")
            self.install(Path(BASE))
            before = snapshot(root, history)
            policy = self.home / ".local/state/spydell/mcp/access"
            saved = snapshot(policy, policy)
            previous = self.expected
            initial = asyncio.run(self.verify_lease(root, True))
            for old in (False, True, False):
                self.install(Path(BASE) if old else ROOT)
                self.assertEqual(self.expected == previous, old)
                current = asyncio.run(self.verify_lease(root, old))
                self.assertEqual(current, initial)
                asyncio.run(self.inspect(self.work, old))
                self.assertEqual(snapshot(root, history), before)
                self.assertEqual(snapshot(policy, policy), saved)
