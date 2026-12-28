import json
import os
import shutil
import subprocess
import tempfile
import tomllib
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from evals.check_codex_mcp import check_project, check_server

ROOT = Path(__file__).resolve().parents[1]


class CodexPluginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base/'codex'
        version = json.loads((ROOT/'.codex-plugin/plugin.json').read_text())['version']
        self.plugin = self.home/'plugins/cache/market/spydell'/version
        (self.plugin/'.codex-plugin').mkdir(parents=True)
        (self.plugin/'scripts').mkdir()
        shutil.copy2(ROOT/'.codex-plugin/plugin.json', self.plugin/'.codex-plugin/plugin.json')
        shutil.copy2(ROOT/'scripts/launch-spydell-mcp', self.plugin/'scripts/launch-spydell-mcp')
        self.work = self.base/'project'; self.work.mkdir()
        self.bin = self.base/'bin'; self.bin.mkdir()
        self.probe = self.base/'uv-result.json'
        uv = self.bin/'uv'
        uv.write_text('#!/bin/sh\npwd -P > "$PROBE_CWD"\nprintf "%s\\n" "$@" > "$PROBE_ARGS"\n')
        uv.chmod(0o755)
        fake = self.bin/'codex'
        fake.write_text('#!/bin/sh\nprintf "%s" "$FAKE_PLUGIN_LIST"\n')
        fake.chmod(0o755)
        self.data={'installed':[{'name':'spydell','marketplaceName':'market','version':version,'enabled':True}]}
        self.env=dict(os.environ, CODEX_HOME=str(self.home), CODEX_CLI_PATH=str(fake),
                      PATH=str(self.bin)+os.pathsep+os.environ.get('PATH',''),
                      FAKE_PLUGIN_LIST=json.dumps(self.data), PROBE_CWD=str(self.probe), PROBE_ARGS=str(self.base/'args'))
        self.env.pop('SPYDELL_PLUGIN_ROOT',None)
        self.config=json.loads((ROOT/'.mcp.json').read_text())['mcpServers']['spydell']

    def launch(self):
        return subprocess.run(['python3',*self.config['args']],cwd=self.work,env=self.env,text=True,capture_output=True,timeout=10)

    def test_path_install_and_plugin_switch(self):
        launcher = ROOT / "scripts/spydell-path"
        target = self.base / ".local/bin/spydell"
        target.parent.mkdir(parents=True)
        old = self.base / "old-cli"
        old.write_text("previous installation")
        target.symlink_to(old)
        log = self.base / "commands"
        (self.bin / "codex").write_text(
            '#!/bin/sh\necho "$*" >> "$LOG"\n'
            'case "$*" in "plugin list"*) echo "$FAKE_PLUGIN_LIST" ;; esac\n'
        )
        env = dict(self.env, HOME=str(self.base), LOG=str(log))

        def select(version):
            plugin = self.home / "plugins/cache/spydell/spydell" / version
            shutil.copytree(self.plugin, plugin)
            shutil.copy2(launcher, plugin / "scripts/spydell-path")
            (plugin / ".codex-plugin/plugin.json").write_text(json.dumps(dict(name="spydell", version=version)))
            env["FAKE_PLUGIN_LIST"] = json.dumps(dict(installed=[
                dict(pluginId="spydell@spydell", enabled=True, version=version)
            ]))
            hook = plugin / "plugins/spydell-plan-hook/.codex-plugin"
            hook.mkdir(parents=True)
            (hook / "plugin.json").write_text(json.dumps({"version": "1.0.0"}))
            return plugin

        first = select("1.0.0")
        subprocess.run([launcher, "--install"], cwd=self.work, env=env, check=True, capture_output=True)
        self.assertEqual(log.read_text().splitlines()[:2], [
            "plugin marketplace upgrade spydell", "plugin add spydell@spydell"
        ])
        hook_add = "plugin add spydell-plan-hook@spydell"
        self.assertEqual(log.read_text().count(hook_add), 1)
        self.assertEqual(old.read_text(), "previous installation")
        self.assertFalse(target.is_symlink())
        second = select("1.0.1")
        subprocess.run([target, "--root", "two words", "doctor"], cwd=self.work, env=env, check=True)
        args = (self.base / "args").read_text().splitlines()
        self.assertIn(str(second), args)
        self.assertNotIn(str(first), args)
        self.assertEqual(args[-3:], ["--root", "two words", "doctor"])
        self.assertEqual(Path(self.probe.read_text().strip()), self.work)
        self.assertEqual(log.read_text().count("marketplace upgrade"), 1)
        for enabled, version, expected in [(True, "1.0.0", 1), (False, "0.9.0", 1), (True, "0.9.0", 2)]:
            listing = json.loads(env["FAKE_PLUGIN_LIST"])
            listing["installed"][1:] = [dict(pluginId="spydell-plan-hook@spydell", enabled=enabled, version=version)]
            env["FAKE_PLUGIN_LIST"] = json.dumps(listing)
            subprocess.run([target, "--install"], cwd=self.work, env=env, check=True, capture_output=True)
            self.assertEqual(log.read_text().count(hook_add), expected)
        env["FAKE_PLUGIN_LIST"] = '{"installed":[]}'
        result = subprocess.run([target, "doctor"], cwd=self.work, env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_plugin_icons_resolve_inside_package(self):
        interface = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())["interface"]
        hook = ROOT / "plugins/spydell-plan-hook"
        hook_interface = json.loads((hook / ".codex-plugin/plugin.json").read_text())["interface"]
        for field in ("logo", "logoDark", "composerIcon"):
            with self.subTest(field=field):
                icon = (ROOT / interface[field]).resolve()
                self.assertTrue(icon.is_relative_to(ROOT))
                self.assertEqual(ET.parse(icon).getroot().tag, "{http://www.w3.org/2000/svg}svg")
                hook_icon = (hook / hook_interface[field]).resolve()
                self.assertTrue(hook_icon.is_relative_to(hook))
                self.assertEqual(hook_icon.read_bytes(), icon.read_bytes())

    def test_codex_marketplace_locates_plugin_without_changing_project(self):
        manifest=json.loads((ROOT/'.codex-plugin/plugin.json').read_text())
        self.assertEqual(manifest['mcpServers'], './.mcp.json')
        self.assertTrue(os.access(ROOT/'scripts/launch-spydell-mcp',os.X_OK))
        result=self.launch()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(Path(self.probe.read_text().strip()),self.work)
        args=(self.base/'args').read_text().splitlines()
        self.assertIn(str(self.plugin),args)
        self.assertEqual(args[-2:],['spydell','mcp'])

    def test_project_module_does_not_shadow_launcher_imports(self):
        (self.work/'json.py').write_text('"""Project module."""')
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(self.probe.read_text().strip()), self.work)

    def test_ambiguous_installed_plugins_fail_closed(self):
        self.env['FAKE_PLUGIN_LIST']=json.dumps({'installed':self.data['installed']*2})
        result=self.launch()
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(self.probe.exists())
        self.assertEqual(result.stdout,'')

    def test_claude_root_hint_needs_no_codex_registry(self):
        self.env['SPYDELL_PLUGIN_ROOT']=str(self.plugin)
        self.env['CODEX_CLI_PATH']=str(self.base/'not-installed')
        result=self.launch()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(Path(self.probe.read_text().strip()),self.work)

    def test_missing_uv_reports_action_without_corrupting_protocol(self):
        self.env['PATH']='/usr/bin:/bin'
        result=self.launch()
        self.assertNotEqual(result.returncode,0)
        self.assertIn('install uv',result.stderr)
        self.assertEqual(result.stdout,'')

    def test_prefers_local_spydell_marketplace_without_listing_all(self):
        fake = Path(self.env['CODEX_CLI_PATH'])
        fake.write_text('#!/bin/sh\ncase "$*" in *"--marketplace spydell"*) printf "%s" "$FAKE_PLUGIN_LIST" ;; *) exit 71 ;; esac\n')
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(self.probe.read_text().strip()), self.work)

    def test_insecure_temporary_cache_is_rejected(self):
        folder = self.base/'temp'; folder.mkdir()
        unsafe = folder/('spydell-uv-' + str(os.getuid())); unsafe.mkdir(mode=0o777); unsafe.chmod(0o777)
        self.env['TMPDIR'] = str(folder)
        self.env.pop('UV_CACHE_DIR', None)
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unsafe', result.stderr)
        self.assertFalse(self.probe.exists())


class CodexMcpCheckTests(unittest.TestCase):
    def test_requires_plugin_and_matching_build(self):
        version = tomllib.loads((ROOT/'pyproject.toml').read_text())['project']['version']
        build = version + '+' + 'a' * 64
        row = {'pluginId': 'spydell@spydell', 'serverInfo': {'name': 'spydell', 'version': build}}
        check_server(row, build)
        with self.assertRaisesRegex(ValueError, 'build'):
            check_server(row, version + '+' + 'b' * 64)
        with self.assertRaisesRegex(ValueError, 'spydell@spydell'):
            check_server(dict(row, pluginId=None))
        for invalid in (None, version, 'wrong+' + 'a' * 64):
            with self.subTest(version=invalid), self.assertRaises(ValueError):
                check_server(dict(row, serverInfo={'name': 'spydell', 'version': invalid}))

    def test_checks_both_roots_even_without_local_config(self):
        config = {'root': str(ROOT), 'planning': str(ROOT), 'status': 'unknown'}
        check_project(config, ROOT)
        for field in ('root', 'planning'):
            for value in (None, '.', str(ROOT.parent)):
                with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, field):
                    check_project({**config, field: value}, ROOT)
        with self.assertRaisesRegex(ValueError, 'configuration'):
            check_project(dict(config, status='problem'), ROOT)
