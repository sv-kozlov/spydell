"""Plan migrations operate on source text and retain the same machine-readable meaning."""

import unittest

from spydell import links, migrate, priorities
from spydell.migrate_tasks import translate

TASKS = "openspec/changes/records/tasks.md"
QUEUE = "openspec/priorities.md"


class MigrateTasks(unittest.TestCase):
    def converted(self, source, name=TASKS):
        result = translate(name, source)
        self.assertEqual(translate(name, result), result)
        return result

    def test_hierarchy_and_order(self):
        plan = (
            "Цель проекта: Вернуть запись.\r\nГлавный эпик: E-1\r\n"
            "## Инициатива И1 — Выбор\r\n### Эпик E-1 — Запись\r\n"
            "MVP: 1.1\r\nПриёмка: 1.2\r\n#### Задача A — Чтение\r\n"
            '- [x] 1.1 <a id="task-1-1"></a>Открыть. Зависит от — нет.  \r\n'
            "- [ ] 1.2 Проверить.\r\n  Области: [api, ui] [профили: user, contract] "
            "[обязательные-навыки.verify: spydell-qa] Зависит от 1.1."
        )
        result = self.converted(plan)
        self.assertEqual(result, (
            "Project goal: Вернуть запись.\r\nMain epic: E-1\r\n"
            '## Initiative И1 — Выбор\r\n<a id="инициатива-и1--выбор"></a>\r\n'
            '### Epic E-1 — Запись\r\n<a id="эпик-e-1--запись"></a>\r\n'
            "MVP: 1.1\r\nAcceptance: 1.2\r\n"
            '#### Task A — Чтение\r\n<a id="задача-a--чтение"></a>\r\n'
            '- [x] 1.1 <a id="task-1-1"></a>Открыть. Depends on none.  \r\n'
            "- [ ] 1.2 Проверить.\r\n  Areas: [api, ui] [profiles: user, contract] "
            "[required-skills.verify: spydell-qa] Depends on 1.1."
        ))
        self.assertEqual(migrate._graph([(TASKS, plan)]), migrate._graph([(TASKS, result)]))
        for anchor in ("эпик-e-1--запись", "epic-e-1--запись"):
            parts = links.address(TASKS, result, list(links.parse(TASKS, result)), anchor)
            self.assertEqual(parts[0].heading, "Epic E-1 — Запись")

    def test_preserve_non_fields(self):
        untouched = (
            "## Задача дня\nЗависит от 1.2. Области: [не менять]\n"
            "> Главный эпик: цитата\n    Цель проекта: пример\n"
            "~~~md\n### Эпик A — Пример\n- [ ] 1.1 Зависит от 9.9.\n~~~\n"
            "<!--\n## Инициатива A — Пример\n-->\n"
            "- [ ] 1.1 График не зависит от страницы. "
            "`echo 'Области: [api] Зависит от 8.3.'` [профили: user](./help.md) "
            '<!-- Области: [нет] --> Execution: strong/high; Parallel: none; '
            'Basis: "Проверка \\"q\\" зависит от 1.2". '
        )
        self.assertEqual(self.converted(untouched + "Зависит от — нет."), untouched + "Depends on none.")
        english = "- [ ] 2.1 Работа. Depends on 1.2,1.1. Areas: [api]\n"
        self.assertEqual(self.converted(english), english)
        self.assertEqual(translate("proposal.md", untouched), untouched)

    def test_archive_and_scoped_blockers(self):
        plan = (
            "Требует архив: base\nПредварительно: задачи не начинаются до архива `core`.\n"
            "## 1. Основа (blocked-by: архив base)\n"
            "- [ ] 1.1 База. blocked-by: нет\n"
            "- [ ] 1.2 Экран.\n  - repository: ui\n  - blocked-by: архив core, 1.1\n"
            "\n- blocked-by: нет\n"
        )
        result = self.converted(plan)
        self.assertIn("Requires archive: base\nProvisional: tasks wait for archive `core`.\n", result)
        self.assertIn("## 1. Основа (blocked-by: archive base)\n", result)
        self.assertIn("- [ ] 1.1 База. blocked-by: none\n", result)
        self.assertTrue(result.endswith("  - blocked-by: archive core, 1.1\n\n- blocked-by: нет\n"))

    def test_only_complete_blockers_and_visible_continuations(self):
        source = (
            "- [ ] 1.1 Текст. <!--\r\n  Области: [dev] --> Зависит от — нет.\r\n"
            "    - blocked-by: `архив stage`, 1.2\r\n"
            "- [ ] 1.2 `blocked-by: нет`. blocked-by: нет решения\r\n"
            "- [ ] 1.3 Нет. blocked-by: `нет`\r\n"
            "- [ ] 1.4 Комментарий. <!--\r\n  - blocked-by: нет\r\n-->\r\n"
        )
        self.assertEqual(self.converted(source), source.replace("Зависит от — нет", "Depends on none")
                         .replace("`архив stage`", "`archive stage`").replace("`нет`", "`none`"))

    def test_priorities_mixed_language(self):
        plan = (
            "Цель проекта: Работать.\r\nПауза: core — По просьбе владельца\r\n"
            "| Приоритет |Эпик| Initiative  | Требует MVP |\r\n|---|---|---|---|\r\n"
            "| 1.1 | core/open | Инициатива | — |\r\n| 1.2 | core/view | Инициатива | core/open |"
        )
        result = self.converted(plan, QUEUE)
        self.assertEqual(result, plan.replace("Цель проекта:", "Project goal:")
                         .replace("Пауза:", "Pause:").replace("Приоритет", "Priority")
                         .replace("Эпик", "Epic").replace("Требует MVP", "Requires MVP"))
        self.assertEqual(priorities.priorities_text(result), priorities.priorities_text(plan))

    def test_reject_ambiguities(self):
        for text in (
            "## Инициатива I1 — Доступ\n## Initiative I1 — Доступ",
            "### Эпик A — Чтение\n### Epic A — Запись",
            "Цель проекта: Сохранить\nProject goal: Прочитать",
            "- [ ] 1.1 Работа. Depends on none. Зависит от — нет.",
            "- [ ] 1.1 Работа. Области: [api] Areas: [ui]",
            "- [ ] 1.1 Работа. [профили: user] [profiles: system]",
            '- [ ] 1.1 Работа. Execution: light/low; Parallel: none; Basis: "Зависит от 1.2.',
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                translate(TASKS, text)
        with self.assertRaises(ValueError):
            translate(QUEUE, "Цель проекта: A\n| Эпик | Epic | Приоритет | Требует MVP |\n|---|---|---|---|\n")
