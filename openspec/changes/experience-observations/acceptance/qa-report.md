# Повторная проверка experience-observations

План — сценарии [требований](../specs/experience-observations/spec.md) по [матрице](spec-matrix.md). Повтор после исправлений в той же сессии, без независимой приёмки. Сборка `0.8.0.dev16`, отпечаток `7bab808b27b4a67ceac71e84b1d5d35dd987773fbf0572728054d4f3e6ebfe3a`. [Первичные результаты и разбор](../../../../docs/.spydell/experience/verification.md).

[Тесты](../../../../tests/test_experience_observations.py) выполнены в составе общего прогона. Команда для отдельного повтора — `python3 -m unittest discover -s tests -p 'test_experience_observations.py'`. Первый раздел сохраняет результаты предыдущего прогона.

| ID | Статус | Доказательство | Дефект |
|---|---|---|---|
| Чужой вызов | пройден | test_cost, test_one_call_two_jobs, test_sender_resolves_foreign_call_once | Противоречащие отправки раньше подтверждались дважды. Исправлено. |
| Остановка и повтор | пройден | test_resume, test_split_utf8, test_derived_and_invalid_do_not_starve_queue, test_idle_heartbeat_and_retries, test_permission_and_retry | Очередь зацикливалась, обрыв UTF-8 исключал целые строки. Исправлено. |
| Две выборки | пройден | test_report, test_late_run_and_revision, test_native_report_and_compact_context | Смена редакции могла увеличивать число прогонов. Исправлено. |
| Ручной вход | пройден | test_autonomy, test_unknown_step_and_extra_failure | Новый сбой раньше исключался из знаменателя. Исправлено. |

## Дополнительная проверка

Сборка `0.8.0.dev16`, отпечаток `e284c29104da922a4fd3b02ef1b6774472f6e5a25bea0c89fafd3712e8a7352c`. В той же сессии проверены все прежние тесты и дополнительные случаи ниже. Независимая приёмка отдельным исполнителем не проводилась.

| ID | Статус | Доказательство | Дефект |
|---|---|---|---|
| Связи до редакций | пройден | test_correction_after_owner_assignment, test_link_before_revision_resolution | Поздняя связь могла разорвать цепочку правок. Исправлено. |
| Конфликт при восстановлении | пройден | test_extra_failure_conflict_stays_in_denominator | Противоречие завышало долю самостоятельности. Исправлено. |
| Повтор и остановка | пройден | test_content_not_delivery_drives_action, test_overdue_first_attempt | Исправлены повторное срабатывание и отсутствие срока после первого сбоя. |
