# Повторная проверка experience-replay

План — сценарии [требований](../specs/experience-replay/spec.md) по [матрице](spec-matrix.md). Повтор после исправлений в той же сессии, без независимой приёмки. Сборка `0.8.0.dev16`, отпечаток `7bab808b27b4a67ceac71e84b1d5d35dd987773fbf0572728054d4f3e6ebfe3a`. [Первичные результаты и разбор](../../../../docs/.spydell/experience/verification.md).

[Тесты](../../../../tests/test_experience_replay.py) выполнены в составе общего прогона. Команда для отдельного повтора — `python3 -m unittest discover -s tests -p 'test_experience_replay.py'`. Первый раздел сохраняет результаты предыдущего прогона.

| ID | Статус | Доказательство | Дефект |
|---|---|---|---|
| Старая серия | пройден | test_no_plan, test_sessions, test_scheduled_series | Сохранённые серии включены в повторную сверку. |
| Перекрёстные пропуски | пройден | test_crossed, test_profiles, test_no_decision_when_profile_missing | Отсутствующий профиль блокирует вывод по плану. |
| Подмена вызова | пройден | test_substitution, test_inconsistent_totals_and_partial_usage | Подмена входа и выхода с прежней суммой раньше не выявлялась. Исправлено. |
| Разные правила | пройден | test_policies, test_threshold, test_method_type_and_observed_context | Проверены тип версии методики и несоответствие фактических условий. |

## Дополнительная проверка

Сборка `0.8.0.dev16`, отпечаток `e284c29104da922a4fd3b02ef1b6774472f6e5a25bea0c89fafd3712e8a7352c`. В той же сессии проверены все прежние тесты и дополнительные случаи ниже. Независимая приёмка отдельным исполнителем не проводилась.

| ID | Статус | Доказательство | Дефект |
|---|---|---|---|
| План серии | пройден | test_schedule_detects_replaced_plan, test_concurrent_versions_have_no_arbitrary_winner | Изменённый план мог давать положительный вывод. Теперь выбор по порядку исключён. |
| Привязки | пройден | test_version_and_run_conflicts, test_series_identity_and_unplanned_comparison, test_short_series_and_quality_issues | Несогласованные сведения и недостаточный охват исключают вывод. |
| Повторное чтение | пройден | test_temporary_read_error_does_not_poison_cache, test_series_delivery_does_not_repeat_work | Сбой чтения сохранялся как окончательный результат. Теперь есть ограниченный повтор. |
