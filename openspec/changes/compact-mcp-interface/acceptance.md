# Технические результаты

Plan revision: e78d7f5df9befe7ff6efe8847b5f6435414cbc6bb826d3233b4f2e540bed8d68
Build: 94a27d215c895a6b13c4392948c41547d9048f94fb517a7c2217b9f711fffb66

Проверен пакет Python из рабочей копии поверх `5a118db`. Идентификатор сборки взят из ответа установленного MCP. В него входят упакованные инструкции, поэтому отпечаток каталога исходников отличается. Предыдущий протокол относился к плану `cbe2fee4` и сборке `ce56b72c`. [Ревью плана](acceptance/spec-review.md) и [отчёт QA](acceptance/qa-report.md) уточняют границы повторных проверок.

На неизменной копии исходников `6052e23c` команда `python3 -m unittest discover -s tests -v` выполнила 1 378 тестов за 407,724 с без ошибок и пропусков. Подключены Chrome, Newman, эталон `dbc3cfc` и локальные зависимости для установки, обновления и отката плагина в одноразовых профилях Codex.

На установленном в отдельном окружении wheel прошли 136 проверок MCP, доступа, графики и расчёта расходов (35 и 101 в двух наборах). Сервер в тестовом профиле Codex вернул тот же отпечаток, четыре ожидаемых инструмента и правильные корни проекта. В [независимой проверке](acceptance/spec-review.md) отмечена граница применимости Q80.

В изолированных каталогах [эталон](../../../tests/mcp_baseline/README.md) принял 39 корректных и отклонил 39 некорректных вызовов. На собранном пакете повторены все 39 пар, проверены каталог и сводка, отклонены 10 удалённых имён. Это сравнение охватывает исходный переход. Ещё 12 ключей из нынешних 53 не входят в знаменатель эталона.

| ID | Status | Evidence |
| --- | --- | --- |
| reject_removed_tool | pass | [Коллекция stdio](../../../tests/mcp_baseline/candidate.py) |
| exact_tool_inventory | pass | [Проверка](../../../tests/test_mcp_clients.py) |
| operation_detail | pass | [Проверка](../../../tests/test_mcp_catalog.py) |
| invalid_arguments | pass | [Проверка](../../../tests/test_mcp_contract.py) |
| direct_readiness | pass | [Проверка](../../../tests/test_mcp_readiness.py) |
| interview_delivery | pass | [Карточка и доставка](../../../evals/interview-mcp-prototype/probe-context.mjs) |
| run_channel | pass | [Проверка](../../../tests/test_mcp_run.py) |
| run_replay | pass | [Проверка](../../../tests/test_mcp_run.py) |
| search_execution_split | pass | [Проверка](../../../tests/test_mcp_reads.py) |
| write_approval | pass | [Проверки формы](../../../tests/test_mcp_approval.py) и [Q851](acceptance/qa-report.md). До исправления запрос history.record завершался ошибкой до показа формы. Теперь отмена не меняет документы и права, после подтверждения создаётся одно событие, повтор возвращает created=false. |
| restricted_read | pass | [Проверка](../../../tests/test_mcp_visibility.py) |
| read_only | pass | [Проверка](../../../tests/test_mcp_access_cli.py) |
| resource_grants | pass | [Проверка](../../../tests/test_mcp_testing.py) |
| revoke_after_preview | pass | [Проверка](../../../tests/test_mcp_testing.py) |
| write_retry | pass | [Проверка](../../../tests/test_mcp_writes.py) |
| task_conflict | pass | [Проверка](../../../tests/test_mcp_writes.py) |
| stale_move | pass | [Проверка](../../../tests/test_mcp_writes.py) |
| consumer_cutover | pass | [Проверка](../../../tests/test_mcp_clients.py) |
| category_filter | pass | [Проверка](../../../tests/test_mcp_catalog.py) |
| ambiguous_step | pass | [Проверка](../../../tests/test_mcp_catalog.py) |
| stage_overlap | pass | [Проверка](../../../tests/test_mcp_catalog.py) |
| schema_boundary | pass | [Q79](acceptance/qa-report.md). На эталоне 4 850 токенов. После устранения повторов в [схеме карточки](../../../spydell/interview_schema.py) получено 1 484 при пределе 1 940. [Проверка уровней](../../../tests/test_interview_media.py) охватывает блок, вопрос и вариант. |
| cost_regression | pass | [Проверка](../../../tests/test_mcp_cost.py) |
| cost_aggregate | blocked | Ожидается модельная серия для текущей сборки. [Замер с повтором lookup](../../../docs/.spydell/agent-workflow/compact-mcp-interface/measurement.md#lookup-repeat) · Сверка ранее принятых журналов Q80. По 8 принятых задач. В исходной серии и повторной паре учтены 58 вызовов, включая 22 повтора. На задачу 22 685,125 → 10 024,125 токена (−55,81%). Числа относятся только к исходным сериям. На текущем пакете повторно проверены расчёт и контрольные случаи, новый расход модели не измерялся. |
| incomplete_pair | pass | [Проверка](../../../tests/test_mcp_cost.py) |
| summary_failure | pass | [Проверка](../../../tests/test_mcp_summary.py) |
| page_omission | pass | [Проверка](../../../tests/test_mcp_summary.py) |
| working_delta | pass | [Проверка](../../../tests/test_mcp_context.py) |
| restore_context | pass | [Проверка](../../../tests/test_mcp_context.py) |
| three_unseen | pass | [Проверка](../../../tests/test_mcp_delivery.py) |
| hint_limit | pass | [Отбор команд](../../../tests/test_mcp_delivery.py) и [смена зависимости](../../../tests/test_mcp_readiness.py) |
| receiver_history | pass | [Проверка](../../../tests/test_mcp_hints.py) |
| contract_change | pass | [Проверка](../../../tests/test_mcp_hints.py) |
| delivery_scope | pass | [Проверка](../../../tests/test_mcp_delivery.py) |
