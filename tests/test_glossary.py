import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.actions import guide
from spydell.core import Reader
from spydell.glossary import load
from spydell.readiness import revision
from spydell.state import Project, Snapshot, stamp


ORDER = """# Заказы
## Language

**Заказ**:
Сделка с одной или несколькими **позициями**.
_Forms_: заказа, заказом
_Avoid_: покупка

**Позиция**:
Часть **заказа**.
_Forms_: позициями

**Тариф**:
Чужой термин.
"""


class GlossaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.change = self.root / "openspec/changes/demo"
        self.change.mkdir(parents=True)
        self.reader = Reader(Project(self.root))
        self.file = self.root / "GLOSSARY.md"

    def check(self, **args):
        return self.reader.call("execute", dict(operation="glossary", **args))

    def test_missing_map_never_replaces_selected_domain(self):
        self.file.write_text("**Запись**: Строка реестра.\n")
        (self.root / "devices").mkdir()
        (self.root / "devices/GLOSSARY.md").write_text("**Запись**: Сигнал прибора.\n")
        proposal = self.change / "proposal.md"
        mapping = self.root / "GLOSSARY-MAP.md"
        proposal.write_text("Glossary: Devices\n")
        def selected():
            return load(self.root, self.change).select([("task", "Запись")])
        for _ in range(2):
            mapping.write_text("- [Devices](devices/GLOSSARY.md)\n")
            self.assertEqual(selected()["terms"][0]["definition"], "Сигнал прибора.")
            state = Snapshot(self.change, "spec-driven", {}, {}, True, stamp(self.change))
            mapping.unlink()
            with self.assertRaises(ValueError):
                state.check_current()
            self.assertEqual(selected()["terms"], [])
            self.assertIn("GLOSSARY-MAP.md", str(selected()["issues"]))
        for text in ("Глоссарий: Devices", "Glossary:", "Glossary: A\nGlossary: B"):
            proposal.write_text(text)
            self.assertTrue(selected()["issues"])
            self.assertFalse(selected()["terms"])
        proposal.write_text("# Общая область\n")
        self.assertEqual(selected()["terms"][0]["definition"], "Строка реестра.")

    def test_comment_markers_in_code_preserve_following_prose(self):
        self.file.write_text(ORDER)
        path = self.root / "example.md"
        for sample in ("```html\n<!--\n```", "~~~\n<!--\n~~~", "Пример `<!--`"):
            path.write_text(sample + "\nПокупка. <!-- покупка\nпокупка --> Покупка.\n")
            audit = self.check(paths=[path.name])
            self.assertTrue(audit["complete"])
            start = len(sample.splitlines()) + 1
            self.assertEqual([w["source"] for w in audit["warnings"]],
                             [f"example.md:{start}", f"example.md:{start+1}"])
            self.assertEqual([t["term"] for t in audit["terms"]], ["Заказ"])

    def test_before_openspec_and_explicit_documents(self):
        self.file.write_text(ORDER)
        self.assertIn("Заказ", self.check()["index"])
        doc = self.root / "example.md"
        source = """Новый лицевой счёт.
Проверить лицевой счёт.
Покупка и заказ.
[Заказ](покупка) и `покупка`.
<!-- Покупка -->
~~~
Покупка
~~~
"""
        doc.write_text(source)
        result = self.check(paths=["example.md"])
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["warnings"], [
            dict(source="example.md:3", alias="покупка", term="Заказ")])
        self.assertEqual(result["candidates"], [
            dict(phrase="лицевой счёт", lines=2, examples=["example.md:1", "example.md:2"])])
        self.assertEqual(doc.read_text(), source)
        for args in (dict(paths=["../example.md"]), dict(paths=["example.md"], change="demo"),
                     dict(domain="A", change="demo"), dict(paths=["config.json"])):
            with self.assertRaises(ValueError):
                self.check(**args)

    def test_change_scope_and_cross_references(self):
        self.file.write_text(ORDER)
        (self.change / "GLOSSARY.md").write_text("**Номер заказа**:\nКод в чеке.\n")
        vocab = load(self.root, self.change)
        result = vocab.select([("task", "Номер заказа. ПРЕДЗАКАЗ. Заказ-наряд.")])
        self.assertEqual([x["term"] for x in result["terms"]], ["Номер заказа"])
        result = vocab.select([("goal", "Заказом и покупка"), ("task", "заказ")])
        self.assertEqual([x["term"] for x in result["terms"]], ["Заказ", "Позиция"])
        self.assertFalse(result["issues"])
        (self.change / "tasks.md").write_text("- [ ] 1.1 Покупка\n")
        snapshot = Snapshot(self.change, "spec-driven", {}, {}, True, stamp(self.change))
        with patch.object(Project, "read", return_value=snapshot):
            result = self.check(change="demo")
        self.assertEqual(result["warnings"][0]["source"], "openspec/changes/demo/tasks.md:1")
        self.assertFalse(result["authorized"])

    def test_conflicts_and_missing_links(self):
        self.file.write_text(ORDER)
        (self.change / "GLOSSARY.md").write_text("**Заказ**:\nЗаявка.\n")
        result = load(self.root, self.change).select([("task", "Покупка и заказ")])
        self.assertFalse(result["terms"])
        self.assertIn("Неоднозначно", str(result["issues"]))
        self.file.write_text("**Заказ**:\nЧасть **сделки**.\n\n**Пусто**:\n")
        result = self.check()
        self.assertFalse(result["complete"])
        self.assertIn("сделки", str(result["issues"]))
        self.assertIn("Пусто", str(result["issues"]))

    def test_map_selects_one_context_and_pins_snapshot(self):
        for name, body in (("Shop", ORDER), ("Billing", "**Заказ**:\nПлатёж.\n")):
            (self.root / name).mkdir()
            (self.root / name / "GLOSSARY.md").write_text(body)
        mapping = self.root / "GLOSSARY-MAP.md"
        mapping.write_text("- [Shop](./Shop/GLOSSARY.md)\n- [Billing](Billing/GLOSSARY.md)\n")
        self.assertFalse(self.check()["complete"])
        self.assertIn("Позиция", self.check(domain="Shop")["index"])
        self.assertNotIn("Позиция", self.check(domain="Billing")["index"])
        (self.change / "proposal.md").write_text("Glossary: Shop\n")
        rev = revision(self.change)
        state = Snapshot(self.change, "spec-driven", {}, {}, True, stamp(self.change))
        (self.root / "Billing/GLOSSARY.md").write_text("**Заказ**:\nИзменение.\n")
        self.assertEqual(rev, revision(self.change))
        state.check_current()
        (self.root / "Shop/GLOSSARY.md").write_text(ORDER.replace("Сделка", "Покупка"))
        self.assertNotEqual(rev, revision(self.change))
        with self.assertRaises(ValueError):
            state.check_current()
        mapping.write_text("- [Shop](../GLOSSARY.md)\n")
        self.assertFalse(self.check(domain="Shop")["complete"])

    def test_map_rejects_nested_checkout(self):
        nested = self.root / "other"
        (nested / ".git").mkdir(parents=True)
        (nested / "GLOSSARY.md").write_text(ORDER)
        (self.root / "GLOSSARY-MAP.md").write_text("- [Shop](other/GLOSSARY.md)\n")
        result = self.check(domain="Shop")
        self.assertFalse(result["complete"])
        self.assertNotIn("Заказ", result["index"])

    def test_legacy_and_wrapped_alias_and_ignored_code(self):
        (self.root / "CONTEXT.md").write_text(
            "## Глоссарий\n**Счёт**:\nДокумент.\n_Avoid_: запрос оплаты\n\n"
            "**Заказ**:\nЗапрос оплаты. `**Код**`\n## План\n**Тест**:\nПример.\n")
        index = self.check()
        self.assertTrue(index["complete"], index["issues"])
        self.assertNotIn("Тест", index["index"])
        self.assertEqual(index["warnings"][0]["source"], "CONTEXT.md:6")
        (self.root / "example.md").write_text("# Тема\n\nПолучен запрос\nоплаты.\nЗапрос\n\nоплаты.\n")
        result = self.check(paths=["example.md"])
        self.assertEqual([x["source"] for x in result["warnings"]], ["example.md:3", "CONTEXT.md:6"])

    def test_wrong_level_and_malformed_records(self):
        self.file.write_text("**Заказ**:\nСодержит **товары**.\n**Оплата**\n\n_Avoid_: деньги\n")
        (self.change / "GLOSSARY.md").write_text("**Товары**:\nЛокальные данные.\n")
        result = load(self.root, self.change).select([("task", "Заказ")])
        self.assertEqual(len(result["terms"]), 1)
        self.assertNotIn("Оплата", result["terms"][0]["definition"])
        for message in ("GLOSSARY.md:3", "GLOSSARY.md:5", "доступно только"):
            self.assertIn(message, str(result["issues"]))

    def test_guide_and_no_implicit_writes(self):
        hits, issues = guide("spec", "глоссарий")
        self.assertFalse(issues)
        self.assertIn("language.md", str(hits))
        self.assertIn("End-to-end outcome", self.check()["index"])
        terms = load(self.root).select([("task", "Сквозной результат")])["terms"]
        self.assertEqual([entry["term"] for entry in terms], ["End-to-end outcome"])
        self.assertFalse(self.file.exists())


class TerminologyExperiment(unittest.TestCase):
    def test_controlled_pairs(self):
        from evals.terminology import trials, summarize

        original = trials("paraphrase")
        reused = trials("reuse")
        self.assertEqual(len(original), 36)
        self.assertEqual([r[:3] for r in original], [r[:3] for r in reused])
        self.assertEqual(len({r[:3] for r in original}), 36)
        for before, after in zip(original, reused):
            a, b = before[3].split("Правило — ")
            c, d = after[3].split("Правило — ")
            self.assertEqual(a, c)
            self.assertEqual(b.split("Состояние — ")[1], d.split("Состояние — ")[1])
            self.assertNotEqual(b, d)
        rows = [dict(variant=v, expected=e, answer="B", tokens=3) for _, e, v, _ in original]
        for result in summarize(rows).values():
            self.assertEqual(result["correct"], 6)
            self.assertEqual(result["tokens"], 54)
            self.assertEqual(result["errors"], {"A->B": 6, "C->B": 6})
