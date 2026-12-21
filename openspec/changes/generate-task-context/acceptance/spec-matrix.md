# matrix · generate-task-context


| Возможность | Требование | Сценарий | Где реализовано | Тест | Задачи |
|---|---|---|---|---|---|
| specs/derived-artifacts/spec.md | Матрица и отчёт | Новая спецификация | spydell/artifacts.py | test_build_matrix_draft_and_scope | 1.2 |
| specs/derived-artifacts/spec.md | Матрица и отчёт | Получить один результат | spydell/artifacts.py | test_report_filter_keeps_errors_outside_slice | 1.2, 2.2 |
| specs/derived-artifacts/spec.md | Достоверность свидетельств | Изменение рабочей копии | spydell/trace.py | test_build_and_plan | 1.1 |
| specs/derived-artifacts/spec.md | Достоверность свидетельств | Повторное построение | spydell/core.py | test_real_cli_and_reader; test_real_stdio_operations | 2.2, 3.1 |
| specs/derived-artifacts/spec.md | Достоверность свидетельств | Общая и смешанная проверки | spydell/trace.py | test_explicit_mixed_ids_and_shared_references | 1.1, 1.2 |
| specs/task-context/spec.md | Выборка по номеру | Соседняя задача | spydell/artifacts.py | test_scoped_context_and_handoff; test_global_error_is_not_hidden_by_filter | 2.1 |
| specs/task-context/spec.md | Выборка по номеру | Недостаточные связи | spydell/artifacts.py | test_partial_mapping_remains_visible; test_no_mapping_and_open_question | 1.2, 2.1 |
| specs/task-context/spec.md | Повтор и передача | Восстановление контекста | spydell/artifacts.py | test_repeat_and_scope | 2.1 |
| specs/task-context/spec.md | Повтор и передача | Передача в новую сессию | spydell/artifacts.py | test_legacy_dependencies_and_change_in_review; test_scoped_context_and_handoff | 2.1, 3.1 |
