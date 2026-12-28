"""Reachability of the actual skill branches, plus replay on a fresh project index."""

import re
import tempfile
import unittest
from pathlib import Path

from spydell.core import Reader
from spydell.index import Index
from spydell.state import Project

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
GUIDE = SKILLS / "spydell/references/profiles.md"
CASES = ROOT / "tests/fixtures/profiles/README.md"


def targets(page):
    return {
        (page.parent / link).resolve()
        for link in re.findall(r"\]\(([^)#]+)", page.read_text(encoding="utf-8"))
    }


class ProfileRoutes(unittest.TestCase):
    def test_fifteen_paths(self):
        rows = [
            line.strip("|").split("|")
            for line in CASES.read_text().splitlines()
            if line.startswith("| spydell")
        ]
        actions = {
            "spydell": "explore",
            "spydell-plan": None,  # queue selection uses next, not an eighth action
            "spydell-spec": "spec",
            "spydell-implement": "implement",
            "spydell-verify": "verify",
        }
        profiles = {
            "user": "пользовательский",
            "system": "системный",
            "contract": "контрактный",
        }
        self.assertCountEqual([row[0].strip() for row in rows], actions)
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name).resolve()
        reader = Reader(Project(root))

        self.assertIn(SKILLS / "spydell-architecture/SKILL.md", targets(GUIDE))
        for skill, *prompts in rows:
            self.assertEqual(len(prompts), 3)
            for name, prompt in zip(profiles, prompts, strict=True):
                with self.subTest(skill=skill, prompt=prompt):
                    # Only reachability is mechanical. Agent judgement uses the same prompts.
                    self.assertIn(GUIDE, targets(SKILLS / skill.strip() / "SKILL.md"))
                    branch = GUIDE.with_name(f"profiles-{name}.md")
                    self.assertIn(branch, targets(GUIDE))
                    self.assertTrue(prompt.strip())
                    if skill.strip() == "spydell-plan":
                        self.assertTrue(branch.is_file())
                        self.assertIn("spydell check next", (SKILLS / "spydell-plan/SKILL.md").read_text())
                        continue
                    result = reader.call(
                        "ask",
                        {
                            "action": actions[skill.strip()],
                            "question": f"профиль {profiles[name]}",
                            "source": "guide",
                        },
                    )
                    self.assertFalse(result["authorized"])
                    self.assertFalse(result["issues"])
                    hits = result["hits"]
                    pages = {ROOT / hit["path"] for hit in hits}
                    self.assertIn(GUIDE, pages)
                    self.assertEqual(
                        {p for p in pages if p.stem.startswith("profiles-")}, {branch}
                    )
                    # Each action also has its own instructions linked from the skill itself.
                    own = pages - {GUIDE, branch, GUIDE.with_name("entry.md")}
                    self.assertTrue(own & targets(SKILLS / skill.strip() / "SKILL.md"))
                    body = " ".join(
                        hit["text"] for hit in hits if ROOT / hit["path"] == branch
                    )
                    self.assertEqual(body.split(), branch.read_text().split())

        self.assertEqual(list(root.iterdir()), [])

    def test_new_reader_recovers_scope_and_only_relevant_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()

            def write(name, text):
                (root / name).write_text(text, encoding="utf-8")

            write(
                "map.md",
                "# Восстановление\nТолько анализ службы. [Решение](api.md#контракт)",
            )
            write("api.md", "# Контракт\nv2 принято. Проверен повтор.\n# Черновик\nv3")
            first = Index(root).search("Восстановление")
            self.assertIn("v2 принято", str(first["hits"]))
            write(
                "map.md",
                (root / "map.md").read_text() + "\n[Развилка](cjm.md#ожидание)",
            )
            write(
                "cjm.md",
                "# Ожидание\nВопрос владельцу. Можно уйти?\n# Архив\nУход разрешён",
            )
            before = {p: p.read_bytes() for p in root.iterdir()}
            next_session = Index(root).search("Восстановление")
            self.assertFalse(next_session["issues"])
            text = " ".join(hit["text"] for hit in next_session["hits"])
            for fragment in (
                "Только анализ службы",
                "v2 принято",
                "Проверен повтор",
                "Можно уйти?",
            ):
                self.assertIn(fragment, text)
            self.assertNotRegex(text, "v3|Уход разрешён")
            self.assertEqual(before, {p: p.read_bytes() for p in root.iterdir()})

    def test_screen_reference_change_and_text_only_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "cjm.md").write_text(
                "# Возврат\n[Экран](components.md#ожидание)\n# Диалог\nПовторите запрос"
            )
            (root / "components.md").write_text("# Ожидание\n[Токен](tokens.md#отступ)")
            token = root / "tokens.md"
            token.write_text("# Отступ\nУтверждено 8px")
            index = Index(root)
            approved = index.search("Возврат")["hits"]
            source = next(hit["text"] for hit in approved if hit["path"] == "tokens.md")
            expected = re.search(r"Утверждено (\d+px)", source)[1]
            screen = root / "screen.html"
            for value, matches in [("8px", True), ("12px", False)]:
                screen.write_text(
                    f'<p role="status" style="padding:{value}">Проверяем сохранение</p>'
                )
                actual = re.search(r"padding:(\d+px)", screen.read_text())[1]
                self.assertEqual(actual == expected, matches)
            token.write_text("# Отступ\nПредложено 12px")
            changed = index.search("Возврат")
            self.assertIn("Предложено 12px", str(changed["hits"]))
            self.assertNotIn("Утверждено", str(changed["hits"]))
            token.unlink()
            self.assertIn("tokens.md", str(index.search("Возврат")["issues"]))
            dialog = index.search("Диалог")
            self.assertEqual([hit["path"] for hit in dialog["hits"]], ["cjm.md"])
            self.assertFalse(dialog["issues"])
            self.assertEqual(
                {p.name for p in root.iterdir()},
                {"cjm.md", "components.md", "screen.html"},
            )
