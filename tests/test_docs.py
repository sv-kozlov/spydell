"""Guard documentation invariants that reviews flagged more than once."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ArtifactPathTests(unittest.TestCase):
    """Wave acceptance artifacts are named for both layouts: with an OpenSpec change and without one."""

    def test_acceptance_artifacts_have_both_paths(self):
        text = (ROOT / "skills/spydell/references/artifacts.md").read_text(encoding="utf-8")
        for name in ("qa-plan.md", "qa-report.md", "spec-matrix.md"):
            with self.subTest(artifact=name):
                self.assertIn(f"`acceptance/{name}`", text)
                self.assertIn(f"`waves/<wave>/{name}`", text)


class LinkTests(unittest.TestCase):
    """Relative markdown links in skills and docs resolve to existing files."""

    def test_relative_links_resolve(self):
        import re
        broken = []
        for path in [*ROOT.glob("skills/**/*.md"), *ROOT.glob("docs/*.md"), ROOT / "README.md", ROOT / "INSTALL.md"]:
            text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
            for target in re.findall(r"\]\(([^)#\s]+)", text):
                if re.match(r"^[a-z]+://|^mailto:", target):
                    continue
                if not (path.parent / target).exists():
                    broken.append(f"{path.relative_to(ROOT)} -> {target}")
        self.assertEqual(broken, [])


class ReleaseVersionTests(unittest.TestCase):
    def test_plugin_versions_match_latest_release(self):
        import json
        import re
        import tomllib

        def manifest(path):
            return json.loads((ROOT / path).read_text(encoding="utf-8"))

        changelog = (ROOT / "README.md").read_text(encoding="utf-8").split("## Что изменилось", 1)[1]
        release = re.search(r"^### (\d+\.\d+\.\d+)$", changelog, re.M)
        self.assertIsNotNone(release)
        version = release.group(1)
        with (ROOT / "pyproject.toml").open("rb") as stream:
            self.assertEqual(tomllib.load(stream)["project"]["version"], version, "CLI/MCP in pyproject.toml")
        for path in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
            with self.subTest(path=path):
                self.assertEqual(manifest(path)["version"], version)
        marketplace = manifest(".claude-plugin/marketplace.json")
        self.assertEqual(marketplace["metadata"]["version"], version)
        self.assertEqual([p["version"] for p in marketplace["plugins"] if p["name"] == "spydell"], [version])


class SkillInventoryTests(unittest.TestCase):
    """Every skill directory has Codex metadata and a row in the README; descriptions name no stale count."""

    def test_skills_listed(self):
        import re
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for skill in sorted(path.name for path in (ROOT / "skills").iterdir() if (path / "SKILL.md").exists()):
            with self.subTest(skill=skill):
                self.assertTrue((ROOT / "skills" / skill / "agents/openai.yaml").exists())
                self.assertIn(f"`{skill}`", readme)
        counts = re.compile(r"\b(восемь|девять|десять|одиннадцать|двенадцать|тринадцать)\s+навык", re.I)
        for path in (ROOT / "INSTALL.md", ROOT / ".claude-plugin/marketplace.json", ROOT / ".claude-plugin/plugin.json",
                     ROOT / ".codex-plugin/plugin.json"):
            with self.subTest(file=path.name):
                self.assertIsNone(counts.search(path.read_text(encoding="utf-8")))

    def test_all_spydell_skills_reach_shared_link_rules_and_wheel_contains_them(self):
        import tomllib

        guide = ROOT / "skills/spydell/references/link-types.md"
        self.assertTrue(guide.is_file())
        for skill in sorted((ROOT / "skills").glob("spydell*/SKILL.md")):
            target = "references/link-types.md" if skill.parent.name == "spydell" else "../spydell/references/link-types.md"
            with self.subTest(skill=skill.parent.name):
                self.assertIn(f"]({target})", skill.read_text(encoding="utf-8"))
                self.assertEqual((skill.parent / target).resolve(), guide)
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        includes = project["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
        self.assertEqual(includes["skills/spydell/references/link-types.md"], "spydell/guides/link-types.md")
        self.assertEqual(includes["skills/spydell/references/wave-review.md"], "spydell/guides/wave-review.md")


if __name__ == "__main__":
    unittest.main()
