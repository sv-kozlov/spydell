# Tasks

Project goal: Spydell помогает агенту довести замысел пользователя до проверенного результата, сохраняя цель и обязательные ограничения на длинных этапах работы и передавая только нужный контекст.
Main epic: E1

## Initiative I1 — Проверяемое поведение от требования до приёмки
<a id="инициатива-i1--проверяемое-поведение-от-требования-до-приёмки"></a>

[Решения №1053–1062](../../../docs/.spydell/testing/map.md) · [Требования T01–T11](../../../docs/.spydell/testing/requirements.md) · [Границы изменения](proposal.md) · [Дизайн](design.md) · [Матрица](acceptance/spec-matrix.md) · [QA](acceptance/qa-plan.md)

### Epic E1 — Владелец видит, какой результат ещё не подтверждён на общей сборке
<a id="эпик-e1--владелец-видит-какой-результат-ещё-не-подтверждён-на-общей-сборке"></a>

MVP: 6.2
Acceptance: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6

**Первый показ.** На подготовленном пакете с одной карточкой импортированный успех E2E оставляет прямой проход открытым. Инженер получает лист, записывает блокировку и отдельное успешное исполнение. Проверка `test_direct_missing` сравнивает обе выдачи и состояния до и после. Для показа хватает локальных фактов. Запуск проекта, автоматический отбор, перенос в Git и пользовательская приёмка проверяются отдельно до завершения волны.

**Правила работы**

- Коды проверок ведут через матрицу к точным сценариям. Каждая задача включает воспроизводимый тест на [указанной границе](design.md#test-seams), документацию и пример для изменённого поведения, ссылку на результат и ревизию. В задаче навыка проверить контрольный пример и ближайший контрпример. В задаче утилиты сравнить ответы CLI и MCP, проверить отказ без лишних действий. Сохранить старые русские варианты, новые технические имена задавать на английском.
- В каждой правке соблюдать [правила репозитория](../../../AGENTS.md), включая README и проверку маршрутов при применимости. Временное упрощение отметить в коде и карте с пределом и условием пересмотра. Общий результат предшественника независимо проверить до зависимой работы. Основание для приёмки — одна согласованная сборка и актуальная редакция. Весь пакет остаётся на действующей схеме, v2 испытывается на изолированных копиях.
- Прямые блокировки задаёт только поле `Depends on`. Буква группы подсказывает порядок. `Parallel` указывает пример кандидата, совместимость проверяется в обе стороны. После общей основы можно разнести выдачу карточек, историю и синхронизацию по отдельным рабочим копиям. Ветви навыков можно вести с начала. Сборку и реальный стенд делить только при независимых данных и ресурсах.
- В поле `Areas` указаны основные места правки и ресурсы. Общие изменения Reader, CLI, MCP, схем, README и инструкций сводит один интегратор последовательно, включая пересечения с [own-agent-workflow](../own-agent-workflow/proposal.md). Перед выдачей сверить фактические пути, контракты, миграции и окружения по [правилам параллельной работы](../../../skills/spydell/references/execution.md). При пересечении сериализовать правки или разделить файлы и повторить проверку. Порядок слияния не добавляет предметной зависимости.

#### Task G1 — 1. Чтение одного случая без модели — strong/high, group A
<a id="задача-g1--1-чтение-одного-случая-без-модели--stronghigh-group-a"></a>

<!-- spydell:resource:2361673cfd1fa57bf0e5c209f84d4f4806e703e40969408aa17661f069aa1957:1.1 -->
- [x] 1.1 <a id="task-1-1"></a>Открыть один закреплённый пример v2 через `test plan` и `test_query` без сети, записи и БД. Провести его через Reader и чистый расчёт. Сохранить старые JSON и Markdown, отклонить смешение, потерю плана и неизвестную версию. Проверить импорты и одинаковый ответ в чистой установке, описать выбор версии. Проверки — test_offline_parity, test_legacy_read, test_same_card. Areas: [spydell/testing, spydell/core.py, spydell/api.py, spydell/cli.py, pyproject.toml]. Execution: strong/high; Parallel: 2.1; Basis: общий вход обоих клиентов и совместимость. [profiles: user, system, contract] Depends on none.

<!-- spydell:resource:32f475d56eb67cf7ac92bf217a11fabb304ed2e52626e8a89d1a2d0979a6f142:1.2 -->
- [x] 1.2 <a id="task-1-2"></a>Проверить YAML карточки, каталога и условий пакета при чтении плана. Описать поля и контрольные пары для составного ключа, уникальных шагов, подготовки, очистки, ID матрицы, циклов запусков и ограничений разбора. Развернуть полный план по ключу (check_id, environment, stage), объединить только равные условия и отклонить конфликт. Показать путь и поле ошибки, проверить канонические отпечатки, значимый порядок и дрейф только связанных входов. Проверки — test_stale_card, test_same_card, test_suite_dedup. Areas: [spydell/testing/plan.py, contract:inputs]. Execution: strong/high; Parallel: none; Basis: общая идентичность карточки и условий. [profiles: user, system, contract] Depends on 1.1.

#### Task G2 — 2. Проверки в навыках до кода и при разработке — strong/high, group A
<a id="задача-g2--2-проверки-в-навыках-до-кода-и-при-разработке--stronghigh-group-a"></a>

<!-- spydell:resource:633ba5b20ca5f1ca585711c682f6751e27ace93eeb414ae469297749a8077d9f:2.1 -->
- [x] 2.1 <a id="task-2-1"></a>Научить опрос и спецификацию различать повтор и новое намерение. Добавить форму примера, недопустимый эффект, ближайшую границу и ложное решение. Сравнить независимые прогнозы, изменить границу и проверить, что при двух исходах Q01 останавливает только спорную ветку. Проверки — eval_distinct_intent, eval_ambiguous_rule, eval_boundary_mutation. Areas: [skills/spydell-grilling, skills/spydell-interviewer, skills/spydell-spec, evals/test-design/rules]. Execution: medium/high; Parallel: 1.1; Basis: контрольные диалоги изолированы от CLI. [profiles: user] [required-skills.spec: spydell-grilling] [required-skills.verify: spydell-spec-review] Depends on none.

<!-- spydell:resource:921c23554ea93af8063764b095d16f903ae7b421232ed1ccd9a9cfa448cbdf64:2.2 -->
- [x] 2.2 <a id="task-2-2"></a>Добавить в навык архитектуры разбор инварианта на остановке между записью и ответом, гонке и восстановлении. Проверить обнаружение нарушенного ограничения и измеримый бюджет качества. В образце разделить модель, опыт и сборку, показать владельца допущения и предел вывода. Проверки — eval_concurrent_recovery, eval_architecture_control, eval_quality_budget. Areas: [skills/spydell-architecture, evals/test-design/architecture]. Execution: strong/high; Parallel: 2.1; Basis: риск ложного доказательства при отказе. [profiles: system, contract] [required-skills.spec: spydell-architecture] [required-skills.verify: spydell-spec-review] Depends on none.

<!-- spydell:resource:36977452f86a58beada915ebdba91bbaf2b1e15f021280a131c335c7fd141cd5:2.3 -->
- [x] 2.3 <a id="task-2-3"></a>Обновить методику плана и его ревью. Связать риск, свойство, границу, данные, стоимость, ответственного и критерий. На трёх примерах различить локальное правило, реальный стык и критический путь с восстановлением. Проверить расширение по факту изменений и условия пересмотра исключений. Проверки — eval_critical_coverage, eval_local_rule, eval_diff_expansion, eval_plan_cost. Areas: [skills/spydell/references, skills/spydell-spec-review, evals/test-design/strategy]. Execution: strong/high; Parallel: 2.2; Basis: общая методика, отдельный набор примеров. [profiles: user, system, contract] [required-skills.spec: spydell-qa] [required-skills.verify: spydell-spec-review] Depends on none.

<!-- spydell:resource:8f4025406f913f4b7ef927e68f0cc6dd255507ac374b307660976ca546815832:2.4 -->
- [x] 2.4 <a id="task-2-4"></a>Уточнить инструкцию разработки и образец журнала TDD Matt Pocock. Один независимый пример до минимальной правки, причина падения, успех и регрессия после ревью. Проверить уже зелёный пример, сбой стенда, двойник вместо интеграции и повтор исправленного дефекта. Проверки — eval_tdd_wrong_red, eval_tdd_already_green, eval_real_boundary, eval_tdd_retest. Areas: [skills/spydell-implement, evals/test-design/tdd]. Execution: medium/high; Parallel: 2.1; Basis: проверяемый цикл на отдельном учебном проекте. [profiles: system, contract] Depends on none.

#### Task G3 — 3. Передача карточки и запись наблюдений — strong/high, group B
<a id="задача-g3--3-передача-карточки-и-запись-наблюдений--stronghigh-group-b"></a>

<!-- spydell:resource:7b4c3d03a30e8c880409cd260b8eb81b9f4a24441b8863c34e8318beae888a76:3.1 -->
- [x] 3.1 <a id="task-3-1"></a>Из одной карточки через `render` выдать Markdown для QA и короткое поручение по роли. Сравнить шаги, условия, остановку и очистку в Q02. Проверить сокрытие реализации, исследовательский лист, отсутствие повторов в сессии, восстановление контекста и выдачу целых карточек по частям. Обновить примеры. Проверки — test_same_card, test_offline_parity, eval_exploration. Areas: [spydell/testing/plan.py, spydell/handoff.py, contract:query]. Execution: medium/high; Parallel: 2.4; Basis: стык выборки с поручением. [profiles: user, system] [required-skills.verify: spydell-qa] Depends on 1.2.

<!-- spydell:resource:3a524aa52976d0b7fcc5decbb275247650eea8c0b586a76fc6333e2e73f09b15:3.2 -->
- [x] 3.2 <a id="task-3-2"></a>Принять `spydell.run/v1` через `import` и открыть исходные попытки в локальной истории SQLite вне Git. Описать область копии, ID исполнения и наблюдения. Проверить дубликат, другой порядок доставки, конфликт двух версий, неизвестный источник и сохранение незавершённых шагов без запуска. Проверки — test_import_idempotence, test_conflicting_evidence, test_resume_unknown. Areas: [spydell/testing/store.py, contract:run]. Execution: strong/high; Parallel: 3.1; Basis: идемпотентность и разделение копий. [profiles: system, contract] Depends on 1.2.

<!-- spydell:resource:ce4e4922acaaa9d3e407cc17c9d2933b20004ada595043c24c572cd115212560:3.3 -->
- [x] 3.3 <a id="task-3-3"></a>Добавить `record` и `test_record` для наблюдений по назначению. Описать автора, роль, шаг, доказательство, очистку и первый непроверенный шаг. Проверить возврат после остановки, запрет слепого повтора, сохранение гипотез отдельно от фактов и невозможность подтвердить Q03 за человека. Проверки — test_same_card, test_human_required, test_resume_unknown, eval_exploration. Areas: [spydell/testing/runner.py, contract:record]. Execution: strong/high; Parallel: 3.1; Basis: запись с ограничением полномочий. [profiles: user, system] [required-skills.verify: spydell-qa] Depends on 3.2.

<!-- spydell:resource:dc633d28950e1684785f4bca6adb2466c29793827d5901ff2eca73f26e22dc38:3.4 -->
- [x] 3.4 <a id="task-3-4"></a>Расширить импорт именованными фактами и JUnit XML. Дать образец сопоставления полного имени с параметрами. На повторной доставке CI проверить идентичность, пропуски, неоднозначные дубли, неразобранные ошибки и отказ засчитывать сводное число. Подтвердить отсутствие исполнения из отчёта. Проверки — test_import_idempotence, test_conflicting_evidence, test_configured_run. Areas: [spydell/testing/store.py, spydell/observations.py, contract:import]. Execution: medium/high; Parallel: 3.3; Basis: изолированные форматы импорта. [profiles: system, contract] Depends on 3.2.

#### Task G4 — 4. Подбор проверок по изменению — strong/high, group B
<a id="задача-g4--4-подбор-проверок-по-изменению--stronghigh-group-b"></a>

<!-- spydell:resource:35579f80d00fd3e3df1af49ca26003a9467f4413abec3201272e04f9daae44a7:4.1 -->
- [x] 4.1 <a id="task-4-1"></a>Показать `inventory` без записи на существующем проекте. Описать базу сравнения. Проверить индекс, незаписанные правки, новые и удалённые файлы, оба имени при переносе и циклы компонентов. Вывести кратчайшее объяснение для каждого потребителя и долг только как справку вне изменённых путей. Проверки — test_incremental_inventory, test_impact_shared, test_impact_gap. Areas: [spydell/testing/plan.py, contract:inventory]. Execution: strong/high; Parallel: 3.2; Basis: обратные связи графа Git. [profiles: system, contract] Depends on 1.2.

<!-- spydell:resource:9184ef4c65675e0688e4f3b82d7189747e6fcc6b1e8d0d4d6fd51dbc9bb91590:4.2 -->
- [x] 4.2 <a id="task-4-2"></a>Расширить `plan` пятью видами выборки, стоимостью и причинами. На паре complete/partial проверить запасную регрессию без потери найденного, при её отсутствии показать пробел. Проверить неизвестный риск, реальный стык, прямой путь, отдельный E2E и коллекцию. При пересечении наборов сохранить все причины включения и полный знаменатель. Описать исключения. Проверки — test_impact_gap, test_suite_dedup, eval_critical_coverage, eval_local_rule, test_incremental_inventory. Areas: [spydell/testing/plan.py, contract:selection]. Execution: strong/high; Parallel: 3.3; Basis: неполные связи могут скрыть обязательство. [profiles: user, system, contract] Depends on 4.1.

#### Task G5 — 5. Обновление плана и переход на новую версию — strong/high, group C
<a id="задача-g5--5-обновление-плана-и-переход-на-новую-версию--stronghigh-group-c"></a>

<!-- spydell:resource:a3980de36bca890efa8c460ae497908cda910a605d3c8ec9103f600a45dd4fa3:5.1 -->
- [x] 5.1 <a id="task-5-1"></a>Дать `sync` с предпросмотром и явной записью условий, матрицы и восьми колонок Cases одной восстанавливаемой операцией. Описать закрепление входов и адрес правки YAML. Проверить сохранение Q, авторских байтов, конфликт ручной правки, прерывание при создании, восстановление без потери чужой записи и нулевой повтор. Запретить активацию поверх старых результатов. Проверки — test_stale_card, test_same_card, test_legacy_read. Areas: [spydell/transaction.py, spydell/resource_writer.py, spydell/resource_editor.py, spydell/readiness.py, migration:plan]. Execution: strong/high; Parallel: 3.2; Basis: новая граница транзакции документов. [profiles: user, system, contract] Depends on 1.2.

<!-- spydell:resource:50706ee85c44c38be468d347dbe1018015fbdbfdfd445d898ceeafb6fe6ce267:5.2 -->
- [x] 5.2 <a id="task-5-2"></a>По результатам инвентаризации показать переход только изменённых путей и откат на двух копиях. Проверить явное сопоставление прежних Q и отказ при неоднозначности. Любой старый источник, даже пустой, даёт `legacy_results_present`. Для продолжения показать отдельный пакет со ссылкой без переноса успеха. Сверить старым клиентом байты, ссылки, прежние выводы и отсутствие ложной готовности v2. Проверки — test_legacy_read, test_incremental_inventory, test_archive_snapshot. Areas: [spydell/compat.py, migration:plan, env:legacy]. Execution: strong/high; Parallel: 4.2; Basis: совместимость с предыдущим клиентом. [profiles: system, contract] Depends on 4.1, 5.1.

#### Task G6 — 6. Пробелы в подтверждении сценария — strong/high, group C
<a id="задача-g6--6-пробелы-в-подтверждении-сценария--stronghigh-group-c"></a>

<!-- spydell:resource:cf497aa343d9a1d5c90a6a2eb03f74d900f9f945800b87275b71d0a37df63ae4:6.1 -->
- [x] 6.1 <a id="task-6-1"></a>Реализовать локальный `status` по полному плану. На паре с пропущенным `reopen` получить 1 из 2 обязательств и 0 из 1 сценариев, после полного повтора получить успех. Описать четыре состояния, причины и нулевой знаменатель. Проверить неверную сборку, карточку, среду, конфликт и запрет склейки попыток. Проверки — test_direct_missing, test_variant_gap, test_stale_card, test_conflicting_evidence, test_mixed_outcome. Areas: [spydell/testing/evidence.py, contract:status]. Execution: strong/high; Parallel: 4.2; Basis: общий расчёт без доступа к исполнителю. [profiles: user, system, contract] Depends on 3.2.

<!-- spydell:resource:58a3fa43899037fe09a4f989a675c9cb83dc48e2f4dfc0519357a8f760e9bac7:6.2 -->
- [x] 6.2 <a id="task-6-2"></a>Показать владельцу через CLI и MCP, что зелёный E2E не закрывает отсутствующий прямой прогон. Выдать ровно одну карточку, записать блокировку, затем отдельный полный проход на той же сборке. Сравнить смену причины и итог без модели. Проверить запрет зачёта одного исполнения дважды. Добавить воспроизводимый пример. Проверки — test_direct_missing. Areas: [spydell/core.py, spydell/api.py, spydell/cli.py, contract:query]. Execution: strong/high; Parallel: 5.2; Basis: первый сквозной показ объединяет карточку, запись и расчёт. [profiles: user, system, contract] [required-skills.verify: spydell-qa] Depends on 3.1, 3.3, 6.1.

#### Task G7 — 7. Разрешённый запуск и восстановление — strong/high, group C
<a id="задача-g7--7-разрешённый-запуск-и-восстановление--stronghigh-group-c"></a>

<!-- spydell:resource:fa6a94a1f0d1cc37e6ee694ad9d43e9fac2436391a161c605fefcc4844fb7b56:7.1 -->
- [x] 7.1 <a id="task-7-1"></a>Проверить допуск без создания процесса. Описать закрытый местный профиль CLI и MCP для корня, канала, среды, исполнителя, подготовки, очистки и лимитов. Проверить отказ для произвольных полей, рабочей среды, смены файла, версии стенда, отсутствия изоляции и полномочий. Допустить только проверенный неизменяемый снимок. Проверки — test_deny_unknown, test_configured_run. Areas: [spydell/testing/runner.py, contract:permission]. Execution: strong/high; Parallel: 6.1; Basis: граница локального разрешения. [profiles: system, contract] Depends on 1.2.

<!-- spydell:resource:98d8f8fef29859a45da39daa8785d416251a377f323882007fa90235c3ba82ba:7.2 -->
- [x] 7.2 <a id="task-7-2"></a>Зарезервировать намерение и ресурс одной короткой транзакцией SQLite. Описать `status --request-id` и `reconcile`. Двумя процессами проверить повтор, конфликт параметров, занятый стенд, независимый ресурс, отсутствие внешней аренды, смену плана после обрыва и запоздалое снятие чужой аренды. Неизвестный исход требует сверки и очистки. Проверки — test_resource_exclusion, test_interrupted_attempt, test_resume_unknown. Areas: [spydell/testing/store.py, env:lease]. Execution: strong/high; Parallel: 6.1; Basis: согласование копий при обрыве. [profiles: system] Depends on 3.2.

<!-- spydell:resource:030265605789499171d5ba82886e67cdcbdefcb48fc3f11530dc5b713d594ba8:7.3 -->
- [x] 7.3 <a id="task-7-3"></a>Подключить явный `test run` по готовой выборке с файлом назначения, подготовкой, фиксированным процессом без оболочки и очисткой. Описать журнал без секретов. На контрольном процессе проверить лимиты, отмену до и после эффекта, сохранность наблюдений при ненулевом коде, пустой успех и запрет повторного использования после сбоя очистки. Проверки — test_configured_run, test_interrupted_attempt, test_resource_exclusion, test_deny_unknown. Areas: [spydell/testing/runner.py, spydell/cli.py, env:runner]. Execution: strong/high; Parallel: 5.2; Basis: процесс с побочными эффектами. [profiles: system, contract] Depends on 4.2, 7.1, 7.2.

<!-- spydell:resource:1d3b155e846ad10b3a8ec5631056d9f31f729276ec55a7d8c008025430ae6184:7.4 -->
- [x] 7.4 <a id="task-7-4"></a>Открыть отдельный MCP `test_run` по строгой схеме и описать отличия прав чтения, записи и внешнего действия. На живых клиентах проверить одинаковые ограничения, отказ через `execute`, отсутствие запуска при импорте и чтении, повтор запроса через другой разрешённый канал и одну попытку после импорта того же отчёта. Проверки — test_deny_unknown, test_configured_run, test_import_idempotence, test_offline_parity. Areas: [spydell/api.py, spydell/cli.py, contract:run]. Execution: strong/high; Parallel: 9.1; Basis: общие точки входа обоих клиентов. [profiles: system, contract] Depends on 7.3.

#### Task G8 — 8. Реальный браузер и коллекции API — strong/high, group D
<a id="задача-g8--8-реальный-браузер-и-коллекции-api--stronghigh-group-d"></a>

<!-- spydell:resource:9a028cea3a529ef3f883083770bc431d5407fea262046994e56e4d8807ac0526:8.1 -->
- [x] 8.1 <a id="task-8-1"></a>Привязать проектный сценарий к редакции карточки и ID шагов. Дать образец Playwright и прямого вызова CLI. На реальном браузере проверить отдельное исполнение, потерю шага, обход через API, остановку и смену карточки. Отклонить внутреннюю функцию вместо CLI и автоматическую оценку за человека. Проверки — test_browser_steps, test_ui_substitution, test_human_required, test_resume_unknown, test_direct_cli. Areas: [spydell/testing/runner.py, env:browser, tests/direct]. Execution: strong/high; Parallel: 5.2; Basis: реальные каналы и достоверность наблюдения. [profiles: user, system] [required-skills.verify: spydell-qa] Depends on 6.2, 7.3.

<!-- spydell:resource:65a82a78be35fa6cc40faffbeec39bd167e88b89caaf484c073ffc21b51b6173:8.2 -->
- [x] 8.2 <a id="task-8-2"></a>Научить QA готовить исполняемый набор для каждого изменённого публичного API. Поставить учебную коллекцию Postman, данные, безопасный шаблон и инструкции одиночного и пакетного запуска. На чистом стенде проверить создание, повтор, чтение, очистку и неверный ответ. Сохранить штатный формат проекта без второго каталога. Проверки — test_http_default, test_api_existing, eval_negative_control. Areas: [skills/spydell-qa, tests/api-collections, env:collection]. Execution: medium/high; Parallel: 3.2; Basis: автономное испытание средствами проекта. [profiles: user, contract] [required-skills.verify: spydell-qa] Depends on 1.2.

<!-- spydell:resource:e702f40712f5975ee16d0da5e7e968fe932321f81bb1b0595b5a8eeb7547e341:8.3 -->
- [x] 8.3 <a id="task-8-3"></a>Связать результаты штатной коллекции с операцией, версиями потребителя, поставщика и контракта, состоянием и заменами. Описать различие формы и эффекта. Проверить неверные единицы при верной схеме, зелёный слабый набор и доставку, порядок, повтор и итог события у реального потребителя. Проверки — test_api_existing, eval_semantic_mismatch, eval_negative_control, eval_real_boundary. Areas: [spydell/testing/runner.py, spydell/testing/evidence.py, env:api]. Execution: strong/high; Parallel: 5.2; Basis: различение контракта и семантики. [profiles: system, contract] Depends on 8.2, 7.3, 6.1.

#### Task G9 — 9. Переносимая приёмка и отчёты — strong/high, group D
<a id="задача-g9--9-переносимая-приёмка-и-отчёты--stronghigh-group-d"></a>

<!-- spydell:resource:f67a93668f9c5ec43fe7ae96bda07cf9cfaf38e8c62daba9bdeac40411860af1:9.1 -->
- [x] 9.1 <a id="task-9-1"></a>Подготовить `publish` с предпросмотром, явным отбором, обезличиванием и атомарной записью `spydell.acceptance/v2` без отправки. Описать снимки, основания выбора и сохранение существенных провалов. Проверить конкурирующую замену, смешение форматов, изменение выборки, секреты и неизменность редакции плана. Проверки — test_stale_card, test_conflicting_evidence, test_archive_snapshot, test_variant_gap. Areas: [spydell/testing/store.py, contract:publish]. Execution: strong/high; Parallel: 7.1; Basis: переносимый протокол и защита истории. [profiles: system, contract] Depends on 6.1.

<!-- spydell:resource:63d67fcc535b98550068ddd78f9229a1486a5de61f35d3e0a32b5c7883f411fb:9.2 -->
- [x] 9.2 <a id="task-9-2"></a>Прочитать протокол в чистом клоне без БД и сети. До фильтрации сверить весь состав с планом. На удалении обязательства вместе с попыткой получить `plan_mismatch` с прежним знаменателем. Проверить архив после замены карточки, неполные исходники и недоступное вложение. Описать границы исторического вывода. Проверки — test_archive_snapshot, test_variant_gap, test_stale_card, test_conflicting_evidence, test_report_parity. Areas: [spydell/testing/evidence.py, spydell/trace.py, env:clone]. Execution: strong/high; Parallel: 7.3; Basis: риск ложной полноты при утрате данных. [profiles: system, contract] Depends on 9.1.

<!-- spydell:resource:2ef1ec6aae440555be25875dc843fbfff34bcf06e3f24d4d1bd4dc803fe3964f:9.3 -->
- [x] 9.3 <a id="task-9-3"></a>Выдать `retest` без запуска. От дефекта и шага перейти к исходной попытке, владельцу, исправленной сборке и регрессии всех потребителей. На общем компоненте проверить причины повтора и сохранение открытого дефекта до подтверждения всех затронутых путей. Описать запрет переноса успеха между редакциями. Проверки — test_defect_retest, test_impact_shared, test_stale_card. Areas: [spydell/testing/evidence.py, contract:retest]. Execution: strong/high; Parallel: 7.2; Basis: регрессия по фактическому влиянию. [profiles: user, system, contract] Depends on 4.2, 6.1.

<!-- spydell:resource:5ae59d8ba7ea315f545a1788a0d60ee6284415b14027a03830a94ef9849d9ec0:9.4 -->
- [x] 9.4 <a id="task-9-4"></a>Свести `report`, `status`, `check coverage` и `verify` к одному расчёту. Обновить формы хода и итога. Проверить Q04, фильтр одного Q, расхождение локальной и опубликованной версии, владельцев, исключения, остаточный риск, контроль выпуска и откат. Отделить структуру, содержание, независимое заключение, QA и решение владельца. Проверки — test_mixed_outcome, test_release_separation, test_report_parity, test_human_required. Areas: [spydell/artifacts.py, spydell/actions.py, spydell/core.py, contract:report]. Execution: strong/high; Parallel: 8.2; Basis: единая семантика приёмки. [profiles: user, system, contract] [required-skills.verify: spydell-qa] Depends on 9.2, 9.3.

#### Task G10 — 10. Единый маршрут навыков и утилиты — strong/high, group E
<a id="задача-g10--10-единый-маршрут-навыков-и-утилиты--stronghigh-group-e"></a>

<!-- spydell:resource:91e0b4ffdf6fbf16b4c345660aeb6adbb5ad6785bf4dd0946ae3cf06cdbcf881:10.1 -->
- [x] 10.1 <a id="task-10-1"></a>Согласовать схему, шаблоны, установку и документацию с навыками ранних проверок. Провести пример от требования до плана QA и задачи с TDD. Проверить старый и новый проекты, повторную установку без дублирования правил и сохранение прежнего режима. При замене контекста учесть вытесненные правила. Проверки — eval_ambiguous_rule, eval_architecture_control, eval_critical_coverage, eval_diff_expansion, eval_tdd_retest, test_legacy_read. Areas: [openspec/schemas/spydell, openspec/config.example.yaml, openspec/superseded.yaml, docs/spydell-openspec-setup.md, install.py]. Execution: strong/high; Parallel: 8.2; Basis: стык шаблонов и установщика. [profiles: user, system, contract] [required-skills.verify: spydell-spec-review] Depends on 2.1, 2.2, 2.3, 2.4, 5.2.

<!-- spydell:resource:33ac11f474bae67385faee98e870ccf2e674a45206fd2f7a6099ae07a3870e2b:10.2 -->
- [x] 10.2 <a id="task-10-2"></a>Согласовать ведущего, QA, приёмку и ретро с командами и формами отчётов. Сверить прежние решения R7 по proposal и их границы. Проверить на учебном пакете передачу карточки после E2E, отдельное подтверждение человеком, дефект API и превращение находки исследования в регрессию. Обновить маршрутизацию и проверить выбор навыков. Проверки — eval_exploration, test_same_card, test_direct_missing, test_human_required, eval_semantic_mismatch, test_defect_retest, test_release_separation. Areas: [skills/spydell-qa, skills/spydell-verify, skills/spydell-retro, skills/spydell, docs/reader.md, evals/routing.json]. Execution: strong/high; Parallel: 10.1; Basis: общий маршрут на готовых операциях. [profiles: user, system, contract] [required-skills.verify: spydell-qa, spydell-spec-review] Depends on 8.1, 8.3, 9.4, 7.4, 3.4.

<!-- spydell:resource:0398c12537aaf8d0d5a2c8f11ba3964e24b28f214e877a5be7ff90f525dd0053:10.3 -->
- [x] 10.3 <a id="task-10-3"></a>Добавить повторяемое измерение на 100, 1 000 и 10 000 случаях. Сопоставить время этапов, память, объём поручения, обращения к вложениям и провайдерам. Проверить одинаковую выборку CLI и MCP, ноль вызовов модели утилитой и отсутствие чтения чужих деталей. Отметить недетерминированный внешний профиль. Описать методику без выдуманного порога. Проверки — test_offline_parity, test_suite_dedup, test_configured_run, test_report_parity. Areas: [evals/testing-scale, env:scale]. Execution: medium/high; Parallel: 10.1; Basis: отдельная среда измерений. [profiles: system, contract] Depends on 6.2, 7.4, 9.4, 3.4.

#### Task G11 — 11. Integrated Wave Acceptance — strong/high, group F
<a id="задача-g11--11-integrated-wave-acceptance--stronghigh-group-f"></a>

<!-- spydell:resource:e545decd26ebdf00dec4cc2c229f2833b1738cd5abe2b5d82ded06373ae54622:11.1 -->
- [x] 11.1 <a id="task-11-1"></a>На объединённой версии проверить чистую установку, полный unittest, маршрутизацию по AGENTS.md, реальный стык с CI, отказ и повтор на разрешённом стенде. Сверить регрессию пользователя и API. Провести независимое ревью кода и соответствия матрице, исправить замечания, повторить проверки и зафиксировать проверенную ревизию. Проверки — eval_critical_coverage, test_offline_parity, test_configured_run, test_legacy_read, test_browser_steps, eval_semantic_mismatch. Areas: [env:integration, contract:wave]. Execution: strong/high; Parallel: none; Basis: впервые собраны все ветки. [profiles: user, system, contract] [required-skills.verify: spydell-spec-review] Depends on 10.1, 10.2, 10.3.

<!-- spydell:resource:b95758bb9faade45255ea35a9327a9ed3a9a47e2a717c66b33984f690d70a2de:11.2 -->
- [x] 11.2 <a id="task-11-2"></a>Дополнить план QA по фактическому diff и регрессию CLI, MCP, схемы, навыков, перехода и архива. Проверить связь каждого нового случая с ожидаемым исходом, заполнить фактические пути реализации и закрепить актуальную редакцию перед QA. Проверки — eval_diff_expansion, test_legacy_read, test_archive_snapshot, test_direct_cli. Areas: [acceptance/qa-plan.md, acceptance/spec-matrix.md]. Execution: medium/medium; Parallel: none; Basis: единая версия плана после ревью. [profiles: user, system, contract] [required-skills.verify: spydell-qa] Depends on 11.1.

<!-- spydell:resource:3022dae1d83ac11855885f0a5e450fee4d9fd36b5e5340ebbaacbc36ea48872a:11.3 -->
- [x] 11.3 <a id="task-11-3"></a>Пройти Q01–Q04 и добавленные случаи на общей сборке с назначенными исполнителями. Сопоставить независимые проходы человека и агента без подсказок. Записать версию, наблюдения, пробелы, дефекты и ссылки в единственном режиме отчётности текущего пакета. Проверить наличие фактов по каждому случаю. Проверки — eval_ambiguous_rule, test_same_card, test_human_required, test_mixed_outcome. Areas: [env:integration, acceptance/qa-report.md]. Execution: strong/high; Parallel: none; Basis: единый стенд и обязательная оценка человека. [profiles: user, system, contract] [required-skills.verify: spydell-qa] Depends on 11.2.

<!-- spydell:resource:3e71651335934127ac6fc4101f7362701de6b5e5a389bbafca2674e62dbeecf6:11.4 -->
- [x] 11.4 <a id="task-11-4"></a>Повторно независимо проверить код с планом и отчётом QA даже при полном успехе. Находки исправить, повторить затронутые тесты, ревью и прямые прогоны. Проверить закрытие каждой находки по ссылке на актуальную сборку. Проверки — eval_tdd_retest, test_defect_retest, test_direct_missing, eval_negative_control. Areas: [env:integration, contract:wave]. Execution: strong/high; Parallel: none; Basis: проверка реализации после прямых прогонов. [profiles: user, system, contract] [required-skills.verify: spydell-qa] Depends on 11.3.

<!-- spydell:resource:b78d6f4ed69217569147f903e045c6150b3977e8df5e4f09321d5cabf412888c:11.5 -->
- [x] 11.5 <a id="task-11-5"></a>Независимо сверить спецификации, решения, инструкции, документацию и предпосылки следующей волны с проверенной реализацией и QA. Проверить реестр упрощений и условия пересмотра. Сохранить заключение по версиям и расхождениям без подгонки ожиданий под код. Проверки — eval_architecture_control, eval_diff_expansion, test_release_separation, test_report_parity. Areas: [contract:wave]. Execution: strong/high; Parallel: none; Basis: проверка контракта по итоговой версии. [profiles: user, system, contract] [required-skills.verify: spydell-spec-review] Depends on 11.4.

<!-- spydell:resource:2ad07f1ba1bab76488f235bcb3589f196ae6f11d1e083a608a8c5d48b20d7f43:11.6 -->
- [x] 11.6 <a id="task-11-6"></a>Устранить расхождения, повторить затронутые ревью, тесты и QA. Сверить ссылки, версии и итог `check action --action verify` с матрицей, выводом QA и решениями владельца. Зафиксировать итог волны. При пропуске, неподтверждённой проверке или открытой находке оставить приёмку открытой. Проверки — test_variant_gap, test_mixed_outcome, test_defect_retest, test_release_separation, test_report_parity. Areas: [contract:wave, env:integration]. Execution: strong/high; Parallel: none; Basis: общая сверка всех свидетельств. [profiles: user, system, contract] [required-skills.verify: spydell-qa, spydell-spec-review] Depends on 11.5.
