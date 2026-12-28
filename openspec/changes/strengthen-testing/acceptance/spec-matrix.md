# Матрица проектируемых проверок

Коды связывают сценарии с [задачами](../tasks.md). Ссылки ведут к тестовым модулям и [плану QA](qa-plan.md). Имена eval_ относятся к контрольным примерам. Оценка человеком фиксируется отдельно в [общем протоколе](results.json).

| Capability | Requirement | Scenario | Test | Tasks | Implementation |
| --- | --- | --- | --- | --- | --- |
| test-design | REQ1 Испытание правила до разработки | Повтор и новое намерение | eval_distinct_intent | 2.1 | [test_eval_distinct_intent](../../../../tests/test_skill_rules.py) |
| test-design | REQ1 Испытание правила до разработки | Правило не определяет исход | eval_ambiguous_rule; Q01 | 2.1, 10.1, 11.3 | [test_eval_ambiguous_rule](../../../../tests/test_skill_rules.py) · [Q01](qa-plan.md#qa-q01) |
| test-design | REQ1 Испытание правила до разработки | Граница условия не различима | eval_boundary_mutation | 2.1 | [test_eval_boundary_mutation](../../../../tests/test_skill_rules.py) |
| test-design | REQ2 Проверка архитектурного решения | Остановка между записью и ответом | eval_concurrent_recovery | 2.2 | [test_eval_concurrent_recovery](../../../../tests/test_skill_architecture.py) |
| test-design | REQ2 Проверка архитектурного решения | Ограничение не обнаруживает нарушение | eval_architecture_control | 2.2, 10.1, 11.5 | [test_eval_architecture_control](../../../../tests/test_skill_architecture.py) |
| test-design | REQ2 Проверка архитектурного решения | Качество нельзя подтвердить расчётом | eval_quality_budget | 2.2 | [test_eval_quality_budget](../../../../tests/test_skill_architecture.py) |
| test-design | REQ3 Выбор проверок по последствиям | Критический путь затрагивает хранилище | eval_critical_coverage | 2.3, 4.2, 10.1, 11.1 | [test_eval_critical_coverage](../../../../tests/test_skill_strategy.py) |
| test-design | REQ3 Выбор проверок по последствиям | Выбор между дорогим и узким тестом | eval_local_rule | 2.3, 4.2 | [test_eval_local_rule](../../../../tests/test_skill_strategy.py) |
| test-design | REQ3 Выбор проверок по последствиям | Планирование и пересмотр по факту | eval_diff_expansion | 2.3, 10.1, 11.2, 11.5 | [test_eval_diff_expansion](../../../../tests/test_skill_strategy.py) |
| test-design | REQ3 Выбор проверок по последствиям | Стратегия и план для одной поставки | eval_plan_cost | 2.3 | [test_eval_plan_cost](../../../../tests/test_skill_strategy.py) |
| test-design | REQ4 Разработка через проверяемый пример | Неверная причина падения | eval_tdd_wrong_red | 2.4 | [test_eval_tdd_wrong_red](../../../../tests/test_skill_tdd.py) |
| test-design | REQ4 Разработка через проверяемый пример | Проверка уже проходит до правки | eval_tdd_already_green | 2.4 | [test_eval_tdd_already_green](../../../../tests/test_skill_tdd.py) |
| test-design | REQ4 Разработка через проверяемый пример | Подмена реальной зависимости | eval_real_boundary | 2.4, 8.3 | [test_eval_real_boundary](../../../../tests/test_skill_tdd.py) |
| test-design | REQ4 Разработка через проверяемый пример | Подтверждённое исправление | eval_tdd_retest | 2.4, 10.1, 11.4 | [test_eval_tdd_retest](../../../../tests/test_skill_tdd.py) |
| test-evidence | REQ8 Локальный подбор и выдача без модели | Изменился общий преобразователь | test_impact_shared | 4.1, 9.3 | [test_impact_shared](../../../../tests/test_testing_impact.py) |
| test-evidence | REQ8 Локальный подбор и выдача без модели | Недостаточно связей для безопасного сужения | test_impact_gap | 4.1, 4.2 | [test_impact_gap](../../../../tests/test_testing_selection.py) |
| test-evidence | REQ8 Локальный подбор и выдача без модели | Нет доступа к модели | test_offline_parity | 1.1, 3.1, 7.4, 10.3, 11.1 | [test_offline_parity](../../../../tests/test_testing_scale.py) |
| test-evidence | REQ8 Локальный подбор и выдача без модели | Один случай участвует в нескольких наборах | test_suite_dedup | 1.2, 4.2, 10.3 | [test_suite_dedup](../../../../tests/test_testing_selection.py) |
| test-evidence | REQ9 Запуск и импорт проверок | Повторный импорт локального запуска | test_import_idempotence | 3.2, 3.4, 7.4 | [test_import_idempotence](../../../../tests/test_testing_history.py) |
| test-evidence | REQ9 Запуск и импорт проверок | Команда не входит в настройки проекта | test_deny_unknown | 7.1, 7.3, 7.4 | [test_deny_unknown](../../../../tests/test_testing_permission.py) |
| test-evidence | REQ9 Запуск и импорт проверок | Прерванный прогон | test_interrupted_attempt | 7.2, 7.3 | [test_interrupted_attempt](../../../../tests/test_testing_runner.py) |
| test-evidence | REQ9 Запуск и импорт проверок | Одновременный запуск на одних данных | test_resource_exclusion | 7.2, 7.3 | [test_resource_exclusion](../../../../tests/test_testing_leases.py) |
| test-evidence | REQ9 Запуск и импорт проверок | Успешный запуск выбранного набора | test_configured_run | 3.4, 7.1, 7.3, 7.4, 10.3, 11.1 | [test_configured_run](../../../../tests/test_testing_launch_cli.py) |
| test-evidence | REQ10 Достоверность и история результатов | Неполная матрица сред | test_variant_gap | 6.1, 9.1, 9.2, 11.6 | [test_variant_gap](../../../../tests/test_testing_evidence.py) |
| test-evidence | REQ10 Достоверность и история результатов | Прежний пакет без сведений об исполнителе | test_legacy_read | 1.1, 5.1, 5.2, 10.1, 11.1, 11.2 | [test_legacy_read](../../../../tests/test_testing_sync.py) · [test_existing_reports_untouched](../../../../tests/test_testing_migration.py) |
| test-evidence | REQ10 Достоверность и история результатов | Смена версии карточки без изменения кода | test_stale_card | 1.2, 5.1, 6.1, 9.1, 9.2, 9.3 | [test_stale_card](../../../../tests/test_testing_evidence.py) |
| test-evidence | REQ10 Достоверность и история результатов | Два источника расходятся | test_conflicting_evidence | 3.2, 3.4, 6.1, 9.1, 9.2 | [test_conflicting_evidence](../../../../tests/test_testing_history.py) |
| test-evidence | REQ11 Сводка и итоговое заключение | Один из двух способов провален | test_mixed_outcome; Q04 | 6.1, 9.4, 11.3, 11.6 | [test_mixed_outcome](../../../../tests/test_testing_report.py) · [Q04](qa-plan.md#qa-q04) |
| test-evidence | REQ11 Сводка и итоговое заключение | Исправление и повтор | test_defect_retest | 9.3, 10.2, 11.4, 11.6 | [test_defect_retest](../../../../tests/test_testing_retest.py) |
| test-evidence | REQ11 Сводка и итоговое заключение | Преждевременный вывод о выпуске | test_release_separation | 9.4, 10.2, 11.5, 11.6 | [test_release_separation](../../../../tests/test_testing_report.py) |
| test-evidence | REQ11 Сводка и итоговое заключение | Разные документы на одних фактах | test_report_parity | 9.2, 9.4, 10.3, 11.5, 11.6 | [test_report_parity](../../../../tests/test_testing_coverage.py) |
| test-suites | REQ5 Карточка для инженера и модели | Изменение инструкции после архивирования | test_archive_snapshot | 5.2, 9.1, 9.2, 11.2 | [test_archive_snapshot](../../../../tests/test_testing_portable.py) |
| test-suites | REQ5 Карточка для инженера и модели | Постепенное подключение существующего проекта | test_incremental_inventory | 4.1, 4.2, 5.2 | [test_incremental_inventory](../../../../tests/test_testing_impact.py) |
| test-suites | REQ5 Карточка для инженера и модели | Исследовательское задание | eval_exploration | 3.1, 3.3, 10.2 | [test_eval_exploration](../../../../tests/test_skill_workflow.py) |
| test-suites | REQ5 Карточка для инженера и модели | Одна карточка для двух исполнителей | test_same_card; Q02 | 1.1, 1.2, 3.1, 3.3, 5.1, 10.2, 11.3 | [test_same_card](../../../../tests/test_testing_render.py) · [Q02](qa-plan.md#qa-q02) |
| test-suites | REQ6 Прямое прохождение изменённых путей | Автоматический E2E успешен, прямой прогон заблокирован | test_direct_missing | 6.1, 6.2, 10.2, 11.4 | [test_direct_missing](../../../../tests/test_testing_mvp.py) |
| test-suites | REQ6 Прямое прохождение изменённых путей | Отдельное исполнение без модели | test_browser_steps | 8.1, 11.1 | [test_browser_steps](../../../../tests/test_testing_direct.py) |
| test-suites | REQ6 Прямое прохождение изменённых путей | Подмена действий пользователя | test_ui_substitution | 8.1 | [test_ui_substitution](../../../../tests/test_testing_direct.py) |
| test-suites | REQ6 Прямое прохождение изменённых путей | Требуется суждение человека | test_human_required; Q03 | 3.3, 8.1, 9.4, 10.2, 11.3 | [test_human_required](../../../../tests/test_testing_direct.py) · [Q03](qa-plan.md#qa-q03) |
| test-suites | REQ6 Прямое прохождение изменённых путей | Остановка посередине сценария | test_resume_unknown | 3.2, 3.3, 7.2, 8.1 | [test_resume_unknown](../../../../tests/test_testing_direct.py) |
| test-suites | REQ6 Прямое прохождение изменённых путей | Изменён путь без экрана | test_direct_cli | 8.1, 11.2 | [test_direct_cli](../../../../tests/test_testing_direct.py) |
| test-suites | REQ7 Исполняемая коллекция публичного API | API без графического интерфейса | test_http_default | 8.2 | [test_http_default](../../../../tests/test_testing_collections.py) |
| test-suites | REQ7 Исполняемая коллекция публичного API | Сохранение формата проекта | test_api_existing | 8.2, 8.3 | [test_api_existing](../../../../tests/test_testing_collections.py) |
| test-suites | REQ7 Исполняемая коллекция публичного API | Схема совместима, эффект неверен | eval_semantic_mismatch | 8.3, 10.2, 11.1 | [test_eval_semantic_mismatch](../../../../tests/test_testing_contracts.py) · [test_eval_negative_control](../../../../tests/test_testing_collections.py) |
| test-suites | REQ7 Исполняемая коллекция публичного API | Набор не обнаруживает неверный ответ | eval_negative_control | 8.2, 8.3, 11.4 | [test_eval_negative_control](../../../../tests/test_testing_contracts.py) · [test_weak_collection_misses_wrong_units](../../../../tests/test_testing_collections.py) |
