# Наблюдения QA

Промежуточные обезличенные данные. [Ожидания по шагам](../../../../openspec/changes/compact-mcp-interface/acceptance/qa-plan.md) и [статус каждого случая](../../../../openspec/changes/compact-mcp-interface/acceptance/qa-report.md). Q850 — отдельная проверка повтора для Q85. Отпечатки входов сокращены. Одинаковое имя учебной копии не означает общую базу.

Исходная редакция плана d5ced8cb06d77155d0507cfcd1fdb31a1310f1ed28c1157d4d923cb967b3aff8. В исходном прогоне агент проверял сценарии без вызовов модели, владелец подтвердил Q66. В текущей редакции владелец также зачёл [Q64](#q64). Отдельный [замер Q80](measurement.md) включает вызовы локальной модели. Исходные журналы остаются локальными. Ниже только контрольные точки, без содержимого проектов и полных протоколов клиентов.

Промежуточная редакция плана 4f4d094d87bbc0a87814a2a01f0446947b379ee5cf4809865966c98035609513. Повторно проверен изменённый охват. Ранее выполненные узкие проверки относятся к указанным снимкам. Ревью переноса — в [заключении](../../../../openspec/changes/compact-mcp-interface/acceptance/spec-review.md). Подготовка и ожидание оператора по шагам отдельно не измерены.

Действующая редакция плана 4a983469574a6b3223c72a9286560f82ee3c11e4baffceba2c8ba0b1297e4b5e. По [№1079](../map.md#r73_q1079) приняты Q64 и проверки Chrome без отдельной сессии. Наблюдения предыдущих прогонов оставлены с их исходными редакциями.

## Q61

Прямое подключение к Codex app-server 0.179.0. Отдельные HOME, одноразовые проекты A и B. Исходники 4c91be51640eac1062bb30e9a3f3bd4ab5859b646551c37eeb618d17448c728c, установленный пакет 7af58f3a0ea7f10cfce334dba38cfc1342e668d73d3c50da5a0a9d7538866167. Отпечаток установки сверён отдельно с учётом дополнительных файлов сборки. Номера попыток ниже относятся к локальному процессу Codex.

- Чистый профиль, A и B. 01a2aef9-42b1-7610-855c-555d929b7450 и 01a2aef9-4d50-74a2-891c-82ebfea709cd. Один сервер, одна страница, точный состав.
- До обновления 01a2aef9-6079-7042-84e9-105d4b498790. Установленный dbc3cfc показал 14 имён.
- После замены в том же профиле 01a2aef9-7219-7930-bc9e-da1b07151365 и 01a2aef9-7cbc-7cb2-987a-dd7e3589de28. Четыре имени, config.check совпал с CLI, прямой config_check отклонён. Контрольные суммы обоих корней не изменились.

Q79 — [замер схем](work.md#startup).

## Q62

Codex 0.179.0, установленный комплект из Q61. Попытка 01a2aef9-51f0-71d0-ad32-988b9edcb12d. Шаг explore/interview дал question_plan, questions, show_interview без схем. Подробности пришли только для questions. У recovery два варианта, после уточнения verify получены test.status, test.reconcile и test.retest. Номер R1_Q11 не сдвинулся.

Попытка Q62-2421001b81b640a28f5b25a85fb7d95e, сборка 85638d2dfebc8b8b5e69c52964f1b0e57b47e988142e759f2fc71b64bd87473a. Клиент 1.30.0. Длительность 0.35 с.

Копия A, корень dac002af4057f6c8, вход 644a9de9bff9c2e9. Начальные права — без дополнительных разрешений записи.

- шаг — `['question_plan', 'questions', 'show_interview']`
- одна схема — `questions`
- развилка — `[{'stage': 'update', 'step': 'recovery'}, {'stage': 'verify', 'step': 'recovery'}]`
- восстановление теста — `['test.status', 'test.reconcile', 'test.retest']`

Одноразовый стенд закрыт.

## Q63

Попытка Q63-19ba5204f4f845e0a6930359f5fb5ca8, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 1.26 с.

Копия A, корень f926cb017cea3704, вход 90250940df1b5902. Начальные права — без дополнительных разрешений записи.

- первый вызов — `{'1.2': ['1.1']}`
- адрес — `openspec/changes/records/tasks.md`
- вне шага без записи — `['change', 'missing_specs', 'schema', 'cli', 'progress', 'mode', 'ready', 'blocked', 'issues', 'blockers', 'sources', 'revision', 'dependencies', 'graph_issues', 'candidates', 'authorized', 'next']`

Одноразовый стенд закрыт.

## Q64

**Решение владельца.** После показа вопросов №17 и №18 в беседе Codex владелец ответил «Считай пройдено». Сценарий зачтён. Решение завершает отсрочку по [№1077](../map.md#r71_q1077). Это приёмка учебного сценария. Ответы на вопросы о доставке в карту проекта не записывались.

Попытка Q64-887464020b4d4b28bc5123d9a9b2e772. План 4f4d094d87bbc0a87814a2a01f0446947b379ee5cf4809865966c98035609513. Перед вызовом show_interview владелец получил задание сменить выбор №17, отложить №18 и подтвердить итог после переключения окна. В текущей сессии доступен старый набор из 14 инструментов. Текст и структурированные данные show_interview совпали с ответами обоих профилей кандидата 4c91be51. Файлы interview.py и interview.html совпали с проверяемой сборкой. Отпечатки учебной и проектной карт до показа и после ответа остались прежними.

Подтверждён общий результат со слов владельца. В чате нет отдельного сообщения с итогом №17 и №18. Не зафиксированы время работы оператора, полные 15 минут исследования и доставка из виджета Desktop. Технические подтверждения ниже относятся к отдельным попыткам.

### Предыдущие попытки

Попытка Q64-3a1c12c5-4d83-445e-808f-9cf8309263aa. На той же карточке в изолированном Chrome при ширине 320 пикселей дважды перевели фокус с карточки на кнопку родительской страницы и раскрыли текстовый вариант. При возврате сохранились номера и сначала оба выбора, затем исправление №17 и отсрочка №18. Двойное подтверждение дало один локальный итог при поддержке отправки и ноль отправок с доступным для выделения текстом без неё. После повторного открытия нет выбранных ответов и новых сообщений. Внешние запросы заблокированы, браузер закрыт. Это автоматический проход. По №1076 владелец ещё не проходил ручную проверку.

Дополнительная попытка Q64-4c58035485ed4ff0905fbb13c14cf7a1 на 4c91be51. В двух профилях Codex 0.179.0 с включённым и отключённым MCP Apps получено по одному вызову show_interview с №17 и №18. Подтверждены содержание текстового ответа, схемы и совпадение ресурса с предыдущим запуском. В turn/start скрипт передал записанное событие карточки и отдельно скопированный текст. После перезапуска и thread/resume в каждой беседе у следующего хода сохранился один итог без черновика и повторной отправки. Карта не изменилась. Переход из виджета Desktop этим способом не подтверждён.

Попытка Q64-2364207fd87441958cb65397f1dad4f2, сборка 0.11.1+325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент spydell_lab/0.179.0 (Mac OS 15.6.1; arm64) unknown (spydell_lab; 1).

Копия карточка, отпечаток входов b392a6f9cd00122f. Права — temporary project, isolated app-server home, no model, local messages only.

- 736 px — `Доставка заказа  [R3_Q17] №17 Когда начинать проверку адреса? Выбрано «Параллельно с оплатой»  №18 Кого уведомить об отмене? Отложено`
- 320 px — `Доставка заказа  [R3_Q17] №17 Когда начинать проверку адреса? Выбрано «Параллельно с оплатой»  №18 Кого уведомить об отмене? Отложено`

Одноразовый стенд закрыт.

## Q65

Попытка Q65-e634b05d876248f3bd190083c164ca48, сборка 325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент 1.30.0. Длительность 2.81 с.

Копия qa, корень de5f8dec85b95bbb, вход 91ad22acfd9385a7. Начальные права — ['test.publish'].

- предпросмотр без записи — `9fade331cef4691f`
- запись — `True`
- custom local — `complete`
- custom published — `complete`
- поиск code — `ограничен`
- поиск planning — `ограничен`
- read_only local — `complete`
- read_only published — `complete`
- поиск code — `ограничен`
- поиск planning — `ограничен`
- восстановление local — `полный ответ`
- восстановление published — `полный ответ`

Одноразовый стенд закрыт.

## Q66

Попытка Q66-477af9382efd4fa4b87b38cc5b5af218, сборка 325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент 1.30.0. Длительность 2.23 с.

Копия A, корень 2f2452e670f38c70, вход c917431e5642387a. Начальные права — без дополнительных разрешений записи.

- предпросмотр и отмена — `['Режим read_only → custom', '+ resource_edit.update.task', 'Отменено.']`
- записана только задача — `- [ ] 1.1 ‹a id="task-1-1"›‹/a› Changed. Depends on none.`
- второй терминал — `подтверждение отклонено`

Одноразовый стенд закрыт.

## Q67

Попытка Q67-415847ec9d19489c94e92bedcf983298, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 0.75 с.

Копия qa, корень e59692c3a40fc7a5, вход 73a8f322067e81c2. Начальные права — ['test.publish'].

Копия qa, корень 4740ca476dce0c89, вход 65136dfd82013046. Начальные права — без дополнительных разрешений записи.

- предпросмотр без записи — `9fade331cef4691f`
- запись закрыта — `без изменений`
- другой корень и повреждение — `нет прав`

Одноразовый стенд закрыт.

## Q68

Попытка Q68-f6a1c51e700344c49870146655b34b72, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 0.76 с.

Копия A, корень 6e3af1d7189c4a0c, вход 1f1da486d277f5da. Начальные права — ['questions'].

- повтор двух вопросов — `['R2_Q12', 'R2_Q13']`

Одноразовый стенд закрыт.

## Q69

Попытка Q69-6302516301334a15b67c178d15ceff6c, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 0.73 с.

Копия A, корень 0d7817c4d3d38c67, вход fba57a7235b96ff3. Начальные права — ['resource_edit.update.task'].

- конфликт — `сохранено изменение другого клиента`

Одноразовый стенд закрыт.

## Q70

Попытка Q70-fdc1636452ec40d0ac0b153651adecbe, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 0.80 с.

Копия A1, корень 0278f9f22eaaa08c, вход b6a6850b19e7f58f. Начальные права — ['move.apply'].

Копия A2, корень 57b2fb8c4471f75e, вход 5f39402ba97f6a76. Начальные права — ['questions', 'transaction.recover'].

- устаревший перенос — `файлы прежние`
- откат — `['openspec/changes/demo/a.md']`

Одноразовый стенд закрыт.

## Q71

Попытка Q71-d74cd2390d3f4d6e84f820acd36d8586, сборка 325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент 1.30.0. Длительность 3.27 с.

Копия A/lost, корень 55b281abb0f2d370, вход 11a654f8b85b37ac. Начальные права — ['run:cli', 'run:mcp'].

Копия A/interrupt, корень 116b78d25781698f, вход f4b89781dcd71a91. Начальные права — ['run:cli', 'run:mcp'].

- Стенд lost — `{'profile': '72e42bd58893', 'schema': 'spydell.runner/v1', 'root': '55b281abb0f2', 'files': 16, 'args': {'change': 'retry-save', 'revision': 'b60e40095562', 'build': 'build-18', 'suite': 'smoke', 'environment': 'lab', 'request_id': 'request-42'}, 'channels': ['cli', 'mcp'], 'network': 'local'}`
- test_run / stdio без чтения ответа — `{'server': '0.11.1+325b0c19fc42', 'exit': 0, 'reply_read': False, 'phases': ['setup', 'run', 'cleanup']}`
- CLI test status после обрыва — `{'run_id': 'c39cee677e98', 'state': 'completed', 'cleanup': 'passed'}`
- Повтор test_run с тем же request_id — `{'run_id': 'c39cee677e98', 'state': 'completed', 'replayed': True, 'cleanup': 'passed'}`
- execute test.status и CLI — `['ab375a0fd94d', 'ab375a0fd94d']`
- Изменение стенда при прежнем ID — `{'error': 'request_conflict', 'unchanged': True}`
- Независимый счётчик и SQLite только для чтения — `{'phases': ['setup', 'run', 'cleanup'], 'requests': [['request-42', 'c39cee677e98', 'completed', 'passed']], 'deliveries': [['c39cee677e98', 'runner:qa', True, 2]], 'leases': 0}`
- Очистка lost — `{'root': False, 'home': False}`
- Стенд interrupt — `{'profile': '9dcd3a149a04', 'schema': 'spydell.runner/v1', 'root': '116b78d25781', 'files': 16, 'args': {'change': 'retry-save', 'revision': 'b60e40095562', 'build': 'build-18', 'suite': 'smoke', 'environment': 'lab', 'request_id': 'request-42'}, 'channels': ['cli', 'mcp'], 'network': 'local'}`
- test_run / stdio без чтения ответа — `{'server': '0.11.1+325b0c19fc42', 'exit': -15, 'reply_read': False, 'phases': ['setup', 'run']}`
- CLI test status после обрыва — `{'run_id': '2a97b84b866b', 'state': 'outcome_unknown', 'cleanup': 'pending'}`
- Повтор test_run с тем же request_id — `{'run_id': '2a97b84b866b', 'state': 'outcome_unknown', 'replayed': True, 'cleanup': 'pending'}`
- execute test.status и CLI — `['b1d50974ac6e', 'b1d50974ac6e']`
- Изменение стенда при прежнем ID — `{'error': 'request_conflict', 'unchanged': True}`
- Независимый счётчик и SQLite только для чтения — `{'phases': ['setup', 'run'], 'requests': [['request-42', '2a97b84b866b', 'running', 'pending']], 'leases': 1}`
- Очистка interrupt — `{'root': False, 'home': False}`

Одноразовый стенд закрыт.

## Q72

Попытка Q72-6f07d559523246f1ac9639e52eb67eb1, сборка 325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент 1.30.0. Длительность 0.93 с.

Копия A/cli, корень 53df72068c0dbba1, вход 90e8f4b5dc102556. Начальные права — ['run:cli', 'test.import'].

- Стенд cli — `{'profile': '8df5a4f7fe2d', 'schema': 'spydell.runner/v1', 'root': '53df72068c0d', 'files': 17, 'args': {'change': 'retry-save', 'revision': 'b60e40095562', 'build': 'build-18', 'suite': 'smoke', 'environment': 'lab', 'request_id': 'request-42'}, 'channels': ['cli'], 'network': 'local'}`
- test_run — `{'error': 'channel_denied: invalid value', 'unchanged': True, 'observer': {'phases': [], 'requests': [], 'deliveries': [], 'leases': 0}}`
- execute:test_run — `{'error': '{"code":"unknown_operation","operation":"test_run","field":"operation","hint":"ask source=catalog for this operation"}', 'unchanged': True, 'observer': {'phases': [], 'requests': [], 'deliveries': [], 'leases': 0}}`
- execute:test.run — `{'error': '{"code":"unknown_operation","operation":"test.run","field":"operation","hint":"ask source=catalog for this operation"}', 'unchanged': True, 'observer': {'phases': [], 'requests': [], 'deliveries': [], 'leases': 0}}`
- execute:run — `{'error': '{"code":"unknown_operation","operation":"run","field":"operation","hint":"ask source=catalog for this operation"}', 'unchanged': True, 'observer': {'phases': [], 'requests': [], 'deliveries': [], 'leases': 0}}`
- execute test.import и CLI test status — `{'result': 'stored', 'attempts': 1, 'trusted': False, 'observer': {'phases': [], 'requests': [], 'deliveries': [['ci-run', 'import:ci:facts.xml', False, 1]], 'leases': 0}, 'cli_attempts': [0, 1], 'cli_complete': False}`
- execute test.import и CLI test status — `{'result': 'duplicate', 'attempts': 1, 'trusted': False, 'observer': {'phases': [], 'requests': [], 'deliveries': [['ci-run', 'import:ci:facts.xml', False, 1]], 'leases': 0}, 'cli_attempts': [0, 1], 'cli_complete': False}`
- Очистка cli — `{'root': False, 'home': False}`

Одноразовый стенд закрыт.

## Q73

Попытка Q73-8b16af40fa6e40f6be40bda5cee5e524, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 1.79 с.

Копия records, корень 91625a6c12123f80, вход 138c7f059ec09064. Начальные права — без дополнительных разрешений записи.

- первая страница — `['case52', 'case100']`
- детали — `case100`
- смена сборки — `green`

Одноразовый стенд закрыт.

## Q74

Попытка Q74-efb48ba2ca3443898bfb981fc8d88d2b, сборка 85638d2dfebc8b8b5e69c52964f1b0e57b47e988142e759f2fc71b64bd87473a. Клиент 1.30.0. Длительность 2.27 с.

Копия records, корень a6105f97cc024bb9, вход 138c7f059ec09064. Начальные права — без дополнительных разрешений записи.

- первая страница — `['case100']`
- детали — `case100`
- смена редакции — `stale_cursor`

Одноразовый стенд закрыт.

## Q75

Попытка Q75-88122055ec434f448777217141a3cb27, сборка 0.11.1+33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент mcp 1.30.0.

Копия A, отпечаток входов 3b11193dadfd7ba1. Права — read_only, fresh HOME.

- 1 — `{'version': '162a548557e8', 'mode': 'full', 'complete': True, 'required_complete': True, 'hits': 7, 'source': 'planning', 'authorized': False}`
- 2 — `{'version': '4243d978234d', 'mode': 'delta', 'complete': False, 'required_complete': False, 'issues': ['Запрос — источник недоступен или вне области чтения docs/.spydell/topic/remote.md', 'Сверить исчезнувшие адреса. Недоступность не означает отзыв.'], 'hits': 3, 'unavailable': [{'path': 'docs/.spydell/topic/remote.md', 'line': 1}], 'revoked': [{'path': 'docs/.spydell/topic/access.md', 'line': 1}], 'unchanged': False, 'source': 'planning', 'authorized': False}`
- 3 — `{'version': '4243d978234d', 'mode': 'delta', 'complete': False, 'required_complete': False, 'issues': ['Запрос — источник недоступен или вне области чтения docs/.spydell/topic/remote.md', 'Сверить исчезнувшие адреса. Недоступность не означает отзыв.'], 'hits': 1, 'unavailable': [{'path': 'docs/.spydell/topic/remote.md', 'line': 1}], 'revoked': [{'path': 'docs/.spydell/topic/access.md', 'line': 1}], 'unchanged': True, 'source': 'planning', 'authorized': False}`
- 4 — `{'version': '725f7c999fd4', 'mode': 'delta', 'complete': True, 'required_complete': True, 'hits': 2, 'revoked': [{'path': 'docs/.spydell/topic/access.md', 'line': 1}], 'unchanged': False, 'source': 'planning', 'authorized': False}`

Одноразовый стенд закрыт.

## Q76

Попытка Q76-1cd7a8f66f4e4fabb32d1d6ddf816c21, сборка 0.11.1+325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент codex-cli 0.179.0.

Копия A, отпечаток входов ca31bafb41b87e88. Права — read_only / no grants.

Клиент с локальным имитатором, сверены 48 наблюдений. Ниже перечислены отличительные шаги этой карточки.

- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- no history from preparation — `[]`
- successful readiness — `[None, ['1.1']]`
- successful readiness — `[None, ['1.1']]`
- Codex build — `0.11.1+325b0c19fc42`
- plan.queue 74af4194 — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- implement.readiness 74af4194 — `{'keys': ['coverage'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.assign 74af4194 — `{'keys': ['context', 'handoff'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan 74af4194 — `{'catalog': 'catalog:plan', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- step rejection — `True`
- plan.queue 74af4194 — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.queue 74af4194 — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.queue 74af4194 — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.queue 74af4194 — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.queue 74af4194 — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- independent recipient — `True`
- implement.readiness e1217fd2 — `{'keys': ['readiness', 'dependencies', 'coverage'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.queue e1217fd2 — `{'keys': ['next'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- per-recipient marks — `2`
- stand unchanged — `True`

Одноразовый стенд закрыт.

## Q77

Попытка Q77-6b53b128b4ea4df48267e4f08375d1ed, сборка 0.11.1+325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент codex-cli 0.179.0.

Копия A, отпечаток входов ca31bafb41b87e88. Права — read_only / no grants.

Клиент с локальным имитатором, сверены 32 наблюдений. Ниже перечислены отличительные шаги этой карточки.

- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- no history from preparation — `[]`
- Codex build — `0.11.1+325b0c19fc42`
- cancel before submission — `[None, [{'operation': 'next', 'tool': 'execute', 'label': 'Choose the next task', 'effect': 'read'}, {'operation': 'dependencies', 'tool': 'execute', 'label': 'Inspect task dependencies', 'effect': 'read'}, {'operation': 'readiness', 'tool': 'execute', 'label': 'Check task readiness', 'effect': 'read'}]]`
- no rows on cancellation — `[]`
- competing turn/start — `['catalog:plan.queue', None]`
- plan.queue fc69dfac — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan fc69dfac — `{'catalog': 'catalog:plan', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[['spydell', 'ask', 'completed']]`
- one of two pages — `['coverage', 'matrix']`
- confirmed marks — `['coverage', 'dependencies', 'matrix', 'next', 'readiness']`
- new MCP process — `True`
- plan.queue fc69dfac — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- spec.checks fc69dfac — `{'keys': ['test.inventory', 'test.plan'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan fc69dfac — `{'catalog': 'catalog:plan', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[['spydell', 'ask', 'completed']]`
- full catalog available — `['next', 'dependencies', 'readiness']`
- stand unchanged — `True`

Одноразовый стенд закрыт.

## Q78

Попытка Q78-77cc68a217cc4997b716d417ecd11e71, сборка 0.11.1+325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент codex-cli 0.179.0.

Копия A, отпечаток входов ca31bafb41b87e88. Права — read_only / no grants.

Клиент с локальным имитатором, сверены 22 наблюдений. Ниже перечислены отличительные шаги этой карточки.

- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- short — `unchanged`
- restore — `['full', True]`
- recipient — `['full', True]`
- anonymous — `['catalog:plan.queue', None, []]`
- linked step — `['next', 'dependencies', 'readiness']`
- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- B root — `['full', True, False]`
- B unaffected — `True`
- Codex build — `0.11.1+325b0c19fc42`
- plan.queue bb3d75de — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- codex compaction — `True`
- plan.queue bb3d75de — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- managed restoration — `full`
- stand unchanged — `True`

Одноразовый стенд закрыт.

## Q81

Попытка Q81-362b3cf6414942ab8c29c28e315271fd, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 0.86 с.

Копия sync, корень cb42adaeb15daf83, вход 5f1be319f09d0189. Начальные права — ['test.sync'].

Копия qa, корень 87178c235891e2b6, вход 345b36a63af04bb9. Начальные права — ['test.publish'].

- поиск протокола — `['test.publish', 'test.publish_preview']`
- контракт test.publish — `['write', ['build', 'change', 'expected', 'revision', 'selection']]`
- контракт test.publish_preview — `['read', ['build', 'change', 'revision', 'selection']]`
- контракт test.sync_preview — `['read', ['change']]`
- контракт test.sync — `['write', ['change', 'revision']]`
- план после sync — `2`
- предпросмотр без записи — `9fade331cef4691f`
- запись — `True`

Одноразовый стенд закрыт.

## Q82

Попытка Q82-ea8affcbfd0d4440a2ddf732cd169a5a, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 1.01 с.

Копия C, корень 254db80a3e1dd258, вход 4b9f81e77594b043. Начальные права — ['project.init'].

Копия bundle, корень 239041ccb61797c2, вход a5cc17da1263426d. Начальные права — ['bundle.create'].

- повтор init — `без изменений`
- один корень — `совпадает`
- повтор комплекта — `3`
- сравнение с CLI — `совпадает`

Одноразовый стенд закрыт.

## Q83

Попытка Q83-d0faa20239cb47f294be4c72a9537b42, сборка 0.11.1+325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент codex-cli 0.179.0.

Копия A, отпечаток входов ca31bafb41b87e88. Права — read_only / no grants.

Клиент с локальным имитатором, сверены 34 наблюдений. Ниже перечислены отличительные шаги этой карточки.

- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- no history from preparation — `[]`
- Codex build — `0.11.1+325b0c19fc42`
- plan.queue 213e6e8e — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.assign 213e6e8e — `{'keys': ['context', 'handoff'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan 213e6e8e — `{'catalog': 'catalog:plan', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- step rejection — `True`
- plan 85e130f8 — `{'catalog': 'catalog:plan', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[['spydell', 'ask', 'completed']]`
- coverage description — `['coverage']`
- spec.checks 85e130f8 — `{'keys': ['matrix', 'test.inventory', 'test.plan'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan 85e130f8 — `{'catalog': 'catalog:plan', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[['spydell', 'ask', 'completed']]`
- all four explicit — `['coverage', 'matrix', 'test.inventory', 'test.plan']`
- implement.readiness 85e130f8 — `{'keys': ['readiness', 'dependencies'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- stand unchanged — `True`

Одноразовый стенд закрыт.

## Q84

Попытка Q84-20b95c344491482fb93d56c6447a9201, сборка 0.11.1+325b0c19fc429643d9cc7b0f99c57a89f7ea82598b4803c0ba106e1a04b62791. Клиент codex-cli 0.179.0.

Копия A, отпечаток входов ca31bafb41b87e88. Права — read_only / no grants.

Клиент с локальным имитатором, сверены 34 наблюдений. Ниже перечислены отличительные шаги этой карточки.

- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- Codex build — `0.11.1+325b0c19fc42`
- plan.queue 9c4c36fe — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- plan.queue 9c4c36fe — `{'keys': ['dependencies'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- server build — `0.11.1+325b0c19fc42`
- candidate — `325b0c19fc42`
- error dependencies — `True`
- new contract — `[True, True]`
- plan.queue 9c4c36fe — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- versions — `4`
- plan.queue 9c4c36fe — `{'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- SQLite fields — `['scope', 'operation', 'version', 'confirmed']`
- no plaintext — `False`
- TTL minus one — `[2591999.0, 2591999.0, 2591999.0, 2591999.0]`
- stale rows before reopening — `4`
- plan.queue 9c4c36fe — `{'keys': ['next', 'dependencies', 'readiness'], 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- after expiry — `[1702592000.0, 1702592000.0, 1702592000.0]`
- plan.queue 9c4c36fe — `{'catalog': 'catalog:plan.queue', 'issue': 'history_unavailable', 'has_schema': False, 'confirmed': True}`
- same files after delivery — `True`
- explicit tools — `[]`
- unchanged access — `False`
- stand unchanged — `True`

Одноразовый стенд закрыт.

## Q85

Попытка Q85-c7f5491afb2a48a58e94150c0bffcc10, сборка 33722875e24c943a77346ed77fabb5ed661acfa984f00dee83f15b4aaf118aa7. Клиент 1.30.0. Длительность 1.18 с.

Копия qa, корень 584a55e213e3ac6b, вход da21ea2edec0e62b. Начальные права — без дополнительных разрешений записи.

Копия import, корень 16ecd1c24959a23a, вход 4d09cfe8770bbe0a. Начальные права — ['test.publish'].

Копия A1, корень ce8fa14d18c8cd13, вход b994b6ecaf3dd51b. Начальные права — ['test.publish'].

- предпросмотр без записи — `9fade331cef4691f`
- запись закрыта — `без изменений`
- запись — `True`
- test.import — `отказ без записи`
- move.apply — `отказ без записи`

Одноразовый стенд закрыт.

## Q850

Попытка Q850-03574bebdd654e89aeeab1f0bceb2cd1, сборка 85638d2dfebc8b8b5e69c52964f1b0e57b47e988142e759f2fc71b64bd87473a. Клиент 1.30.0. Длительность 0.73 с.

Копия record, корень 12f88d308a75dce5, вход ad2363d337d8d1da. Начальные права — ['test.record'].

- совпадение шагов — `['save', 'retry', 'reopen']`
- доверенная попытка — `retry`
- сверка CLI — `1`
- план повтора без старта — `open`

Одноразовый стенд закрыт.

## Повтор затронутых проверок

Кандидат 4c91be51640eac1062bb30e9a3f3bd4ab5859b646551c37eeb618d17448c728c. План 4a983469574a6b3223c72a9286560f82ee3c11e4baffceba2c8ba0b1297e4b5e. Исполнитель — агент. Для проверки обработчиков аргументов, каталога и страниц использованы отдельные временные проекты MCP stdio. Для подсказок на шагах — изолированный Codex с локальными фиксированными ответами. Права и ожидаемые результаты те же, что в карточках выше. После выхода временные стенды закрыты. Все восемь попыток прошли.

- Q62-31edcdc4ef9045beae523d0d3d6bc938 · A d6e6f8abba300518 · шаг, одна схема, развилка, восстановление теста
- Q63-751433420c3947fb981e23cf6cc0910f · A 1ed5fa5bfd500777 · первый вызов, адрес, вне шага без записи
- Q65-30c7e551634c47d4ba43918147d4b576 · qa 7ae48315227a2241 · предпросмотр без записи, запись, custom local, custom published, поиск code, поиск planning, read_only local, read_only published, поиск code, поиск planning, восстановление local, восстановление published
- Q73-df5679b4b8724ffdbb727be2825ef2e8 · records 138c7f059ec09064 · первая страница, детали, смена сборки
- Q74-f5ec565b4b8f4476aa2959aa008eef85 · records 138c7f059ec09064 · первая страница, детали, смена редакции
- Q81-5d5a1818e0bf4c22bd0705496e858dbe · sync 872c3bef57a45d94, qa db36522ea94549a7 · поиск протокола, контракт test.publish, контракт test.publish_preview, контракт test.sync_preview, контракт test.sync, план после sync, предпросмотр без записи, запись
- Q76-af573c543c594a17880aa981a30f6615 · A acc1ea9e1e059bee · управляемый Codex, 48 контрольных точек, операции без записи
- Q83-b334431423b34d388124da67974ca0a5 · A d964378802018f7f · управляемый Codex, 34 контрольных точек, операции без записи

## Прямые проверки после ревью
<a id="final-checks"></a>

План 4a983469574a6b3223c72a9286560f82ee3c11e4baffceba2c8ba0b1297e4b5e. На 866d7457 через MCP stdio повторены затронутые маршруты на изолированных копиях с теми же правами. Все попытки прошли. На 2290217e изменилась только граница числа ссылок при создании записи. Действия с ней проверены отдельно.

- Q63-cc2b8fdc7a764855a2d295d9e01b5cf6 · первый вызов, адрес, вне шага без записи
- Q65-9a966b644c14444db464dce15f8a20ca · предпросмотр без записи, запись, custom local, custom published, поиск code, поиск planning, read_only local, read_only published, поиск code, поиск planning, восстановление local, восстановление published
- Q68-dbbc1fd3bc954597b0681ef31dca4c6c · повтор двух вопросов
- Q69-d8b0dd3c61e248929eba1c6105f93466 · конфликт
- Q73-ece1b4edc88541999029a4b6049f60b2 · первая страница, детали, смена сборки
- Q74-c3b4d7f8631a44cabe431fbb29786d18 · первая страница, детали, смена редакции
- Q81-1f44c205b6e4408da66884c548361b7c · поиск протокола, контракт test.publish, контракт test.publish_preview, контракт test.sync_preview, контракт test.sync, план после sync, предпросмотр без записи, запись
- Q85-c31762b2757446c699e427d6f9435329 · предпросмотр без записи, запись закрыта, запись, test.import, move.apply
- Q850-fea9e80bc9a34581b61b33e3b65dfe7c · совпадение шагов, доверенная попытка, сверка CLI, план повтора без старта
- Q75-0a40a39ac0a94107a405e139cd4825be · явный отзыв, отрицание, недоступность источника, повтор и восстановление.

Итоговая сборка 2290217e457ee0311840a84ded8d6da35748948b38edddea7dfcc9cfc6a96c3c. Codex 0.179.0, автономные временные профили, запуск run.1MtwO2. Для Q61 и Q62 проверены установка и каталог. Q61 повторена после обновления с dbc3cfc. В обоих проектах сохранились все 20 файлов и номер R1_Q11. Старый config_check отклонён. Отпечаток пакета с включёнными файлами 93958c3dd1c32ee085b8313841878d04f2efe95f9e23a47a7d7144d8ecffeeff совпал с ожидаемым.

Прямой прогон через MCP stdio на 2290217e, отдельные временные проекты без разрешения записи. Проверки завершились успешно, временные проекты закрыты.

- 8d3c18bdf0b048b1a70fa603808dcfd0 · без навыка проверки summary и action verify вернули одну причину отказа, положительного заключения нет.
- 1562f57cae18400ca13e6677a7771f42 · справочник без заданного хранилища вернул полный ответ, затем изменения и полный ответ второму получателю.
- 92561dafa8484409920654d5a8ef56b1, ef350c6c1b71486aa79e7b3d10c89b13, f82781d462b147fbb3f1f3178d7fa172 · resource, bundle.create и resource_edit отклонили 31 ссылку. С 30 ссылками запрос дошёл до проверки прав. Записей не было.
- 50c661cd308d4fe787795f662ac4bbc6 · для test.render ответы с 2 и 2.0 совпали. Значения 2.5 и true отклонены.
- Q64-f04eb6053e1f480ab4d87234ba78994a · тот же ресурс карточки 7b13a018bb1b51ef и два исходных вопроса. В ответе сервера текст и структура для 17 и 17.0 совпали с принятой попыткой Q64-4c580354. Дробное 17.5 и логическое значение отклонены. Файлы временной копии не изменились.

## Проверки после сверки с требованиями
<a id="review-repeats"></a>

Сборка ce56b72cf4e140bd0e3729b61e480827c744b10c3ffa0f5fca6ab2e3ca0032d1, отдельная копия stage.qTAlO0, stdio. Проверены изменённые шаги. Для остальных действуют указанные выше результаты.

- Q63-7f5df708 и Q69-d02be212. Готовность вне текущего шага и отказ записи при конфликте прошли. Сохранено изменение второго клиента.
- Q76, дополнение к проверке выдачи подсказок. Для задачи 1.3 в одном соединении первым шагом была 1.1 (cb3d4885), затем 1.2 (fcad5989), затем 1.3 стала доступной (782b8758). Все причины сохранены. Повторной справки нет.
- cc1e91a6. Неверный тип contract вернул invalid_arguments, readiness, contract и способ исправления. Для resource, bundle.create и resource_edit проверены пределы 30 и 31 без записи (7948bd1a, b9a37a81, 1ab456dc).
- Q79 и Q80. [Схемы](work.md#final-build) и [повтор изменившейся пары](measurement.md#lookup-repeat).
