import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import links
from spydell.index import Index

MAP = "docs/.spydell/pay/map.md"
SPEC = "openspec/specs/pay/spec.md"
CHANGE = "openspec/changes/next/"
PROPOSAL = CHANGE + "proposal.md"
DELTA = CHANGE + "specs/pay/spec.md"


class ContextTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.index = Index(self.root)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_scoped_decisions(self):
        self.write(
            MAP,
            "# Решения\n| R9_Q11 | Владелец, №11 | Только чтение |\n| R9_Q110 | Владелец, №110 | По №11 |",
        )
        self.write(PROPOSAL, "[Карта](../../../docs/.spydell/pay/map.md)")
        self.write(
            DELTA,
            "### Requirement: R10 Чтение\n\nMUST читать. Основание R9_Q11.\n#### Scenario: Просмотр\nТолько пример.",
        )
        self.write(CHANGE + "tasks.md", "- [ ] 1.1 Редактировать? См. №11")
        other = MAP.replace("pay", "other")
        self.write(other, "| R9_Q11 | Владелец, №11 | Другая область |")
        for q in ["Можно записать по решению №11?", "R9_Q11", "R10"]:
            result = self.index.search(q, change="next")
            self.assertEqual([], result["issues"])
            self.assertEqual(
                {(MAP, 2), (DELTA, 1)}, {(h["path"], h["line"]) for h in result["hits"]}
            )
            self.assertTrue(
                all(h["required"] and "пример" not in h["text"] for h in result["hits"])
            )
        result = self.index.search("№11")
        self.assertEqual({MAP, other}, {h["path"] for h in result["hits"]})
        self.assertTrue(result["issues"])
        result = self.index.search("R9_Q11", paths=[other])
        self.assertEqual([other], [h["path"] for h in result["hits"]])

    def test_r20_unscoped_requirement_follows_code_and_markdown_only_forward(self):
        self.write(MAP, "# Решения\n| R9_Q11 | Утверждено | Только чтение |")
        self.write(PROPOSAL, "# Пакет")
        self.write(DELTA, "### Requirement: R10\n\nОснование R9_Q11. См. [повтор](../../design.md#повтор).")
        self.write(CHANGE + "design.md", "# Повтор\nПроверить клиент")
        for options in ({}, {"change": "next"}, {"paths": [DELTA]}):
            with self.subTest(options=options):
                result = self.index.search("R10", **options)
                self.assertEqual([], result["issues"])
                self.assertEqual(
                    {(DELTA, 1), (MAP, 2), (CHANGE + "design.md", 1)},
                    {(h["path"], h["line"]) for h in result["hits"]},
                )
        reverse = self.index.search("R9_Q11", paths=[MAP])
        self.assertEqual([MAP], [h["path"] for h in reverse["hits"]])

    def test_r20_ambiguous_code_or_missing_scoped_map_never_picks_a_winner(self):
        other = MAP.replace("/pay/", "/other/")
        for path in (MAP, other):
            self.write(path, "| R9_Q11 | №11 | Решение |")
        self.write(DELTA, "### Requirement: R10\nОснование R9_Q11.")
        proposal = self.write(PROPOSAL, "# Пакет")
        result = self.index.search("R10")
        self.assertTrue(result["issues"])
        self.assertEqual({MAP, other}, {h["path"] for h in result["hits"] if not h["required"]})
        proposal.write_text("[Карта](../../../" + MAP + ")")
        (self.root / MAP).unlink()
        result = self.index.search("R10")
        self.assertTrue(result["issues"])
        self.assertEqual([DELTA], [h["path"] for h in result["hits"]])

    def test_r20_local_number_and_navigation_do_not_identify_a_map(self):
        self.write(MAP, "| R9_Q11 | №11 | Решение |")
        for mention in ("№11", f'[R9_Q11](../../../../../{MAP} "spydell:nav")'):
            with self.subTest(mention=mention):
                self.write(DELTA, f"### Requirement: R10\nСм. {mention}.")
                result = self.index.search("R10")
                self.assertTrue(result["issues"])
                self.assertEqual([DELTA], [h["path"] for h in result["hits"]])

    def test_q26_incomplete_copy_does_not_assign_foreign_requirements(self):
        chosen = "docs/.spydell/topic/map.md"
        self.write(chosen, "Решение R1_Q2 — дождаться версии контракта.\n")
        self.write("openspec/specs/kairost-site/measurements/spec.md", (
            "### Requirement: KS1 Анкета\nПоля (KS-27, R1_Q2, R1_Q13).\n"
            "### Requirement: KS2 Карта\nИстория (KS-36, R1_Q2, R1_Q3).\n"
        ))
        self.write(DELTA, "### Requirement: P1 Оплата\nОснование R1_Q2.")
        for paths in ([chosen], None):
            result = self.index.search("R1_Q2", paths=paths)
            self.assertEqual([], result["issues"])
            self.assertEqual([chosen], [h["path"] for h in result["hits"]])
        reverse = self.index.search("KS1")
        self.assertNotIn(chosen, {h["path"] for h in reverse["hits"]})
        self.assertTrue(reverse["issues"])

    def test_decision_references_follow_their_own_proposal_or_direct_link(self):
        other = MAP.replace("/pay/", "/other/")
        for path in (MAP, other):
            self.write(path, "| R1_Q2 | №2 | Только чтение |")
        proposal = self.write(PROPOSAL, "[Карта](../../../" + MAP + ")")
        self.write(DELTA, "### Requirement: P1 Оплата\nОснование R1_Q2.")
        self.write(SPEC, "### Requirement: P2 Возврат\n[R1_Q2](../../../" + MAP + ")")
        self.write("openspec/changes/else/specs/pay/spec.md",
                   "### Requirement: P3 Скидка\nОснование R1_Q2.")

        def sources():
            return {h["path"] for h in self.index.search("№2", paths=[MAP])["hits"]}

        self.assertEqual({MAP, SPEC, DELTA}, sources())
        self.assertEqual({MAP, DELTA}, {h["path"] for h in self.index.search("P1")["hits"]})
        self.assertEqual([other], [h["path"] for h in self.index.search("R1_Q2", paths=[other])["hits"]])
        proposal.write_text('[Карта](../../../' + MAP + ' "spydell:nav")')
        self.assertEqual({MAP, SPEC}, sources())
        proposal.write_text("[A](../../../" + MAP + ") [B](../../../" + other + ")")
        self.assertEqual({MAP, SPEC}, sources())

    def test_incremental_links(self):
        self.write(
            SPEC, "### Requirement: F1 Экран\n[условие](../../../policy.md#для-клиента)"
        )
        path = self.write(
            "policy.md", "# Для клиента\nMUST сохранить.\n# Другое\nНе относится."
        )
        with patch.object(links, "parse", wraps=links.parse) as parse:
            first = self.index.search("Экран")
            self.assertEqual(2, parse.call_count)
            stamp = path.stat().st_mtime_ns
            path.write_text(path.read_text().replace("сохранить", "запретить"))
            os.utime(path, ns=(stamp, stamp))
            second = self.index.search("Экран")
            self.assertEqual(3, parse.call_count)
            self.assertTrue(second["hits"][1]["required"])
            self.assertIn("сохранить", first["hits"][1]["text"])
            self.assertIn("запретить", second["hits"][1]["text"])
            self.assertNotIn("Другое", str(second))
            path.unlink()
            result = self.index.search("Экран")
            self.assertIn("policy.md", str(result["issues"]))
            self.assertNotIn("запретить", str(result))
            self.write("policy.md", "# Для клиента\nСнова доступно")
            self.assertIn("Снова", str(self.index.search("Экран")))

    def test_section_link_keeps_nested_conditions(self):
        self.write(SPEC, "### Requirement: F1 Экран\n[условие](../../../policy.md#для-клиента)")
        self.write("policy.md", "# Для клиента\nMUST сохранить.\n"
                   "## Старый клиент\nНельзя терять данные.\n"
                   "# Другое\nНе относится.")
        result = self.index.search("Экран")
        self.assertIn("Нельзя терять данные", str(result["hits"]))
        self.assertNotIn("Не относится", str(result["hits"]))

    def test_numbered_heading_link_and_legacy_toml_source(self):
        self.write(SPEC, '### Requirement: F1 Экран\n[условие](../../../policy.md#6-правила)\n'
                   '[настройка](../../../pyproject.toml)\n[модель](../../../model.arch)')
        self.write("policy.md", "## 6. Правила\nОбязательное условие.\n## Другое\nЛишнее.")
        self.write("pyproject.toml", '[project]\nname = "spydell"\ndescription = "[пример](missing.md)"')
        self.write("model.arch", 'ARCH: 0.4\nDESC: [пример](missing.md)')
        result = self.index.search("Экран")
        self.assertFalse(result["issues"], result["issues"])
        self.assertIn("Обязательное условие", str(result["hits"]))
        self.assertNotIn("Лишнее", str(result["hits"]))
        self.assertIn("pyproject.toml", {hit["path"] for hit in result["hits"]})
        self.assertIn("model.arch", {hit["path"] for hit in result["hits"]})
        self.assertEqual(next(hit["kind"] for hit in result["hits"] if hit["path"] == "pyproject.toml"), "code")

    def test_numbered_heading_collisions_remain_ambiguous(self):
        self.write(SPEC, "### Requirement: F1 Экран\n[условие](../../../policy.md#12-правила)")
        self.write("policy.md", "## 1.2 Правила\nОдно.\n## 12 Правила\nДругое.")
        result = self.index.search("Экран")
        self.assertIn("неоднозначный адрес", str(result["issues"]))

    def test_oversized_linked_data_remains_incomplete(self):
        from spydell.index import MAX_EVIDENCE_BYTES

        for name in ("pyproject.toml", "model.arch", "results.jsonl"):
            with self.subTest(name=name):
                self.write(SPEC, f"### Requirement: F1 Экран\n[источник](../../../{name})")
                self.write(name, "x" * (MAX_EVIDENCE_BYTES + 1))
                result = self.index.search("Экран")
                self.assertIn(name, str(result["issues"]))
                self.assertNotIn(name, {hit["path"] for hit in result["hits"]})

    def test_uppercase_source_extension_is_not_read_as_markdown(self):
        self.write(SPEC, "### Requirement: F1 Экран\n[настройка](../../../PROJECT.TOML)")
        self.write("PROJECT.TOML", 'description = "[пример](missing.md)"')
        result = self.index.search("Экран")
        self.assertFalse(result["issues"], result["issues"])
        self.assertEqual(next(h["kind"] for h in result["hits"] if h["path"] == "PROJECT.TOML"), "code")

    def test_schema_task_template_does_not_resolve_placeholder_dependencies(self):
        template = "openspec/schemas/spydell/templates/tasks.md"
        self.write(template, "# Tasks\n\n- [ ] 1.1 Первый шаблон. Зависит от — нет.\n"
                   "- [ ] 1.2 Второй шаблон. Зависит от 1.1.\n")
        result = self.index.search("", paths=[template])
        self.assertFalse(result["issues"], result["issues"])
        self.assertTrue(any("Второй шаблон" in hit["text"] for hit in result["hits"]))

    def test_artifact_consumer_count_is_data_but_registry_is_a_contract(self):
        path = "docs/artifacts/result.json"
        self.write(SPEC, f"# Result\n[report](../../../{path})")
        report = self.write(path, '{"consumers":3,"status":"passed"}')
        result = self.index.search("Result", paths=[SPEC])
        self.assertFalse(result["contracts"])
        self.assertEqual(result["hits"][-1]["kind"], "data")
        report.write_text('{"consumers":[{"name":"web","operation":"GET /x"}]}')
        self.assertEqual(self.index.search("Result", paths=[SPEC])["contracts"], [path])

    def test_legacy_jsonl_link_reads_data_without_following_or_claiming_success(self):
        from spydell.context import classify

        self.write(SPEC, "### Requirement: F1 Экран\n[журнал](../../../results.jsonl)")
        self.write("results.jsonl", '{"status":"verified","message":"[ссылка](missing.md)"}\n')
        result = self.index.search("Экран")
        self.assertFalse(result["issues"], result["issues"])
        hit = next(hit for hit in result["hits"] if hit["path"] == "results.jsonl")
        self.assertEqual(hit["kind"], "data")
        self.assertEqual(classify(hit), "other")
        self.assertTrue(hit["required"])
        self.assertIn("результаты не проверены", str(result["notes"]))

    def test_requirement_range_keeps_middle_and_excludes_unrelated(self):
        self.write("docs/cjm.md", "# Экран оплаты\n[P5–P7](../openspec/specs/pay/spec.md)")
        self.write(SPEC, "\n".join(
            f"### Requirement: P{i} Пункт\nMUST сохранить условие {i}.\n"
            f"#### Scenario: Проверка {i}\nНельзя потерять сценарий {i}.\n"
            for i in range(5, 9)
        ))
        result = self.index.search("Экран оплаты")
        self.assertFalse(result["issues"])
        text = str(result["hits"])
        for i in (5, 6, 7):
            self.assertIn(f"условие {i}", text)
            self.assertIn(f"сценарий {i}", text)
        self.assertNotIn("условие 8", text)
        self.assertNotIn("сценарий 8", text)

    def test_range_ellipsis_includes_intermediate_objects(self):
        for separator in ("…", "..", "..."):
            with self.subTest(separator=separator):
                self.assertEqual(set(links.label_ids(f"R1{separator}R3")), {"R1", "R2", "R3"})
                self.assertEqual(set(links.label_ids(f"R1_Q1{separator}Q3")),
                                 {"R1_Q1", "R1_Q2", "R1_Q3"})

    def test_missing_range_member_keeps_source_and_reports_gap(self):
        self.write("docs/cjm.md", "# Экран оплаты\n[P5–P7](../openspec/specs/pay/spec.md)")
        self.write(SPEC, "\n".join(
            f"### Requirement: P{i} Пункт\nMUST сохранить условие {i}.\n"
            for i in (5, 7, 8)
        ))
        result = self.index.search("Экран оплаты")
        self.assertIn("P6", str(result["issues"]))
        self.assertIn("условие 8", str(result["hits"]))
        self.write(SPEC, "### Requirement: P8 Пункт\nMUST сохранить условие 8.")
        missing_all = self.index.search("Экран оплаты")
        self.assertIn("P5", str(missing_all["issues"]))
        self.assertIn("условие 8", str(missing_all["hits"]))

    def test_ambiguous_ranges_do_not_narrow_the_source(self):
        for label in ("P5–Q7", "P7–P5", "P1–P9999", "1.1–1.4", "R9_Q1–R10_Q3",
                      "№1–№3", "R4_Q1–R4_Q4 и P5–P7", "V5 и Q19",
                      "P" + "9" * 5000 + "–P2"):
            with self.subTest(label=label):
                self.assertEqual(links.label_ids(label), [])

    def test_decision_ranges_preserve_intermediate_and_explicit_ids(self):
        self.assertEqual(set(links.label_ids("R4_Q1–R4_Q4 и R20_Q44")), {
            "R4_Q1", "R4_Q2", "R4_Q3", "R4_Q4", "R20_Q44"
        })
        self.assertEqual(set(links.label_ids("P05–P07")), {"P05", "P06", "P07"})
        self.assertEqual(set(links.label_ids("R4_Q01–R4_Q03")),
                         {"R4_Q01", "R4_Q02", "R4_Q03"})

    def test_range_can_select_identifiers_in_first_table_column(self):
        self.write("docs/cjm.md", "# Экран оплаты\n[U1–U3](requirements.md)")
        self.write("docs/requirements.md", "| Требование | Условие |\n|---|---|\n" +
                   "\n".join(f"| U{i}. Результат | MUST сохранить {i} |" for i in range(1, 5)))
        result = self.index.search("Экран оплаты")
        self.assertFalse(result["issues"])
        for i in (1, 2, 3):
            self.assertIn(f"MUST сохранить {i}", str(result["hits"]))
        self.assertNotIn("MUST сохранить 4", str(result["hits"]))

    def test_repeated_scope_is_resolved_once_without_hiding_conditions(self):
        from spydell.index import _Query

        self.write("policy.md", "# Условия\nНельзя терять данные.")
        query = _Query(self.index, None, False)
        with patch.object(query, "read", wraps=query.read) as read:
            query.follow(links.Fragment(SPEC, 1, "[условие](../../../policy.md#условия)"))
            query.follow(links.Fragment(SPEC, 2, "[правило](../../../policy.md#условия)"))
        self.assertEqual(read.call_count, 1)
        self.assertIn("Нельзя терять данные", str(query.hits))
        self.assertFalse(query.issues)

    def test_unavailable_scopes_report_each_origin_and_are_not_cached(self):
        from spydell.index import _Query

        query = _Query(self.index, None, False)
        with patch.object(query, "read", wraps=query.read) as read:
            query.follow(links.Fragment(SPEC, 1, "[условие](../../../missing.md)"))
            query.follow(links.Fragment(SPEC, 2, "[условие](../../../missing.md)"))
        self.assertEqual(read.call_count, 2)
        self.assertEqual(len(query.issues), 2)
        self.assertIn(SPEC + ":1", query.issues[0])
        self.assertIn(SPEC + ":2", query.issues[1])

    def test_incomplete_numbered_scope_is_not_cached(self):
        from spydell.index import _Query

        self.write(SPEC, "### Requirement: P5 Сохранение\nНельзя терять данные.\n"
                   "### Requirement: P7 Повтор\nНельзя создавать дубли.")
        query = _Query(self.index, None, False)
        with patch.object(query, "read", wraps=query.read) as read:
            query.follow(links.Fragment("docs/cjm.md", 1, "[P5–P7](../openspec/specs/pay/spec.md)"))
            query.follow(links.Fragment("docs/cjm.md", 2, "[P5–P7](../openspec/specs/pay/spec.md)"))
        self.assertEqual(read.call_count, 2)
        self.assertEqual(len(query.issues), 2)
        self.assertTrue(all("P6" in issue for issue in query.issues))

    def test_different_label_scopes_on_same_source_are_not_reused(self):
        from spydell.index import _Query

        self.write(SPEC, "### Requirement: P5 Сохранение\nНельзя терять данные.\n"
                   "### Requirement: P6 Повтор\nНельзя создавать дубли.")
        query = _Query(self.index, None, False)
        source = "docs/cjm.md"
        with patch.object(query, "read", wraps=query.read) as read:
            query.follow(links.Fragment(source, 1, "[P5](../openspec/specs/pay/spec.md)"))
            query.follow(links.Fragment(source, 2, "[P6](../openspec/specs/pay/spec.md)"))
        self.assertEqual(read.call_count, 2)
        self.assertIn("Нельзя терять данные", str(query.hits))
        self.assertIn("Нельзя создавать дубли", str(query.hits))

    def test_explicit_navigation_does_not_expand_but_constraints_still_do(self):
        spec = self.write(SPEC, (
            "### Requirement: F1 Экран\n"
            "[Навигация](../../../guide.md \"spydell:nav\")\n"
            "[условие](../../../policy.md#для-клиента)\n"
            "[дополнение](../../../nested.md \"ordinary title\")\n"
        ))
        self.write("guide.md", "# Указатель\n[дерево](unrelated.md)")
        self.write("unrelated.md", "# Прочее\nНе относится")
        self.write("policy.md", "# Для клиента\nMUST сохранить совместимость.")
        self.write("nested.md", '# Другое условие\n[ограничение](last.md)')
        self.write("last.md", "Нельзя менять предыдущую версию.")
        result = self.index.search("Экран")
        paths = {h["path"] for h in result["hits"]}
        self.assertEqual(paths, {SPEC, "policy.md", "nested.md", "last.md"})
        self.assertFalse(result["issues"])
        self.assertIn("совместимость", str(result["hits"]))
        self.assertIn("Нельзя менять", str(result["hits"]))
        self.assertIn("Навигационные ссылки", str(result["notes"]))
        self.assertIn("Указатель", str(self.index.search("", paths=["guide.md"])["hits"]))
        spec.write_text(spec.read_text().replace('"spydell:nav"', '"spydell:unknown"'))
        updated = self.index.search("Экран")
        self.assertIn("guide.md", {h["path"] for h in updated["hits"]})
        self.assertNotIn("unrelated.md", {h["path"] for h in updated["hits"]})

    def test_one_hop_for_references_but_required_edges_recurse(self):
        self.write(SPEC, "# Checkout\n[contract](../../../terms.md)")
        self.write("terms.md", '[other](unrelated.md) [rule](a.md "spydell:rule")')
        self.write("a.md", '[req](b.md "spydell:req")')
        self.write("b.md", 'MUST retain orders [cycle](a.md "spydell:rule")')
        self.write("unrelated.md", "Never requested")
        result = self.index.search("Checkout", paths=[SPEC])
        self.assertEqual({h["path"] for h in result["hits"]}, {SPEC, "terms.md", "a.md", "b.md"})
        self.assertNotIn("unrelated.md", self.index._cache)
        self.assertIn("MUST retain orders", str(result))
        self.assertFalse(result["issues"])
        self.assertIn("unrelated.md", {h["path"] for h in self.index.search(
            "other", paths=["terms.md"])["hits"]})
        (self.root / "b.md").unlink()
        self.assertIn("b.md", str(self.index.search("Checkout", paths=[SPEC])["issues"]))

    def test_nested_typed_link_keeps_parentheses_in_destination(self):
        self.write(SPEC, "# Checkout\n[terms](../../../terms.md)")
        self.write("terms.md", '[R1](spec(v2).md "spydell:req")')
        self.write("spec(v2).md", "### Requirement: R1 Orders\nMUST persist.\n"
                   "#### Scenario: Retry\nKeep original order.")
        result = self.index.search("Checkout", paths=[SPEC])
        self.assertFalse(result["issues"])
        self.assertEqual([h["line"] for h in result["hits"] if "req" in h.get("link_types", [])], [1, 3])
        self.assertIn("Keep original order", str(result["hits"]))

    def test_nested_condition_does_not_spread_across_table_cells(self):
        self.write(SPEC, "# Checkout\n[terms](../../../terms.md)")
        self.write("terms.md", "| MUST read [policy](policy.md) | [example](missing.md) |")
        self.write("policy.md", "Keep orders.")
        result = self.index.search("Checkout", paths=[SPEC])
        self.assertFalse(result["issues"])
        self.assertIn("Keep orders.", str(result["hits"]))
        self.assertEqual({h["path"] for h in result["hits"]}, {SPEC, "terms.md", "policy.md"})

    def test_typed_links_preserve_rules_requirements_and_evidence(self):
        self.write(SPEC, (
            "### Requirement: F1 Экран\n"
            '[правило](../../../policy.md "spydell:rule")\n'
            "[требование](../../../need.md 'spydell:req')\n"
            '[отчёт](../../../proof.md (spydell:evid))\n'
            '[старый источник](../../../legacy.md)\n'
        ))
        for path, body in (("policy.md", "Правило"), ("need.md", "Требование"),
                           ("proof.md", "Отчёт"), ("legacy.md", "Старый источник")):
            self.write(path, body)
        result = self.index.search("Экран")
        by_path = {h["path"]: h for h in result["hits"]}
        for path, typ in (("policy.md", "rule"), ("need.md", "req"), ("proof.md", "evid")):
            self.assertEqual(by_path[path]["link_types"], [typ])
            self.assertTrue(by_path[path]["required"])
        self.assertIn("legacy.md", by_path)
        self.assertNotIn("link_types", by_path["legacy.md"])
        self.assertFalse(result["issues"])
        self.assertIn("не подтверждает проверку", str(result["notes"]))

        deferred = self.index.search("Экран", defer_evidence=True)
        self.assertNotIn("proof.md", {h["path"] for h in deferred["hits"]})
        self.assertIn("policy.md", {h["path"] for h in deferred["hits"]})
        self.assertIn("need.md", {h["path"] for h in deferred["hits"]})
        self.assertIn("Свидетельства отложены", str(deferred["issues"]))
        self.assertEqual(deferred["deferred_evidence"][0]["target"], "proof.md")

    def test_typed_external_source_is_not_silently_complete(self):
        self.write(SPEC, '### Requirement: F1 Экран\n[правило](https://example.com/rule "spydell:rule")')
        result = self.index.search("Экран")
        self.assertIn("внешний типизированный источник не прочитан", str(result["issues"]))

    def test_json_evidence_is_read_as_evidence_not_contract_or_markdown(self):
        self.write(SPEC, '### Requirement: F1 Экран\n[отчёт](../../../result.json "spydell:evid")')
        self.write("result.json", '{"status":"passed","note":"[пример](missing.md)"}')
        result = self.index.search("Экран")
        evidence = next(h for h in result["hits"] if h["path"] == "result.json")
        self.assertIn('"status":"passed"', evidence["text"])
        self.assertEqual(evidence["link_types"], ["evid"])
        self.assertNotIn("result.json", result["contracts"])
        self.assertFalse(result["issues"])
        self.assertIn("не подтверждает проверку", str(result["notes"]))

    def test_large_evidence_is_unavailable_not_silently_truncated(self):
        from spydell.index import MAX_EVIDENCE_BYTES

        self.write(SPEC, '### Requirement: F1 Экран\n[отчёт](../../../result.json "spydell:evid")')
        self.write("result.json", "x" * (MAX_EVIDENCE_BYTES + 1))
        result = self.index.search("Экран")
        self.assertNotIn("result.json", {h["path"] for h in result["hits"]})
        self.assertIn("result.json", str(result["issues"]))

    def test_json_evidence_does_not_follow_symbolic_links(self):
        self.write(SPEC, '### Requirement: F1 Экран\n[отчёт](../../../result.json "spydell:evid")')
        self.write("secret.json", '{"secret":"не включать"}')
        (self.root / "result.json").symlink_to(self.root / "secret.json")
        result = self.index.search("Экран")
        self.assertIn("result.json", str(result["issues"]))
        self.assertNotIn("не включать", str(result["hits"]))

    def test_evidence_and_contract_modes_do_not_replace_each_other(self):
        self.write(SPEC, '### Requirement: F1 Экран\n'
                   '[отчёт](../../../api.yaml "spydell:evid")\n'
                   '[правило](../../../api.yaml "spydell:rule")')
        self.write("api.yaml", "openapi: 3.1.0\ninfo: {version: v1}\n")
        result = self.index.search("Экран")
        self.assertIn("api.yaml", result["contracts"])
        self.assertEqual(result["contract_link_types"]["api.yaml"], ["rule"])
        raw = next(h for h in result["hits"] if h["path"] == "api.yaml")
        self.assertEqual(raw["link_types"], ["evid"])

    def test_overlapping_addresses_keep_wider_condition_and_links(self):
        self.write(SPEC, '### Requirement: F1 Экран\n'
                   '[short](../../../policy.md#L1 "spydell:evid")\n'
                   '[full](../../../policy.md#L1-L2 "spydell:rule")')
        self.write("policy.md", "Start\nMUST read [terms](terms.md)")
        self.write("terms.md", "Do not replace previous orders.")
        result = self.index.search("Экран")
        self.assertIn("Do not replace", str(result["hits"]))
        policy = next(h for h in result["hits"] if h["path"] == "policy.md")
        self.assertEqual(policy["link_types"], ["evid", "rule"])
        self.assertIn("MUST read", policy["text"])

    def test_mixed_link_types_on_same_target_are_preserved(self):
        self.write(SPEC, '### Requirement: F1 Экран\n'
                   '[правило](../../../policy.md "spydell:rule")\n'
                   '[требование](../../../policy.md "spydell:req")')
        self.write("policy.md", "Текст правила")
        result = self.index.search("Экран")
        hit = next(h for h in result["hits"] if h["path"] == "policy.md")
        self.assertEqual(hit["link_types"], ["req", "rule"])

        self.write(SPEC, '### Requirement: F1 Экран\n'
                   '[свидетельство](../../../policy.md "spydell:evid")\n'
                   '[правило](../../../policy.md "spydell:rule")')
        deferred = self.index.search("Экран", defer_evidence=True)
        hit = next(h for h in deferred["hits"] if h["path"] == "policy.md")
        self.assertIn("rule", hit["link_types"])
        self.assertIn("Свидетельства отложены", str(deferred["issues"]))

    def test_required_link_still_followed_if_same_target_is_navigation(self):
        from spydell.verification import _references

        self.write(SPEC, (
            "### Requirement: F1 Экран\n"
            "[Карта](../../../policy.md \"spydell:nav\")\n"
            "[Правило](../../../policy.md)\n"
        ))
        self.write("policy.md", "Нельзя утрачивать данные.")
        result = self.index.search("Экран")
        self.assertIn("Нельзя утрачивать", str(result["hits"]))
        self.assertEqual(list(links.links('[x](policy.md "spydell:nav")')),
                         [("x", "policy.md")])
        self.assertEqual([row[2] for row in _references('[x](policy.md "spydell:nav")')],
                         ["policy.md"])

    def test_navigation_map_does_not_choose_decision_scope(self):
        self.write(MAP, "| R9_Q11 | №11 | Первый источник |")
        other = MAP.replace("pay", "other")
        self.write(other, "| R9_Q11 | №11 | Другой источник |")
        self.write(PROPOSAL, '[Карта](../../../docs/.spydell/pay/map.md "spydell:nav")')
        result = self.index.search("R9_Q11", change="next")
        self.assertEqual({MAP, other}, {h["path"] for h in result["hits"]})
        self.assertTrue(result["issues"])

    def test_code_examples_are_not_followed_as_links(self):
        self.write(SPEC, (
            "### Requirement: F1 Экран\n"
            "Пример: `[ошибка](../../../missing-inline.md)`.\n"
            "```md\n[ошибка](../../../missing-fence.md)\n```\n"
            "[условие](../../../policy.md#для-клиента)\n"
        ))
        self.write("policy.md", "# Для клиента\nНельзя терять данные.")
        result = self.index.search("Экран")
        self.assertFalse(result["issues"])
        self.assertIn("Нельзя терять", str(result["hits"]))
        self.assertEqual(list(links.references(
            '`[пример](missing.md)` [условие](policy.md "human title")'
        )), [("условие", "policy.md", "human title")])
        self.assertEqual(list(links.references('[`R9_Q11`](policy.md)')),
                         [("`R9_Q11`", "policy.md", "")])
        self.assertEqual(list(links.references("[a](policy.md 'spydell:req') [b](proof.md (spydell:evid))")),
                         [("a", "policy.md", "spydell:req"), ("b", "proof.md", "spydell:evid")])
        self.assertEqual(list(links.references('```bad `info`\n[условие](policy.md)')),
                         [("условие", "policy.md", "")])

    def test_distinct_roots(self):
        self.write("A/" + MAP, "| R9_Q11 | №11 | Первый |")
        self.write("B/" + MAP, "| R9_Q11 | №11 | Второй [проверка](policy.md) |")
        self.write("B/docs/.spydell/pay/policy.md", "").write_bytes(b"\xff")
        self.assertIn("Первый", str(Index(self.root / "A").search("№11")))
        second = Index(self.root / "B").search("№11")
        self.assertNotIn("Первый", str(second))
        self.assertIn("Второй", str(second))
        self.assertIn("policy.md", str(second["issues"]))

    def test_archive(self):
        self.write("AGENTS.md", "Хранение по правилам")
        self.write(MAP, "| R3_Q1 | №1 | Хранение решено |")
        self.write("docs/note.md", "Хранение прочее")
        self.write(SPEC, "Хранение 30 дней")
        self.write(DELTA, "Хранение 7 дней")
        first = self.index.search("Хранение")
        self.assertEqual(
            {"spec", "change", "rule", "decision"}, {h["kind"] for h in first["hits"]}
        )
        archive = self.root / "openspec/changes/archive/old"
        archive.parent.mkdir(parents=True)
        (self.root / CHANGE).rename(archive)
        self.write(SPEC, "Хранение 90 дней")
        current = self.index.search("Хранение")
        self.assertIn("90 дней", str(current))
        self.assertNotIn("7 дней", str(current))
        history = self.index.search("Хранение", history=True)
        self.assertEqual(
            ["Хранение 7 дней"],
            [h["text"] for h in history["hits"] if h["kind"] == "history"],
        )
        self.assertEqual(current, self.index.search("Хранение"))
        self.write(
            SPEC, "Хранение [ранее](../../changes/archive/old/specs/pay/spec.md)"
        )
        self.assertEqual("history", self.index.search("Хранение")["hits"][-1]["kind"])

    def test_cjm(self):
        self.write("docs/cjm.md", "# Шаг оплаты\n[ошибка](error.md#отказ)")
        self.write(
            "docs/error.md",
            "# Отказ\n[Кнопка](component.md#disabled)\n[макет](view.pen#screen8)\n# Успех\nДругой экран",
        )
        self.write("docs/component.md", "# Disabled\n[цвет](tokens.md#danger)")
        self.write("docs/tokens.md", "# Danger\nRed500 [назад](cjm.md#шаг-оплаты)")
        self.write("docs/view.pen", "Не открывать")
        result = self.index.search("Шаг оплаты")
        self.assertEqual(4, len(result["hits"]))
        self.assertFalse(result["issues"])
        self.assertIn("screen8", str(result))
        self.assertIn("Red500", str(result))
        self.assertNotIn("Успех", str(result))
        self.assertNotIn("Не открывать", str(result))
        self.assertIn("не проверен", str(result["notes"]))
        self.write(
            "docs/error.md", "# Отказ\n[макет](missing.pen) [цвет](tokens.md#old)"
        )
        result = self.index.search("Шаг оплаты")
        self.assertIn("идентификатор", str(result["issues"]))
        self.assertIn("missing.pen", str(result["issues"]))
        self.assertIn("tokens.md#old", str(result["issues"]))

    def test_code_and_contracts(self):
        self.write(
            SPEC,
            "#### Scenario: Восстановление\n[код](../../../src/service.py#L2-L3) [проверка](../../../tests/test_service.py#L1) [api](../../../api.yaml) [proto](../../../api.proto)",
        )
        self.write("src/service.py", "пропуск\nобработчик\nвозврат\nпропуск")
        self.write("tests/test_service.py", "проверка\nпропуск")
        self.write("src/other.py", "Восстановление")
        self.write("api.yaml", "openapi: 3")
        self.write("api.proto", "service Demo")
        result = self.index.search("Восстановление")
        self.assertEqual(["api.proto", "api.yaml"], result["contracts"])
        self.assertEqual(["spec", "code", "test"], [h["kind"] for h in result["hits"]])
        self.assertNotIn("пропуск", str(result))
        self.assertNotIn("src/other.py", self.index._cache)
        self.assertTrue(result["notes"])
        self.assertIn(
            "обработчик", str(self.index.search("", paths=["src/service.py#L2"]))
        )

    def test_no_sideways_reads(self):
        root = self.root / "root"
        self.write("other.md", "чужой")
        self.write("root/docs/inner/.git/HEAD", "чужой")
        self.write("root/docs/inner/map.md", "чужой")
        self.write("root/docs/.spydell/secrets.md", "чужой")
        self.write("root/.git/key.md", "чужой")
        (root / "link.md").symlink_to(self.root / "other.md")
        targets = [
            "../other.md",
            str(self.root / "other.md"),
            "link.md",
            ".git/key.md",
            "docs/inner/map.md",
            "docs/.spydell/secrets.md",
        ]
        index = Index(root)
        result = index.search("", paths=targets)
        self.assertFalse(result["hits"])
        self.assertTrue(result["issues"])
        self.write("root/AGENTS.md", "Запрет [адрес](../other.md) [адрес](link.md)")
        result = index.search("Запрет")
        self.assertEqual(2, len(result["issues"]))
        self.assertNotIn("чужой", str(result))

    def test_full_package(self):
        self.write(DELTA, "### Requirement: R10\n\nПолный текст\n")
        self.write(PROPOSAL, "# Пакет\n\nПредложение")
        self.write("openspec/changes/other/proposal.md", "Чужой пакет")
        result = self.index.search("", change="next", full=True)
        self.assertEqual({DELTA, PROPOSAL}, {h["path"] for h in result["hits"]})
        for hit in result["hits"]:
            self.assertEqual((self.root / hit["path"]).read_text(), hit["text"])

    def test_dependency_lookup_uses_the_graph_field_outside_quoted_basis(self):
        self.write(CHANGE + "tasks.md",
                   '- [ ] 1.1 First. Зависит от — нет.\n'
                   '- [ ] 1.2 Other. Depends on none.\n'
                   '- [ ] 1.3 Last. Execution: light/low; Parallel: none; '
                   'Basis: "depends on 1.2". Depends on 1.1.')
        result = self.index.search("1.3")
        self.assertFalse(result["issues"])
        self.assertEqual({hit["line"] for hit in result["hits"]}, {1, 3})

    def test_dependencies_and_candidates(self):
        tasks = CHANGE + "tasks.md"
        self.write(
            tasks,
            "- [ ] 1.1 Проверить вход. Зависит от — нет.\n- [ ] 1.2 Проверить вход. Зависит от — нет.",
        )
        self.assertEqual(1, len(self.index.search("1.2")["hits"]))
        self.write(
            tasks,
            "- [ ] 1.1 Первая. Зависит от — нет.\n- [ ] 1.2 Проверить вход. Зависит от 1.1.",
        )
        result = self.index.search("1.2")
        self.assertEqual(2, len(result["hits"]))
        self.assertTrue(result["hits"][1]["required"])
        self.write(SPEC, "#### Scenario: restore\nЗапуск.")
        self.write("tests/test_restore.py", "def test_restore(): pass")
        possible = self.index.search("restore", paths=[SPEC, "tests/test_restore.py"])
        self.assertTrue(all(not h["required"] for h in possible["hits"]))
        self.assertIn("Покрытие не подтверждено", str(possible))
