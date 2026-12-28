# Предварительная ведомость прямых связей

База: `82a6f06f7b3027cebd87a10cf419499db3a55fdb`. Редакция плана: `83ddc336937b6529968e9893da4c619f7136f76c4b9d4c3979216d793d0693b3`.

Только прямые Markdown-ссылки из столбца реализации: локальные изменения и неотслеживаемые файлы. Ссылки на каталоги включают изменённые вложенные файлы. Косвенные зависимости, смысловые связи, генерация и окружение не охвачены. Изменение ссылки не доказывает ни регрессию, ни применимость прежнего свидетельства.

## Сводка

- rows: 332
- direct_changed_rows: 190
- check_ids: 228
- qa_ids: 77
- technical_ids: 151
- direct_changed_check_ids: 127
- direct_changed_qa_ids: 43
- direct_changed_technical_ids: 84

## Строки

| Строка | Требование / исход | Проверки | Изменённые прямые ссылки |
|---|---|---|---|
| acceptance/spec-matrix.md:9 | R1 Выбор этапа по поручению / Локальная правка | Маршрутизация | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:10 | R1 Выбор этапа по поручению / Отдельная спецификация | Маршрутизация | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:11 | R1 Выбор этапа по поручению / Несколько областей | Q01 | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:149 | R1 Выбор этапа по поручению / Локальная задача оказалась изменением договора | Маршрутизация / переход к договору | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:12 | R1 Выбор этапа по поручению / Явный выбор штатного навыка | Маршрутизация | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:13 | R2 Однозначная цель записи / Чужое хранилище по умолчанию | CLI / два корня | не найдены |
| acceptance/spec-matrix.md:14 | R2 Однозначная цель записи / Связанный проект | CLI / хранилище | не найдены |
| acceptance/spec-matrix.md:15 | R2 Однозначная цель записи / Неоднозначное продолжение | CLI / отказ | не найдены |
| acceptance/spec-matrix.md:16 | R3 Совместимость с CLI / Штатный CLI без навыков | CLI / чистая среда | spydell/actions.py |
| acceptance/spec-matrix.md:17 | R3 Совместимость с CLI / Иная схема | CLI / иная схема, Q69 | spydell/actions.py |
| acceptance/spec-matrix.md:18 | R3 Совместимость с CLI / Невозможно прочитать состояние | CLI / отказ | spydell/actions.py |
| acceptance/spec-matrix.md:95 | R4 Свобода метода в пределах поручения / Равноценные способы | Q09 | skills/spydell/SKILL.md |
| acceptance/spec-matrix.md:96 | R4 Свобода метода в пределах поручения / Метод задан явно | Q09 | skills/spydell/SKILL.md |
| acceptance/spec-matrix.md:97 | R4 Свобода метода в пределах поручения / Выбор изменяет обязательство | Q09 | skills/spydell/SKILL.md |
| acceptance/spec-matrix.md:98 | R5 Пересмотр плана по фактам / Найдено готовое доказательство | Q09 | не найдены |
| acceptance/spec-matrix.md:99 | R5 Пересмотр плана по фактам / Гипотеза опровергнута | Q09 | не найдены |
| acceptance/spec-matrix.md:100 | R5 Пересмотр плана по фактам / Действие перестало давать сведения | Q09 | не найдены |
| acceptance/spec-matrix.md:101 | R6 Выбор по компетенции / Нет внешнего профиля | Q09 | skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:102 | R6 Выбор по компетенции / Чужой шаблон задаёт лишнее правило | Q09 | skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:114 | R7 Семь действий и планирование очереди / Заказано только обновление | Маршрутизация / семь поручений | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:115 | R7 Семь действий и планирование очереди / Проверка без завершения | Маршрутизация / семь поручений | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:328 | R7 Семь действий и планирование очереди / Очередь без запуска | test_priorities.ProjectQueue.test_project_cycle_and_local_gates | не найдены |
| acceptance/spec-matrix.md:116 | R8 Сохранение функций при переносе методик / Запрос прежней функции | Q11 | не найдены |
| acceptance/spec-matrix.md:117 | R8 Сохранение функций при переносе методик / Обнаружена потеря возможности | Переход / пять методик | не найдены |
| acceptance/spec-matrix.md:134 | R8 Сохранение функций при переносе методик / Сравнение ещё не завершено | retire_four_of_five, test_transferred_methods.TransferredMethods.test_method_lookup_is_scoped_to_one_guide, Q11 | не найдены |
| acceptance/spec-matrix.md:139 | R9 Единая библиотека методик / Полный переход | Установка / состав и маршрутизация, Q44 | evals/routing.json, skills/spydell-interviewer/SKILL.md, tests/test_install.py |
| acceptance/spec-matrix.md:140 | R9 Единая библиотека методик / Явный запрос ТРИЗ | Q11 | не найдены |
| acceptance/spec-matrix.md:141 | R9 Единая библиотека методик / Выбор по предмету задачи | Библиотека / повторная доставка без внешних ролей | не найдены |
| acceptance/spec-matrix.md:147 | R9 Единая библиотека методик / Ссылка из действующей методики | Библиотека / дерево метрик и поля определения | не найдены |
| acceptance/spec-matrix.md:175 | R10 Утилита чтения поверх OpenSpec / Просмотр без побочных действий | Утилита / неизменность источников | не найдены |
| acceptance/spec-matrix.md:176 | R10 Утилита чтения поверх OpenSpec / Готовность CLI при незакрытой зависимости | Q23 | не найдены |
| acceptance/spec-matrix.md:177 | R10 Утилита чтения поверх OpenSpec / Пропуск в цепочке проверок | Утилита / актуальность свидетельств | не найдены |
| acceptance/spec-matrix.md:178 | R10 Утилита чтения поверх OpenSpec / Неполный ответ штатного CLI | Утилита / неполные данные | не найдены |
| acceptance/spec-matrix.md:320 | R10 Утилита чтения поверх OpenSpec / Смена пакета при завершении проверки | test_openspec_reader.NativeTests.test_finish_refuses_changes_during_archive_guidance | не найдены |
| acceptance/spec-matrix.md:179 | R11 Локальный поиск и зависимости / Изменение связи без обновления индекса | Утилита / повторное чтение графа | spydell/graph.py |
| acceptance/spec-matrix.md:180 | R11 Локальный поиск и зависимости / Текст запроса не совпал с договором | Утилита / полнота связей | spydell/graph.py |
| acceptance/spec-matrix.md:181 | R11 Локальный поиск и зависимости / Поиск без подключённых сервисов | Утилита / поиск и изоляция | spydell/graph.py |
| acceptance/spec-matrix.md:182 | R12 Контекст текущего действия / Точный вопрос по принятому решению | Q24 | не найдены |
| acceptance/spec-matrix.md:183 | R12 Контекст текущего действия / Раскрытие пакета по запросу | Контекст / раскрытие источников | не найдены |
| acceptance/spec-matrix.md:184 | R12 Контекст текущего действия / Превышение ради обязательного условия | Q24 | не найдены |
| acceptance/spec-matrix.md:185 | R12 Контекст текущего действия / Непереданное ограничение | Контекст / неполная передача | не найдены |
| acceptance/spec-matrix.md:319 | R12 Контекст текущего действия / Смена редакции между частями ответа | Q68 | не найдены |
| acceptance/spec-matrix.md:186 | R13 Повторное использование контекста / Повтор без изменений | Контекст / неизменная выдача | не найдены |
| acceptance/spec-matrix.md:187 | R13 Повторное использование контекста / Исправление и отзыв условия | Q25 | не найдены |
| acceptance/spec-matrix.md:188 | R13 Повторное использование контекста / Смена получателя или потеря основы | Q25 | не найдены |
| acceptance/spec-matrix.md:189 | R14 Общее ядро CLI и MCP / Сверка выводов CLI и MCP | Q26 | не найдены |
| acceptance/spec-matrix.md:190 | R14 Общее ядро CLI и MCP / Работа при отключённом MCP | CLI / автономное выполнение | не найдены |
| acceptance/spec-matrix.md:191 | R15 Инструменты MCP и границы записи / Вопрос без обязательной второй команды | Q26 | не найдены |
| acceptance/spec-matrix.md:192 | R15 Инструменты MCP и границы записи / Прямой вызов проверки по имени | Q26 | не найдены |
| acceptance/spec-matrix.md:193 | R15 Инструменты MCP и границы записи / Отказ от неподдерживаемой операции | MCP / границы операций, test_resource_writer.ResourceWriterTests.test_invalid_dependency_creates_no_maps | не найдены |
| acceptance/spec-matrix.md:321 | R15 Инструменты MCP и границы записи / Чтение до восстановления | test_resource_editor.ResourceEditorTests.test_read_does_not_initialize_and_recovery_blocks_init | spydell/resource_editor.py |
| acceptance/spec-matrix.md:322 | R15 Инструменты MCP и границы записи / Изменение по устаревшей редакции | test_resource_editor.ResourceEditorTests.test_conflict_prevents_overwrite_and_unrelated_change_is_preserved | spydell/resource_editor.py |
| acceptance/spec-matrix.md:323 | R15 Инструменты MCP и границы записи / Повтор записи вопросов | test_question_resources.QuestionResourcesTests.test_write_and_repeat_do_not_renumber | не найдены |
| acceptance/spec-matrix.md:324 | R15 Инструменты MCP и границы записи / Повтор комплекта ресурсов | test_transaction.BundleTests.test_related_items_and_matrix_are_recorded_once | не найдены |
| acceptance/spec-matrix.md:325 | R15 Инструменты MCP и границы записи / Восстановление прерванной записи | test_transaction.TransactionTests.test_interruption_restores_partial_commit_and_blocks_writers | не найдены |
| acceptance/spec-matrix.md:326 | R15 Инструменты MCP и границы записи / Перенос после изменения ссылки | test_relocate.RelocateTests.test_changed_link_source_invalidates_preview | не найдены |
| acceptance/spec-matrix.md:194 | R16 Автоматический разбор документов / Первый запрос без подготовки индекса | Индекс / первый запрос | не найдены |
| acceptance/spec-matrix.md:195 | R16 Автоматический разбор документов / Обновление в живом процессе | Индекс / изменения рабочей копии | не найдены |
| acceptance/spec-matrix.md:196 | R16 Автоматический разбор документов / Изоляция результатов и неполное чтение | Индекс / смена области доступа | не найдены |
| acceptance/spec-matrix.md:197 | R17 Состав индекса первого выпуска / Текущая спецификация и активное изменение | Индекс / область автоматического чтения | не найдены |
| acceptance/spec-matrix.md:198 | R17 Состав индекса первого выпуска / Проверка обработчика по ссылке | Индекс / выборочное чтение кода | не найдены |
| acceptance/spec-matrix.md:199 | R17 Состав индекса первого выпуска / Историческое решение в выдаче | Q27 | не найдены |
| acceptance/spec-matrix.md:200 | R17 Состав индекса первого выпуска / Архивирование в текущей сессии | Индекс / смена статуса документа | не найдены |
| acceptance/spec-matrix.md:206 | R18 Различение требования, цели и факта / Три срока хранения | Q29 | не найдены |
| acceptance/spec-matrix.md:207 | R18 Различение требования, цели и факта / Переход без текущего дефекта | Q29 | не найдены |
| acceptance/spec-matrix.md:208 | R18 Различение требования, цели и факта / Черновик и неизвестная реализация | Источники / неполные основания | не найдены |
| acceptance/spec-matrix.md:209 | R19 Обоснованный приоритет источников / Исходный контракт и более новая копия | Источники / правило проекта | не найдены |
| acceptance/spec-matrix.md:210 | R19 Обоснованный приоритет источников / Замена только для одной версии | Источники / область замены | не найдены |
| acceptance/spec-matrix.md:211 | R19 Обоснованный приоритет источников / Новая дата без приоритета | Q30 | не найдены |
| acceptance/spec-matrix.md:214 | R20 Адреса документов и связей / Документы без дополнительной разметки | Связи / существующий Markdown | не найдены |
| acceptance/spec-matrix.md:215 | R20 Адреса документов и связей / Одинаковые номера в разных инициативах | Связи / неоднозначный номер | не найдены |
| acceptance/spec-matrix.md:218 | R21 Подтверждённые и возможные связи / Похожее название проверки | Q32 | не найдены |
| acceptance/spec-matrix.md:219 | R21 Подтверждённые и возможные связи / Уточнение связи по источнику или ответу | Q32 | не найдены |
| acceptance/spec-matrix.md:220 | R21 Подтверждённые и возможные связи / Предположение о зависимости задач | Связи / очередь исполнения | не найдены |
| acceptance/spec-matrix.md:228 | R22 Один запуск для CLI и MCP / CLI и MCP одной установки | Q35 | pyproject.toml |
| acceptance/spec-matrix.md:229 | R22 Один запуск для CLI и MCP / Смена проекта при общей установке | Запуск / раздельные корни | pyproject.toml, spydell/handoff.py, tests/test_delegation.py |
| acceptance/spec-matrix.md:230 | R22 Один запуск для CLI и MCP / Проверки доступны вне исходного репозитория | Запуск / автономность пакета | pyproject.toml |
| acceptance/spec-matrix.md:327 | R22 Один запуск для CLI и MCP / MCP из пакета Codex | evals.check_codex_mcp | не найдены |
| acceptance/spec-matrix.md:238 | R23 Проверка совместимости по действию / Успешная проверка без лишнего контекста | Диагностика / первый и повторный запрос | не найдены |
| acceptance/spec-matrix.md:239 | R23 Проверка совместимости по действию / Изменение окружения в текущей сессии | test_doctor.Diagnostics.test_schema_replaced_in_session, test_doctor.Diagnostics.test_replaced_build_and_selected_skill, Q73 | не найдены |
| acceptance/spec-matrix.md:240 | R23 Проверка совместимости по действию / Остановка только зависимой операции | Q37 | не найдены |
| acceptance/spec-matrix.md:241 | R24 Короткий вход и проверка действия / Короткий путь без загрузки остальных этапов | Q38 | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:242 | R24 Короткий вход и проверка действия / Одна проверка через два входа | Q38 | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:243 | R24 Короткий вход и проверка действия / Структура верна при ошибочном обещании | Q38 | skills/spydell/SKILL.md, spydell/actions.py |
| acceptance/spec-matrix.md:244 | R25 Чтение справочников по действию / Ограничение за пределами выбранного раздела | Q39 | spydell/actions.py |
| acceptance/spec-matrix.md:245 | R25 Чтение справочников по действию / Прямое чтение при недоступном ядре | Q39 | spydell/actions.py |
| acceptance/spec-matrix.md:254 | R26 Специалист по архитектуре / Прямой разбор архитектуры | Q44 | не найдены |
| acceptance/spec-matrix.md:255 | R26 Специалист по архитектуре / Одна граница в трёх профилях | Q44 | не найдены |
| acceptance/spec-matrix.md:256 | R26 Специалист по архитектуре / Локальная правка без архитектурного анализа | Q44 | не найдены |
| acceptance/spec-matrix.md:257 | R26 Специалист по архитектуре / Карта другого проекта | Q45 | не найдены |
| acceptance/spec-matrix.md:258 | R26 Специалист по архитектуре / Неполное покрытие зависимости | Q45 | не найдены |
| acceptance/spec-matrix.md:314 | R26 Специалист по архитектуре / Сохранность инструментов архитектуры при обновлении | Q64 | не найдены |
| acceptance/spec-matrix.md:301 | R27 Локальная команда внешнего ревью / Общий контроль для разных клиентов | Q60 | spydell/review_transport.py |
| acceptance/spec-matrix.md:302 | R27 Локальная команда внешнего ревью / Запрос на отправку через читающий интерфейс | Q60 | spydell/api.py, spydell/review_transport.py |
| acceptance/spec-matrix.md:303 | R27 Локальная команда внешнего ревью / Запасной провайдер под тем же контролем | Q60 | spydell/review_transport.py, tests/test_review_transport.py |
| acceptance/spec-matrix.md:50 | V1 Независимые выводы / Обнаружены пропуск и лишнее поведение | Ревью / контрольный набор | skills/spydell-spec-review/SKILL.md, skills/spydell/references/verification.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:51 | V1 Независимые выводы / Удаление и переименование | Ревью / дельты | skills/spydell/references/verification.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:52 | V1 Независимые выводы / Успешна только проверка структуры | Q05 | skills/spydell/references/verification.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:53 | V2 Приёмка на проверенной версии / Успешный прогон | Процесс / волна | skills/spydell-retro/SKILL.md, skills/spydell-verify/SKILL.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:54 | V2 Приёмка на проверенной версии / После проверки изменён код | Процесс / повтор | skills/spydell/references/wave-review.md, tests/test_evidence_boundaries.py |
| acceptance/spec-matrix.md:133 | V2 Приёмка на проверенной версии / Регрессия на смежном пути | Приёмка / чтение прежнего формата | skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:55 | V2 Приёмка на проверенной версии / Короткий маршрут | Процесс / короткий путь | skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:56 | V3 Пересмотр без потерь / Согласованное уточнение | CLI / пересмотр | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:159 | V3 Пересмотр без потерь / Сценарий изменён без переименования | test_verification.EvidenceTests.test_changed_obligation_same_name_and_adjacent_regression, Q16 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:57 | V3 Пересмотр без потерь / Код противоречит требованию | Q05 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:58 | C1 Синхронизация и архив / Запрошена только проверка | CLI / граница роли | spydell/actions.py |
| acceptance/spec-matrix.md:156 | C1 Синхронизация и архив / Одно имя у изменения и основной спецификации | CLI / два типа в одном хранилище | spydell/actions.py |
| acceptance/spec-matrix.md:59 | C1 Синхронизация и архив / Синхронизация до архива | CLI / sync | spydell/actions.py |
| acceptance/spec-matrix.md:60 | C1 Синхронизация и архив / Конфликт или неполная приёмка | CLI / конфликт | spydell/actions.py |
| acceptance/spec-matrix.md:161 | C1 Синхронизация и архив / Ссылка потеряется при переносе | Перенос / относительные пути | spydell/actions.py |
| acceptance/spec-matrix.md:61 | C1 Синхронизация и архив / Успешное завершение | CLI / архив | spydell/actions.py |
| acceptance/spec-matrix.md:62 | C1 Синхронизация и архив / Операция прервана | CLI / прерывание | spydell/actions.py |
| acceptance/spec-matrix.md:93 | C1 Синхронизация и архив / Только архив при неперенесённых изменениях | CLI / граница архива | spydell/actions.py |
| acceptance/spec-matrix.md:94 | C1 Синхронизация и архив / Завершение отдельного дизайна | CLI / spydell-design | spydell/actions.py |
| acceptance/spec-matrix.md:160 | V4 Приёмка по доказательствам / Один сквозной исход и несколько задач | Интеграция / сочетание ревизий | skills/spydell/references/verification.md, tests/test_evidence_boundaries.py |
| acceptance/spec-matrix.md:110 | V4 Приёмка по доказательствам / Разные планы дают одинаковый вывод | Q09 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:158 | V4 Приёмка по доказательствам / Совпавшие названия сценариев | Покрытие / совпадение имён | skills/spydell/references/verification.md, tests/test_artifacts.py |
| acceptance/spec-matrix.md:111 | V4 Приёмка по доказательствам / Неудобный критерий исключён после провала | Q09, Q18 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:112 | V4 Приёмка по доказательствам / Достаточность достигнута | Q09 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:318 | V4 Приёмка по доказательствам / Два исхода с одним именем внутри требования | Q67 | skills/spydell/references/verification.md, tests/test_evidence_boundaries.py |
| acceptance/spec-matrix.md:157 | V5 Независимость заключений / Проверка до реализации | Допуск / глубина и риск | skills/spydell-spec-review/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/verification.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:119 | V5 Независимость заключений / Конфликт заключений | Q12 | skills/spydell-spec-review/SKILL.md, skills/spydell/references/verification.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:120 | V5 Независимость заключений / Автор сменил роль | Q12 | skills/spydell/references/verification.md, skills/spydell/references/wave-review.md |
| acceptance/spec-matrix.md:135 | V6 Обратимое обновление Spydell / Неполное покрытие перехода | Переход / пропуск одного профиля | не найдены |
| acceptance/spec-matrix.md:136 | V6 Обратимое обновление Spydell / Продолжение после обновления | transition_check.inspect, Q14 | skills/spydell/references/usage.md, tests/test_install.py |
| acceptance/spec-matrix.md:137 | V6 Обратимое обновление Spydell / Возврат с новым прогрессом | Переход / обновление, откат и повторное обновление | не найдены |
| acceptance/spec-matrix.md:138 | V6 Обратимое обновление Spydell / При откате теряются данные | transition_check.exercise, test_update.Update.test_owner_edit_after_restore_planning, Q71 | не найдены |
| acceptance/spec-matrix.md:315 | V6 Обратимое обновление Spydell / Прерванное переключение компонентов | Q65 | не найдены |
| acceptance/spec-matrix.md:142 | V7 Переход на новые способы вызова / Предложение без записи | test_migration.MigrationTests.test_preview_partial_conflict_confirm_repeat, Q15 | не найдены |
| acceptance/spec-matrix.md:143 | V7 Переход на новые способы вызова / Выборочная замена | test_migration.MigrationTests.test_preview_partial_conflict_confirm_repeat, Q15 | не найдены |
| acceptance/spec-matrix.md:144 | V7 Переход на новые способы вызова / Конфликт с правкой владельца | test_migration.MigrationTests.test_preview_partial_conflict_confirm_repeat, test_migration.MigrationTests.test_rollback_preserves_later_work_and_refuses_edited_fragment, Q15, Q70 | не найдены |
| acceptance/spec-matrix.md:145 | V7 Переход на новые способы вызова / Проверка не завершена | Обновление / отказ, неоднозначность и недоступный путь | не найдены |
| acceptance/spec-matrix.md:148 | V7 Переход на новые способы вызова / Общая установка двух проектов | Обновление / общий и изолированный варианты | не найдены |
| acceptance/spec-matrix.md:146 | V7 Переход на новые способы вызова / Обновление завершено | Обновление / повторное применение | не найдены |
| acceptance/spec-matrix.md:221 | V8 Сопровождение ссылок при переносе / Перенос с проверкой входящих ссылок | Перенос / относительные ссылки и разделы | не найдены |
| acceptance/spec-matrix.md:222 | V8 Сопровождение ссылок при переносе / Просмотр переноса без полномочий на запись | Перенос / границы поручения | не найдены |
| acceptance/spec-matrix.md:223 | V8 Сопровождение ссылок при переносе / Один потерянный объект и несколько кандидатов | Q33 | не найдены |
| acceptance/spec-matrix.md:224 | V8 Сопровождение ссылок при переносе / Файл найден, но раздел отсутствует | Перенос / потеря раздела | не найдены |
| acceptance/spec-matrix.md:225 | V9 Сохранение подтверждений при смене адреса / Переименование без изменения условий | Q34 | не найдены |
| acceptance/spec-matrix.md:226 | V9 Сохранение подтверждений при смене адреса / Тот же текст в другой области действия | Q34 | не найдены |
| acceptance/spec-matrix.md:227 | V9 Сохранение подтверждений при смене адреса / Невозможно сопоставить версии после переноса | Перенос / неизвестная исходная версия | не найдены |
| acceptance/spec-matrix.md:231 | V10 Пользовательская установка утилиты / Установка без изменений в проектах | Установка / изоляция проектов | INSTALL.md, docs/reader.md, pyproject.toml, tests/test_install.py |
| acceptance/spec-matrix.md:232 | V10 Пользовательская установка утилиты / Обновление общей команды | Q35 | INSTALL.md, pyproject.toml |
| acceptance/spec-matrix.md:233 | V10 Пользовательская установка утилиты / Возврат с общей установки | Установка / откат общей команды | INSTALL.md, pyproject.toml |
| acceptance/spec-matrix.md:234 | V11 Диагностика установки без изменений / Две сборки под одним номером | Q36 | не найдены |
| acceptance/spec-matrix.md:235 | V11 Диагностика установки без изменений / Общий файл и лишняя копия | Диагностика / ссылки и перекрытие | не найдены |
| acceptance/spec-matrix.md:236 | V11 Диагностика установки без изменений / Подключение без подтверждения работы | Q36, Q72 | не найдены |
| acceptance/spec-matrix.md:237 | V11 Диагностика установки без изменений / Несовместимая схема выбранного проекта | Диагностика / совместимость по действию | не найдены |
| acceptance/spec-matrix.md:330 | V12 Затраты за полную сессию / Расход ведущего на принятую задачу | Q76 | docs/reader.md, spydell/delegate.py, spydell/handoff.py, spydell/trial.py, tests/test_delegation.py |
| acceptance/spec-matrix.md:246 | V12 Затраты за полную сессию / Сокращение файла с ростом расходов | Q40 | spydell/delegate.py, tests/test_delegation.py |
| acceptance/spec-matrix.md:247 | V12 Затраты за полную сессию / Превышение ориентира ради остановки | Q40 | не найдены |
| acceptance/spec-matrix.md:249 | V13 Выбор версии по качеству и затратам / Приоритет улучшения без роста затрат | Q42 | не найдены |
| acceptance/spec-matrix.md:250 | V13 Выбор версии по качеству и затратам / Равное качество при экономии | Q42 | не найдены |
| acceptance/spec-matrix.md:251 | V13 Выбор версии по качеству и затратам / Существенный выигрыш с ростом затрат | Q43 | не найдены |
| acceptance/spec-matrix.md:252 | V13 Выбор версии по качеству и затратам / Ложная экономия за счёт пропуска проверки | Q43 | не найдены |
| acceptance/spec-matrix.md:253 | V13 Выбор версии по качеству и затратам / Неопределённый результат сравнения | Q43 | не найдены |
| acceptance/spec-matrix.md:259 | V14 Приёмка при архитектурном долге / Прежнее нарушение в изменённом модуле | Q46 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:260 | V14 Приёмка при архитектурном долге / Замена одного запрещённого вызова другим | Q46 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:261 | V14 Приёмка при архитектурном долге / Расширение прежнего обхода | Q46 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:262 | V14 Приёмка при архитектурном долге / Новое обнаружение после смены индексатора | Q47 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:263 | V14 Приёмка при архитектурном долге / Нет сопоставимой базы для важной связи | Q47 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:264 | V14 Приёмка при архитектурном долге / Обязательное условие для прежнего нарушения | Q47 | skills/spydell/references/verification.md |
| acceptance/spec-matrix.md:271 | V15 Проверка новых архитектурных ограничений / Критичное правило без готового генератора | Q50 | не найдены |
| acceptance/spec-matrix.md:272 | V15 Проверка новых архитектурных ограничений / Недорогая генерация для обычного ограничения | Q50 | не найдены |
| acceptance/spec-matrix.md:273 | V15 Проверка новых архитектурных ограничений / Пригодная проверка уже существует | Q50 | не найдены |
| acceptance/spec-matrix.md:274 | V15 Проверка новых архитектурных ограничений / Воспроизводимая проверка без генерации | Q50 | не найдены |
| acceptance/spec-matrix.md:275 | V15 Проверка новых архитектурных ограничений / Правило создано, нарушение пропущено | Q51 | не найдены |
| acceptance/spec-matrix.md:276 | V15 Проверка новых архитектурных ограничений / План контроля без реализации | Q51 | не найдены |
| acceptance/spec-matrix.md:277 | V16 Материалы для внешнего ревью / Минимальный фрагмент для разрешённого ревью | Q52 | spydell/review_transport.py |
| acceptance/spec-matrix.md:278 | V16 Материалы для внешнего ревью / Невозможно безопасно очистить пример | Q52 | spydell/review_transport.py |
| acceptance/spec-matrix.md:279 | V16 Материалы для внешнего ревью / Настройки другого проекта | Q52 | spydell/review_transport.py |
| acceptance/spec-matrix.md:280 | V16 Материалы для внешнего ревью / Смена получателя при сбое | Q52 | spydell/review_transport.py, tests/test_review_transport.py |
| acceptance/spec-matrix.md:281 | V16 Материалы для внешнего ревью / Повтор выходит за лимит | Q53 | spydell/review_transport.py |
| acceptance/spec-matrix.md:282 | V16 Материалы для внешнего ревью / Положительное мнение по неполному материалу | Q53 | spydell/review_transport.py |
| acceptance/spec-matrix.md:283 | V17 Разрешение проекта на внешнее ревью / Ревью в новой сессии того же проекта | Q54 | не найдены |
| acceptance/spec-matrix.md:284 | V17 Разрешение проекта на внешнее ревью / Узкое правило для одного изменения | Q54 | не найдены |
| acceptance/spec-matrix.md:285 | V17 Разрешение проекта на внешнее ревью / Расширение условий без согласования | Q54 | не найдены |
| acceptance/spec-matrix.md:286 | V17 Разрешение проекта на внешнее ревью / Отзыв перед повторной отправкой | Q55 | не найдены |
| acceptance/spec-matrix.md:287 | V17 Разрешение проекта на внешнее ревью / Полномочия нельзя подтвердить | Q55 | не найдены |
| acceptance/spec-matrix.md:329 | V18 Автоматическое внешнее ревью / Выбор проверяющего отдельно от исполнителя | Q75 | skills/spydell/references/verification.md, tests/test_delegation.py |
| acceptance/spec-matrix.md:288 | V18 Автоматическое внешнее ревью / Существенный риск до завершения волны | Q56 | spydell/review_transport.py |
| acceptance/spec-matrix.md:289 | V18 Автоматическое внешнее ревью / Разногласие после сверки фактов | Q56 | spydell/review_transport.py |
| acceptance/spec-matrix.md:290 | V18 Автоматическое внешнее ревью / Другое семейство для независимой оценки | Q56 | spydell/review_transport.py |
| acceptance/spec-matrix.md:291 | V18 Автоматическое внешнее ревью / Граница волны без дополнительных рисков | Q57 | spydell/review_transport.py |
| acceptance/spec-matrix.md:292 | V18 Автоматическое внешнее ревью / Последняя волна инициативы | Q57 | spydell/review_transport.py |
| acceptance/spec-matrix.md:293 | V18 Автоматическое внешнее ревью / Совпадение оснований и новая редакция | Q57 | spydell/review_transport.py |
| acceptance/spec-matrix.md:294 | V18 Автоматическое внешнее ревью / Внешнее мнение недоступно | Q57 | spydell/review_transport.py |
| acceptance/spec-matrix.md:317 | V18 Автоматическое внешнее ревью / Разные условия проверки частей одной волны | Q66 | spydell/review_transport.py |
| acceptance/spec-matrix.md:295 | V19 Замена недоступного внешнего ревью / Доступен другой разрешённый провайдер | Q58 | spydell/review_transport.py, tests/test_review_transport.py |
| acceptance/spec-matrix.md:296 | V19 Замена недоступного внешнего ревью / Ограничения при смене провайдера | Q58 | spydell/review_transport.py, tests/test_review_transport.py |
| acceptance/spec-matrix.md:297 | V19 Замена недоступного внешнего ревью / Независимая замена для обычной волны | Q59 | spydell/review_transport.py |
| acceptance/spec-matrix.md:298 | V19 Замена недоступного внешнего ревью / Нет независимого проверяющего для замены | Q59 | spydell/review_transport.py |
| acceptance/spec-matrix.md:299 | V19 Замена недоступного внешнего ревью / Внутренняя замена запрещена | Q59 | spydell/review_transport.py |
| acceptance/spec-matrix.md:300 | V19 Замена недоступного внешнего ревью / Возобновление после восстановления доступа | Q59 | spydell/review_transport.py |
| acceptance/spec-matrix.md:331 | V20 Общий бюджет внешнего ревью / Начальный предел новой попытки | Q53 | tests/test_delegation.py |
| acceptance/spec-matrix.md:304 | V20 Общий бюджет внешнего ревью / Конкуренция за остаток бюджета | Q61 | не найдены |
| acceptance/spec-matrix.md:305 | V20 Общий бюджет внешнего ревью / Обрыв после возможной отправки | Q61 | tests/test_review_transport.py |
| acceptance/spec-matrix.md:306 | V20 Общий бюджет внешнего ревью / Отзыв после резервирования | Q61 | не найдены |
| acceptance/spec-matrix.md:307 | V20 Общий бюджет внешнего ревью / Общий учёт недоступен | Q61 | не найдены |
| acceptance/spec-matrix.md:308 | V21 Распределение бюджета между машинами / Две машины без общего сервера | Q62 | не найдены |
| acceptance/spec-matrix.md:309 | V21 Распределение бюджета между машинами / Превышение лимита при распределении | Q62 | не найдены |
| acceptance/spec-matrix.md:310 | V21 Распределение бюджета между машинами / Новая установка без доступной доли | Q62 | не найдены |
| acceptance/spec-matrix.md:311 | V21 Распределение бюджета между машинами / Перенос свободного остатка | Q63 | не найдены |
| acceptance/spec-matrix.md:312 | V21 Распределение бюджета между машинами / Недоступная машина или спорное списание | Q63 | не найдены |
| acceptance/spec-matrix.md:313 | V21 Распределение бюджета между машинами / Подключение общего учёта в будущем | Q63 | не найдены |
| acceptance/spec-matrix.md:316 | V21 Распределение бюджета между машинами / Общий лимит изменения на двух машинах | Q62 | не найдены |
| acceptance/spec-matrix.md:19 | P1 Исследование и решения / Исследование без изменения проекта | Q01 | skills/spydell-grilling/SKILL.md, skills/spydell-interviewer/SKILL.md, skills/spydell/references/dialogue.md, skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:20 | P1 Исследование и решения / Зависимые вопросы | Q01, Q17 | skills/spydell-interviewer/SKILL.md, skills/spydell/references/dialogue.md, skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:154 | P1 Исследование и решения / Одно слово означает два результата | Q16 | skills/spydell/references/dialogue.md, skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:21 | P1 Исследование и решения / Нужен эксперимент | Q01 | skills/spydell/references/dialogue.md, skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:155 | P2 Содержание предложения / Действующая функция без основной спецификации | План / первая спецификация | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:22 | P2 Содержание предложения / Цель можно обойти | Q02 | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:23 | P2 Содержание предложения / Выбор границы теста | Q02 | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:24 | P2 Содержание предложения / Пересечение изменений | CLI / конфликт | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:25 | P3 Управляемое продолжение / Каркас и один шаг | CLI / по шагам | skills/spydell/references/preparation.md, spydell/actions.py |
| acceptance/spec-matrix.md:26 | P3 Управляемое продолжение / Прерванное планирование | CLI / возобновление | skills/spydell/references/preparation.md, spydell/actions.py |
| acceptance/spec-matrix.md:27 | P3 Управляемое продолжение / Поручение до дизайна | CLI / граница роли | skills/spydell/references/preparation.md, spydell/actions.py |
| acceptance/spec-matrix.md:28 | P3 Управляемое продолжение / Изменение без нового поведения | CLI / skip_specs | skills/spydell/references/preparation.md, spydell/actions.py |
| acceptance/spec-matrix.md:29 | P4 План проверки / У плана нет основания | Q02 | skills/spydell/references/preparation.md, tests/test_artifacts.py |
| acceptance/spec-matrix.md:30 | P4 План проверки / Полная подготовка | CLI / комплект | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:126 | P4 План проверки / Очерёдность подготовки | План / порядок документов | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:127 | P4 План проверки / Проверки общей функции | Q13 | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:128 | P4 План проверки / Проверка без пользовательского пути | План / фоновая служба | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:248 | P5 Размер блока вопросов / Делегирование простых решений | Q41 | skills/spydell/references/dialogue.md, skills/spydell/scripts/questions.py |
| acceptance/spec-matrix.md:162 | P5 Размер блока вопросов / Серия простых решений | Q19 | skills/spydell-grilling/SKILL.md, skills/spydell-interviewer/SKILL.md, skills/spydell/references/dialogue.md, skills/spydell/scripts/questions.py |
| acceptance/spec-matrix.md:163 | P5 Размер блока вопросов / Выбор с последствиями | Q19 | skills/spydell-interviewer/SKILL.md, skills/spydell/references/dialogue.md, skills/spydell/scripts/questions.py |
| acceptance/spec-matrix.md:164 | P5 Размер блока вопросов / Короткий ответ на сложный вопрос | Q19 | skills/spydell-interviewer/SKILL.md, skills/spydell/references/dialogue.md, skills/spydell/scripts/questions.py |
| acceptance/spec-matrix.md:165 | P6 Сквозные номера и частичные ответы / Возврат к пропущенным номерам | Q20 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:166 | P6 Сквозные номера и частичные ответы / Общий ответ в пределах блока | Q20 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:167 | P6 Сквозные номера и частичные ответы / Вопрос потерял смысл | Q20 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:168 | P7 Участие владельца в процессе / Ясная задача без опроса | Q17 | skills/spydell/SKILL.md, skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:169 | P7 Участие владельца в процессе / Существенный риск в сложной работе | Q21 | skills/spydell/SKILL.md, skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:170 | P8 Минимальный комплект документов / Повторное использование цели | Q22 | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:171 | P8 Минимальный комплект документов / Малая инициатива с одной поставкой | Q22 | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:172 | P8 Минимальный комплект документов / Появление второй поставки | Планирование / смена числа поставок | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:173 | P8 Минимальный комплект документов / Возврат по одной ссылке | Q22 | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:174 | P8 Минимальный комплект документов / Работа без документов | Маршрутизация / локальная правка | skills/spydell/references/preparation.md |
| acceptance/spec-matrix.md:212 | P9 Один вопрос на общий конфликт / Общий конфликт трёх профилей | Q30 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:213 | P9 Один вопрос на общий конфликт / Решение получено один раз | Q30 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:216 | P10 Явная замена решения / Частичная замена с сохранением истории | Q31 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:217 | P10 Явная замена решения / Предложение о замене без подтверждения | Q31 | skills/spydell/references/dialogue.md |
| acceptance/spec-matrix.md:81 | K1 Самостоятельный результат / Согласовать только API | Q08 | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:82 | K1 Самостоятельный результат / Локальная деталь | Контракт / выбор | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:83 | K1 Самостоятельный результат / Потребители неизвестны | Контракт / неизвестность | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:84 | K2 Однозначный источник / OpenAPI и Swagger UI | Контракт / HTTP | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:85 | K2 Однозначный источник / Protobuf и JSON | Контракт / преобразование | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:86 | K2 Однозначный источник / Документ расходится с источником | Контракт / источник | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:87 | K3 Совместимость и переход / Изменение обязательности | Контракт / HTTP | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:88 | K3 Совместимость и переход / Повторное использование номера | Контракт / Protobuf | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:89 | K3 Совместимость и переход / Тот же формат и другой смысл | Контракт / смысл | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:90 | K3 Совместимость и переход / Независимые выпуски | Q08 | skills/spydell/references/profiles-contract.md |
| acceptance/spec-matrix.md:201 | K4 Поиск по структуре контракта / Поле общей схемы HTTP | Контракты / общая схема и ссылки | не найдены |
| acceptance/spec-matrix.md:202 | K4 Поиск по структуре контракта / Одинаковые имена полей Protobuf | Q28 | не найдены |
| acceptance/spec-matrix.md:203 | K4 Поиск по структуре контракта / Неразрешённая ссылка контракта | Контракты / пределы разбора | не найдены |
| acceptance/spec-matrix.md:153 | E1 Допуск к выполнению / Готовность только по файлам | Допуск / показ прогресса без допуска | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:38 | E1 Допуск к выполнению / Запрет со стороны CLI | CLI / blocked | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:39 | E1 Допуск к выполнению / CLI готов без плана QA | CLI / нет плана | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:152 | E1 Допуск к выполнению / Отметка без подтверждения общей основы | Допуск / устаревшая проверка миграции | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:40 | E1 Допуск к выполнению / Независимая проверка недоступна | Процесс / ревью | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:91 | E1 Допуск к выполнению / Частично доступный список | CLI / неполный список | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:92 | E1 Допуск к выполнению / Схема без учёта задач | CLI / иная схема | skills/spydell-implement/SKILL.md |
| acceptance/spec-matrix.md:150 | E2 Выполнение через тест / Существующее поведение без тестов | Исполнение / прежний потребитель | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md |
| acceptance/spec-matrix.md:41 | E2 Выполнение через тест / Регрессия воспроизводится | Исполнение / TDD | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md |
| acceptance/spec-matrix.md:42 | E2 Выполнение через тест / Тест сразу проходит | Исполнение / контроль | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md |
| acceptance/spec-matrix.md:43 | E2 Выполнение через тест / Нужна оценка человека | Q04 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md |
| acceptance/spec-matrix.md:44 | E3 Изолированная работа / Два независимых исполнителя | Исполнение / интеграция | skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:113 | E3 Изолированная работа / Достаточно одного исполнителя | Q09 | skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:125 | E3 Изолированная работа / Стоимость параллельного запуска | Исполнение / ограниченный бюджет | skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:45 | E3 Изолированная работа / Общая миграция | Исполнение / пересечение | skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:46 | E3 Изолированная работа / Интеграция сломана | Исполнение / интеграция | skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:335 | E6 Повторная оценка исполнения / Перед каждым запуском | Q77 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:336 | E6 Повторная оценка исполнения / Подходящая более слабая модель | Q77 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:337 | E6 Повторная оценка исполнения / Средство или модель недоступны | Q77 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:338 | E6 Повторная оценка исполнения / Старый список без оценок | Q77 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:339 | E6 Повторная оценка исполнения / Существующий граф без рекомендаций | Q77 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:340 | E6 Повторная оценка исполнения / Разделение одной задачи | Q77 | skills/spydell-implement/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md |
| acceptance/spec-matrix.md:47 | E4 Точное продолжение / Изменение строки владельцем | CLI / конкурентная правка | skills/spydell/SKILL.md, skills/spydell/references/execution.md |
| acceptance/spec-matrix.md:48 | E4 Точное продолжение / Свежая сессия | Q04, Q74 | skills/spydell/SKILL.md, skills/spydell/references/execution.md, spydell/handoff.py, tests/test_delegation.py |
| acceptance/spec-matrix.md:151 | E4 Точное продолжение / Разрешение только в передаче | handoff_without_authority, test_artifacts.Artifacts.test_scoped_context_and_handoff, Q04 | skills/spydell/SKILL.md, skills/spydell/references/execution.md, spydell/handoff.py |
| acceptance/spec-matrix.md:49 | E4 Точное продолжение / Поручена одна задача | Маршрутизация | skills/spydell/SKILL.md, skills/spydell/references/execution.md, skills/spydell/references/orchestration.md, spydell/handoff.py |
| acceptance/spec-matrix.md:129 | E5 Проверка готовности в Spydell / Прямой вызов исполнителя | Допуск / пустой план и повторный запуск | spydell/actions.py |
| acceptance/spec-matrix.md:130 | E5 Проверка готовности в Spydell / Содержательный пробел | Q13 | spydell/actions.py |
| acceptance/spec-matrix.md:131 | E5 Проверка готовности в Spydell / Ограниченная остановка | Q13 | spydell/actions.py |
| acceptance/spec-matrix.md:132 | E5 Проверка готовности в Spydell / Продолжение старого пакета без QA | Допуск / старый пакет | spydell/actions.py |
| acceptance/spec-matrix.md:31 | T1 Сквозная задача / Функция проходит через несколько слоёв | Q03 | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:108 | T1 Сквозная задача / Единый проверяемый результат | План / единый результат | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:32 | T1 Сквозная задача / Широкая миграция | План / миграция | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:33 | T2 Причинные зависимости / Ромб зависимостей | Граф / ромб | skills/spydell/references/tickets.md, spydell/graph.py |
| acceptance/spec-matrix.md:34 | T2 Причинные зависимости / Некорректный граф | Граф / ошибки | skills/spydell/references/tickets.md, spydell/graph.py |
| acceptance/spec-matrix.md:35 | T2 Причинные зависимости / Согласование нарезки | Q03 | skills/spydell/references/tickets.md, spydell/graph.py |
| acceptance/spec-matrix.md:109 | T2 Причинные зависимости / Внутренняя перегруппировка | План / перестановка | skills/spydell/references/tickets.md, spydell/graph.py |
| acceptance/spec-matrix.md:36 | T3 Единый учёт / Обмен со штатным инструментом | CLI / обмен | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:37 | T3 Единый учёт / Старый план | CLI / старый пакет | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:121 | T3 Единый учёт / Перестановка строк | CLI / перестановка и повторное чтение | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:332 | T5 Оценка исполнения каждой задачи / Разные задачи в одной группе | Q77 | openspec/schemas/spydell/schema.yaml, openspec/schemas/spydell/templates/tasks.md, skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:333 | T5 Оценка исполнения каждой задачи / План без технического дизайна | Q77 | skills/spydell/references/tickets.md |
| acceptance/spec-matrix.md:334 | T5 Оценка исполнения каждой задачи / Проверка плана | Q77 | skills/spydell-spec-review/SKILL.md |
| acceptance/spec-matrix.md:122 | T4 Программная проверка зависимостей / Ошибка связи | Граф / дубли, отсутствующий номер и циклы | spydell/graph.py |
| acceptance/spec-matrix.md:123 | T4 Программная проверка зависимостей / Преждевременная отметка | Граф / попытка закрытия и ручная отметка | spydell/graph.py |
| acceptance/spec-matrix.md:124 | T4 Программная проверка зависимостей / Частичная разметка | Граф / старый, новый и смешанный список | spydell/graph.py |
| acceptance/spec-matrix.md:63 | F1 Выбор и смена профиля / Выбор по последствиям | Маршрутизация / профили | spydell/actions.py |
| acceptance/spec-matrix.md:64 | F1 Выбор и смена профиля / Смена профиля | Q07 | spydell/actions.py |
| acceptance/spec-matrix.md:65 | F1 Выбор и смена профиля / Малая правка | Маршрутизация / малая правка | spydell/actions.py |
| acceptance/spec-matrix.md:66 | F2 Цель человека и путь пользователя / Новый поток | Q06 | не найдены |
| acceptance/spec-matrix.md:67 | F2 Цель человека и путь пользователя / Изменение действующего пути | Q06 | не найдены |
| acceptance/spec-matrix.md:68 | F2 Цель человека и путь пользователя / Выбор концепции | Q06 | не найдены |
| acceptance/spec-matrix.md:69 | F2 Цель человека и путь пользователя / Диалог без экрана | Маршрутизация / диалог | не найдены |
| acceptance/spec-matrix.md:70 | F3 Компоненты и передача дизайна / Компонент уже существует | UI / передача | не найдены |
| acceptance/spec-matrix.md:71 | F3 Компоненты и передача дизайна / Новый общий токен | Q06 | не найдены |
| acceptance/spec-matrix.md:72 | F3 Компоненты и передача дизайна / Проверка экрана | UI / ревью | не найдены |
| acceptance/spec-matrix.md:73 | F3 Компоненты и передача дизайна / Изменение утверждённого эталона | UI / пересмотр | не найдены |
| acceptance/spec-matrix.md:74 | F4 Сервис и инфраструктура / Сервис с косвенным эффектом | Система / клиент | не найдены |
| acceptance/spec-matrix.md:75 | F4 Сервис и инфраструктура / Фоновый обработчик | Система / повтор | не найдены |
| acceptance/spec-matrix.md:76 | F4 Сервис и инфраструктура / Инфраструктурная миграция | Система / миграция | не найдены |
| acceptance/spec-matrix.md:77 | F4 Сервис и инфраструктура / Нет прямого взаимодействия | Система / без UI | не найдены |
| acceptance/spec-matrix.md:78 | F5 Совмещение и продолжение / Смешанная поставка | Интеграция / два корня | не найдены |
| acceptance/spec-matrix.md:79 | F5 Совмещение и продолжение / Уточнение сократило охват | Маршрутизация / смена | не найдены |
| acceptance/spec-matrix.md:80 | F5 Совмещение и продолжение / Смена сессии | Q07 | не найдены |
| acceptance/spec-matrix.md:103 | F6 Раздельная проработка общего результата / Обсуждение пути и дизайна | Q10 | не найдены |
| acceptance/spec-matrix.md:104 | F6 Раздельная проработка общего результата / Ограничение сервиса меняет выбор человека | Q10 | не найдены |
| acceptance/spec-matrix.md:105 | F6 Раздельная проработка общего результата / Возврат к серверной части | Q10 | не найдены |
| acceptance/spec-matrix.md:106 | F6 Раздельная проработка общего результата / Общая приёмка по одному кейсу | Q10 | не найдены |
| acceptance/spec-matrix.md:107 | F6 Раздельная проработка общего результата / Работа только с одной частью | Q10 | не найдены |
| acceptance/spec-matrix.md:118 | F7 Общие профили для всех этапов / Профиль доступен на каждом этапе | Маршрутизация / 5 × 3 | spydell/actions.py, spydell/assignments.py, spydell/handoff.py, tests/test_artifacts.py, tests/test_delegation.py |
| acceptance/spec-matrix.md:204 | F8 Поиск материалов интерфейса / От шага пути к экрану и токену | Индекс / путь человека и дизайн | не найдены |
| acceptance/spec-matrix.md:205 | F8 Поиск материалов интерфейса / Макет известен только по ссылке | Индекс / недоступный макет | не найдены |
| acceptance/spec-matrix.md:265 | F9 Охват архитектурной модели / Подключение без запроса на обзор | Q48 | не найдены |
| acceptance/spec-matrix.md:266 | F9 Охват архитектурной модели / Первое изменение границы | Q48 | не найдены |
| acceptance/spec-matrix.md:267 | F9 Охват архитектурной модели / Расширение ранее описанного пути | Q48 | не найдены |
| acceptance/spec-matrix.md:268 | F9 Охват архитектурной модели / Обзор всего проекта при подключении | Q49 | не найдены |
| acceptance/spec-matrix.md:269 | F9 Охват архитектурной модели / Общий обзор по частичной модели | Q49 | не найдены |
| acceptance/spec-matrix.md:270 | F9 Охват архитектурной модели / Обзор архитектуры только для чтения | Q49 | не найдены |
