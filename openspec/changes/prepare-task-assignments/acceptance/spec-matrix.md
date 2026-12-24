| Требование | Сценарий | Где реализовано | Тест | Задачи |
|---|---|---|---|---|
| F7.1 Подготовка поручения по действию и профилям | Пять действий для трёх профилей | spydell/assignments.py | test_assignment_matrix | 1.1 |
| F7.1 Подготовка поручения по действию и профилям | Маршрут из плана | spydell/resource_writer.py | test_assignment_task_markers; test_assignment_resource; test_bundle_task_profile | 1.1 |
| F7.1 Подготовка поручения по действию и профилям | Совместная работа и неоднозначность | spydell/assignments.py | test_assignment_profiles; test_assignment_validation | 1.1 |
| F7.1 Подготовка поручения по действию и профилям | Выбор навыков ревью | spydell/assignments.py, spydell/artifacts.py | test_review_selection; test_review_selected_checks_and_terms | 1.1 |
| F7.1 Подготовка поручения по действию и профилям | Границы словаря при передаче | spydell/glossary.py | test_missing_map_never_replaces_selected_domain | 1.1 |
| F7.1 Подготовка поручения по действию и профилям | Пример разметки в проверяемом тексте | spydell/glossary.py, spydell/trace.py | test_comment_markers_in_code_preserve_following_prose | 1.1 |
| F7.2 Доставка и проверка поручения | Повтор и смена получателя | spydell/artifacts.py | test_assignment_repeat | 1.2 |
| F7.2 Доставка и проверка поручения | Поведение агента на CARDIO | spydell/core.py | F7-CARDIO | 1.3, 1.4, 1.5 |
| F7.2 Доставка и проверка поручения | Однократная загрузка инструкций | spydell/assignments.py, spydell/artifacts.py | test_assignment_loading_rule | 1.4 |
| F7.2 Доставка и проверка поручения | Восстановление цели после сжатия | spydell/artifacts.py | test_restore_context_after_compaction; test_assignment_focus | 1.4 |
| F7.2 Доставка и проверка поручения | Подтверждение доставки в Codex | spydell/codex.py | test_codex_preflight; test_codex_protocol; test_codex_turn | 1.5 |
| F7.2 Доставка и проверка поручения | Повтор и сжатие в управляемой сессии | spydell/codex.py | test_codex_session; test_codex_compaction | 1.5 |
| F7.2 Доставка и проверка поручения | Самопроверка сохранённой правки | spydell/codex.py, spydell/self_check.py | test_check_request; test_check_scope; test_check_execution; test_checked_turn | 1.6 |
| F7.2 Доставка и проверка поручения | Сверка выводов с наблюдениями | spydell/observations.py, spydell/codex.py | test_observation_source; test_observation_verdicts; test_observation_drift; test_observation_turn | 1.7 |
| F7.2 Доставка и проверка поручения | Обязательные источники вывода | spydell/observations.py, spydell/codex.py | test_observation_materials; test_observation_reuse | 1.7 |
| F7.2 Доставка и проверка поручения | Общая часть запроса при сверке | spydell/codex.py, spydell/observations.py | test_stable_observation_prefix; test_observation_turn; F7-CARDIO | 1.8 |
| F7.2 Доставка и проверка поручения | Сверка по именам тестов | spydell/observations.py, spydell/codex.py | test_named_results; test_named_claims; test_named_input; test_named_turn; CARDIO-cycles | 1.9 |
| F7.2 Доставка и проверка поручения | Локальный фактический отчёт | spydell/observations.py, spydell/codex.py, spydell/cli.py | test_local_facts; test_local_stream; CARDIO-replay | 1.10 |
| F7.2 Доставка и проверка поручения | План по фрагменту и локальным фактам | spydell/observations.py, spydell/codex.py | test_plan_context; test_plan_boundaries; test_plan_drift; CARDIO-plan-replay | 1.11 |
| F7.3 Подготовка поручения и общие границы | Выбор функции | spydell/excerpts.py | test_go_selection; test_go_ambiguity; test_auto_plan_repeat; CARDIO-symbols | 1.12 |
| F7.3 Подготовка поручения и общие границы | Единая подготовка | spydell/codex.py | test_request_routing; test_local_stream | 1.13 |
| F7.3 Подготовка поручения и общие границы | Снимок и повтор | spydell/core.py, spydell/codex.py | test_single_snapshot; test_shared_materials; CARDIO-snapshot | 1.14 |
| F7.3 Подготовка поручения и общие границы | Владение записью | spydell/storage.py, spydell/api.py | test_storage_boundary; test_shared_schema; test_interruption_restores_partial_commit_and_blocks_writers; test_recovery_refuses_to_overwrite_unrelated_edits; test_interruption_after_journal_publication_is_recoverable | 1.15 |
| F7.3 Подготовка поручения и общие границы | Сторонняя запись при замене документа | spydell/storage.py, spydell/transaction.py, spydell/migration.py | test_editor_at_commit_exchange; test_editor_at_recovery_exchange; test_crash_after_exchange; test_exchange_unavailable; test_legacy_recovery; test_question_conflict_survives_interrupted_exchange; test_migration_exchange_conflict | 1.16 |
| F7.2 Доставка и проверка поручения | Квитанция чтения при смене исполнителя | spydell/agent_files.py, spydell/handoff.py, spydell/cli.py, spydell/delegate.py | test_cli_receipt_is_bound_to_context; test_receipt_requires_same_recipient_and_role; test_unknown_recipient_cannot_reuse_receipt; test_session_and_compaction; test_compaction_invalidates_the_whole_delivery | 2.1 |
| F7.4 Локальная проверка делегирования | Файлы и переданные строки | spydell/agent_files.py | test_compact_selection_and_roles; test_exact_ranges_and_no_other_content; test_never_assume_coverage_by_name_or_stale_excerpt | 2.2 |
| F7.4 Локальная проверка делегирования | Роль и полномочия | spydell/handoff.py, spydell/agents.py | test_compact_selection_and_roles; test_review_and_other_work_are_independent | 2.3 |
| F7.4 Локальная проверка делегирования | Ограниченный повтор | spydell/delegate.py | test_limits_and_accounting; test_session_and_compaction; test_wrong_code_and_red_tests; test_retry_preserves_reads_and_stops | 2.4 |
| F7.4 Локальная проверка делегирования | Проверка предложения Python | spydell/trial.py, spydell/delegate.py | test_trial_and_normalization; test_wrong_code_and_red_tests; test_return_annotation_and_type_parameters; test_trial_pins_all_inputs_before_execution; test_trial_private_test_requires_leader_hash; test_trial_rechecks_pinned_files_after_execution | 2.5 |
| F7.4 Локальная проверка делегирования | Расход на принятое поручение | spydell/delegate.py, spydell/handoff.py | test_limits_and_accounting; test_exact_interventions_and_automatic_acceptance_rates; test_refresh_is_one_task_and_both_costs | 2.6 |
