# Технические результаты

Plan revision: 4a983469574a6b3223c72a9286560f82ee3c11e4baffceba2c8ba0b1297e4b5e
Build: ce56b72cf4e140bd0e3729b61e480827c744b10c3ffa0f5fca6ab2e3ca0032d1

Результаты для итоговой сборки. После исправлений повторялись затронутые проверки. [Журнал ревью](../../../docs/.spydell/agent-workflow/compact-mcp-interface/work.md#106) связывает исходные попытки с текущей сборкой. Отдельно приведены [прямые проверки QA](acceptance/qa-report.md) и [условия сравнения затрат](../../../docs/.spydell/agent-workflow/compact-mcp-interface/measurement.md).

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
| schema_boundary | pass | [Проверка](../../../tests/test_mcp_cost.py) и [замер](../../../docs/.spydell/agent-workflow/compact-mcp-interface/work.md#final-build) |
| cost_regression | pass | [Проверка](../../../tests/test_mcp_cost.py) |
| cost_aggregate | pass | [Замер с повтором lookup](../../../docs/.spydell/agent-workflow/compact-mcp-interface/measurement.md#lookup-repeat) · По 8 принятых задач. В исходной серии и повторной паре учтены 58 вызовов, включая 22 повтора. На задачу 22 685,125 → 10 024,125 токена (−55,81%). Остальные семь пар перенесены после сверки ответов MCP. |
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
