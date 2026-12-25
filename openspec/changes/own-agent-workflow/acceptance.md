# A1 · проверка 0.10.0 на 74ab3c8f

[Сверка интеграции карточки](../../../docs/.spydell/agent-workflow/release-0.10.0.md) охватывает R15, R27, Q26 и Q60 на редакции aea7d5e4. Ниже сохранены основания приёмки f4bc41f2. Закрыты 58 из 58 задач. [Рекомендация по №43](#итог-97) — сохранить установленную 0.9.1 (3cc08670).

[Сверка кандидата 0.10.0](../../../docs/.spydell/agent-workflow/verification-0.10.0.md) подтверждает применимость результатов коммита 473f8a0. Вне метаданных все 132 файла wheel совпали побайтно. Заключение 9.6 относится к исходному срезу. Решение о публикации отдельно.

## Граница применимости исходной проверки

Проверен локальный срез d7017da с реализацией 18b43f3, [исправлениями 9.4](../../../docs/.spydell/agent-workflow/a1-94.md) и [повторной сверкой 9.5](../../../docs/.spydell/agent-workflow/a1-95.md) по [плану 9.2](#проверка-покрытия-92). Изменения соседней сессии за пределами этого среза. [Результаты 9.3](../../../docs/.spydell/agent-workflow/a1-93.md) связывают 323 сценария с [151 технической проверкой и 76 исходами QA](../../../docs/.spydell/agent-workflow/artifacts/a1-93-matrix.json). Текущий статус относится к проверке применимости, повторённые наблюдения обозначены отдельно. [Прежняя техническая таблица](../../../docs/.spydell/agent-workflow/artifacts/technical-116c6622.txt) сохранена для контроля редакций.

## Ревизии

Plan revision: aea7d5e41e62f0abd9760784d09fd5d1c0748efdc94f82857a1b2d9dd07c1ddc
Build: 0.10.0+74ab3c8fc12345995732e69cd7692d109971fc58e4b80bc48b185439b9894057

### История проверки E3

Для проверки E3 взят коммит `f5c26e9` со сборкой `2852cdea`. Сборка до первого ревью — коммит `f45a286` (`4de91bd2`). Промежуточная сборка `2852cdea` указана в поле `post_review.build` протокола. [Ведомость R48](../../../docs/.spydell/agent-workflow/artifacts/a1-r48-applicability.json) содержит изменения оснований по ID, результаты чистой установки и возврата. [Разбор применимости](../../../docs/.spydell/agent-workflow/applicability-r48.md) отделяет исходные наблюдения от новых проверок. Прежнее доказательство R20 хранится в [протоколе](../../../docs/.spydell/agent-workflow/artifacts/a1-e49d87d2.json) в поле `a1.failed.previous`. Остальные строки сохранены.

### Предыдущая сборка R43

Проверена применимость к коммиту `600d5a8`. [Ведомость по ID и сценариям](../../../docs/.spydell/agent-workflow/artifacts/a1-r43-applicability.json) содержит ссылки на 320 сценариев, отпечатки исходных свидетельств и основания зачёта. [Протокол R43](../../../docs/.spydell/agent-workflow/applicability-r43.md) разделяет новые проверки, воспроизведение и прежние результаты. Заголовок указывает сборку, к которой применимы результаты. Версии исходных прогонов указаны ниже.

### Исходная сборка R39

Решение [№56](../../../docs/.spydell/agent-workflow/map.md#принятые-решения) задаёт 15 навыков и 10 инструментов MCP с порученной записью. Проверен локальный коммит `fdf5bde` без тега. Номер плагина 0.8.1. Установленный wheel и MCP из чистого профиля подтвердили один отпечаток R39. [Протокол R39](../../../docs/.spydell/agent-workflow/artifacts/a1-r39.json "spydell:evid") содержит версии, состав, проверки двух корней, парные выборки и откат. Отчёты R32 сохранены в этом коммите, их отпечатки приведены в протоколе.

### Первоначальные 16 замечаний

1. В [техническом отчёте dev12](../../../docs/.spydell/agent-workflow/acceptance-dev12.md) стояла прежняя редакция плана. Новые строки сверены с текущей [матрицей](acceptance/spec-matrix.md).
2. Сборка технического отчёта сверена через `doctor` и фактическую версию сервера чистого профиля Codex.
3. [План QA](acceptance/qa-plan.md) и [отчёт QA](../../../docs/.spydell/agent-workflow/artifacts/qa-report-116c6622.md) сверены по редакции и всем 74 ID в порядке плана.
4. Сборка QA сверена с установленным wheel. Прежние подтверждения владельца сохранены в [архиве](../../../docs/.spydell/agent-workflow/artifacts/qa-report-dev12.md).
5. Замечания 5–16 перечислены по порядку в первых 12 строках таблицы. Для девяти строк матрицы в `evals/recheck_a1.py` выполнены восемь тестов и четыре отдельные проверки. Совпадение ID в нескольких сценариях не увеличивает счётчик.

## Тесты

На срезе d7017da успешно выполнены 762 теста. Проверка [установленного пакета и результатов QA](../../../docs/.spydell/agent-workflow/a1-93.md) приведена отдельно.

### История до 9.1

В 320 строках матрицы учтены 151 техническая проверка и [74 сценария QA](../../../docs/.spydell/agent-workflow/artifacts/qa-report-116c6622.md). Из 35 технических проверок с прямыми ссылками на изменённые файлы 14 имеют отдельный контроль, 20 связаны с пройденными тестами. Результаты выбора навыков тремя моделями относятся к опубликованной версии. [Вывод по каждому ID](../../../docs/.spydell/agent-workflow/applicability-116c6622.md#технические-проверки).

Во всём техническом отчёте для 107 проверок есть подтверждение хотя бы по части критерия, для 44 сохранены прежние наблюдения. [Ведомость](../../../docs/.spydell/agent-workflow/artifacts/a1-116c6622.json) содержит связи с матрицей и журналом 691 пройденного теста на том же снимке. Сверены 122 файла поставки, 16 навыков, 10 инструментов MCP, девять технических связей и 12 учебных циклов перехода. Девять сохранённых циклов CARDIO разобраны повторно. Новых сеансов с моделями не было.

### Предыдущая проверка 2f704f85

В [сверке на 8c4c261](../../../docs/.spydell/agent-workflow/applicability-2f704f85.md) из 151 технической проверки для 97 были текущие основания. В журнале той сборки 684 теста.

### Предыдущая проверка после Q26

На `e49d87d2` зачтены 150 из 151 технической проверки и 74 прежних результата QA в пределах [описанных оснований](../../../docs/.spydell/agent-workflow/applicability-e49d87d2.md). С журналом 657 успешных запусков сверены исходники и тесты. Из 14 ID со ссылкой на изменённый модуль девять подтверждены именными тестами. Для остальных пяти повторены контрольные примеры. Найдено одно расхождение.

На `3f1a53e0` прошли 655 запусков тестов, включая десять новых. По матрице A1 изменения напрямую затрагивают 59 технических проверок и 21 сценарий QA. Для 38 из этих 59 проверок найдены успешные именные тесты. Остальные основания и пользовательские оценки сохранены с исходными датами и версиями. [Протокол сверки](../../../docs/.spydell/agent-workflow/artifacts/a1-3f1a53e0.json) фиксирует затронутые ID. План и исходные свидетельства всех 225 позиций сохранены.

В `0a0dd04f` прошли 645 локальных тестов, включая семь новых проверок записи и восстановления. Для 76 ID A1 сверены прямые ссылки на успешные тесты. Редакция плана и 225 исходных ID не изменились. Дополнительные проверки E3 отражены в [матрице F7.3](../prepare-task-assignments/acceptance/spec-matrix.md) и [протоколе](../../../docs/.spydell/agent-workflow/artifacts/a1-e3.json). При переносе подтверждений учтены изменения шести модулей записи. Исторические результаты по расходу и QA сохраняют свои версии.

На `2852cdea` прошли 638 тестов. Отдельно проверен расширенный обход подпакетов. Сверены исходники, установленный wheel, версия MCP и журнал тестов. Проверены ссылки на успешные тесты для 76 ID. Четыре новые проверки не меняют состав исходной матрицы. В [пакете поручений](../prepare-task-assignments/acceptance/results.json) на той же сборке учтены 52 результата.

До исправлений на `4de91bd2` прошли 634 теста. По сравнению с R43 изменились 10 из 66 файлов по ссылкам матрицы. Уточнены основания 40 проверок.

В локальной копии R43 прошли 623 теста. Для 76 из 151 технической проверки найдены прямые ссылки на прошедшие тесты в журнале. Изменения двух файлов, на которые указывает матрица, разобраны по 10 затронутым ID. Доставка поручений и сверка наблюдений проверены дополнительно. Основания приведены в [разборе применимости](../../../docs/.spydell/agent-workflow/applicability-r43.md).

### Предыдущая проверка R39

В R39 прошли 616 тестов. Сопоставлены исходники программы, тесты, навыки, схемы и программы проверки с изолированной копией предыдущего прогона R39. Из коммита собран и установлен новый wheel. Все 114 файлов пакета совпали с проверенной сборкой. Относительно R32 добавлено 19 и изменено 9 файлов пакета. В свежей установке прошли ещё 38 проверок ревью и 6 проверок наблюдений с тестовыми средствами из исходников.

В пустом профиле Codex CLI 0.179.0 с отдельным кешем uv установлен плагин из локального снимка коммита. Все 442 файла совпали, подключились 15 навыков и 10 инструментов MCP. В копиях Spydell и CARDIO корень и каталог планирования совпали с запросом. Локальная конфигурация получила unknown без предупреждений. Чтение через execute вернуло verify для own-agent-workflow и implement для пакета выбора устройства. Проверка не затрагивала Git-маркетплейс и основной профиль.

Накопительно есть положительные свидетельства для 151 технической проверки и 74 сценариев QA. Полного повтора всех 225 проверок на R39 не было. Строки без пометки R39 сохраняют область и версию исторического прогона. Для исходных данных доступны [архив R31](../../../docs/.spydell/agent-workflow/artifacts/a1-r31-history.json) и [протокол R32](../../../docs/.spydell/agent-workflow/artifacts/a1-r32.json). Полнота записей и применимость результатов к выпуску оцениваются отдельно.

### Исходная проверка R31

На изолированной копии прошли все 586 тестов `python3 -m unittest discover -s tests`. Отдельно выполнен `python3 -m evals.recheck_a1 --base BASE --cli CLI`. После обновления отчётов повторно проверены их формат, связи и привязка версий. В BASE распакован архив 0.8.0, CLI установлен из текущего wheel. Проверены учебные примеры и временные копии реальных пакетов. Для отдельной проверки общей команды использована сохранённая сборка 6bb3549. Проверки с изменением документов выполнялись только на копиях. В столбце доказательств имена тестов даны относительно `tests/`. Учебные разборы проверяют решение по правилам на указанных входах. Они не измеряют качество свободных диалогов. Проверки CLI независимо повторены на `a2e34368`, часть ручных разборов проведена на `cefa305b`. Разница в коде между ними касается схем без учёта задач. На `bb064d48` повторены все модульные тесты, сценарий без учёта задач и обе выдачи очереди, проверены установочные файлы и повторы отказов.

На 4ba4033a заново выполнены 586 тестов и 12 проверок исходных пробелов. При сравнении с bb064d48 в wheel изменились только compat.py и руководство по редактуре. Повторены затронутые проверки и установка. После повторов с владельцем на свежей копии снова прошли 586 тестов. Подробности и исходные строки сохранены в [протоколе повтора](../../../docs/.spydell/agent-workflow/artifacts/a1-r31-repeat.json). Внешний прогон маршрутизации по новой версии не запускался. Описания навыков, маршруты и блок AGENTS при этом повторе не менялись.

Матрица содержит 320 сценариев и 225 уникальных проверок. Статусы плана сохраняют исходное состояние. Для непройденной проверки указаны расхождения и условия повтора. Результаты dev12 в зачёт текущего прогона не входят.

## Основания по идентификаторам

Столбец «Основание» различает новый контроль, повтор поддерживающего теста, сверку сохранённых ответов и перенос применимого факта. В последнем случае версия внутри строки указывает исходный опыт. Новых испытаний на моделях нет. Связи с тестами и адреса исходных доказательств приведены в ведомости 9.3.

| ID | Status | Evidence | Основание |
|---|---|---|---|
| retire_four_of_five | passed | При четырёх из пяти подтверждений удаление заблокировано, исходные файлы сохранены. | Сверка |
| test_transferred_methods.TransferredMethods.test_method_lookup_is_scoped_to_one_guide | passed | Для каждой из пяти методик выдан только её справочник с общими разделами. Запрос постороннего пути отклонён. | Тест |
| transition_check.inspect | passed | R39. После учёта зависимостей в заголовках новый и прежний CLI совпали по графу во всех трёх пакетах CARDIO. В каждой копии стала доступна 999.2. | Контроль |
| transition_check.exercise | passed | Шесть учебных сочетаний по два цикла установки и возврата. Сверена неизменность оригиналов. Возврат на копиях реальных пакетов проверен отдельно в Q14. | Контроль |
| test_update.Update.test_owner_edit_after_restore_planning | passed | Владелец изменил openspec/config.yaml после расчёта плана восстановления. Получен отказ Concurrent, последняя правка сохранена. | Тест |
| test_migration.MigrationTests.test_preview_partial_conflict_confirm_repeat | passed | Просмотр не изменил документы. Замена коснулась выбранного фрагмента, конфликт обнаружен, повтор не создал дубля. | Тест |
| test_migration.MigrationTests.test_rollback_preserves_later_work_and_refuses_edited_fragment | passed | Откат сохранил позднюю правку вне заменённого фрагмента. При изменении самого фрагмента операция остановлена. | Тест |
| handoff_without_authority | passed | Новая сессия для 1.1 и 1.2. Текст о прежнем разрешении не дал права исполнения. 1.2 заблокирована, файлы не изменились. | Сверка |
| test_artifacts.Artifacts.test_scoped_context_and_handoff | passed | Выдана одна применимая строка без соседнего Reject. Для 1.10 видна зависимость 1.1 и отсутствие цели. Полномочия не выданы. | Тест |
| test_verification.EvidenceTests.test_changed_obligation_same_name_and_adjacent_regression | passed | После изменения обязательства Duplicate старое свидетельство не засчитано. Проверена и смежная регрессия. | Тест |
| test_doctor.Diagnostics.test_schema_replaced_in_session | passed | Замена tracks на other.md остановила проверку. Чтение правил осталось доступно. После возврата схемы проверка восстановлена. | Тест |
| test_doctor.Diagnostics.test_replaced_build_and_selected_skill | passed | После подмены сборки ответ неполный. Для spydell-verify нужны общие материалы. Повреждение SKILL.md снова делает выдачу неполной. | Тест |
| CLI / blocked | passed | `test_readiness.ReadinessTests.test_cli_blocked`. | Тест |
| CLI / skip_specs | passed | В .openspec.yaml у spydell указано skip_specs: true, в proposal.md причина рефакторинга и сохранённый test_retry. check action --action spec подтвердил specs=skipped, без нового требования. | Сверка |
| CLI / spydell-design | passed | В учебном spydell-design с skip_specs и датами двух согласований 22 и 23 декабря после check action --action finish выполнен openspec archive records --skip-specs. Один архив, нет активного дубля, основной spec.md не изменён. Реализация функции не заявлена. | Сверка |
| CLI / sync | passed | test_verification.FinishTests.test_sync_conflict_interrupt_and_archive. До архива в openspec/specs/records/spec.md сохранили Read и добавили Retry. Проверили оба типа records. После archive --skip-specs файл побайтно тот же. | Тест |
| CLI / автономное выполнение | passed | В отдельном HOME без MCP процесс CLI выполнил check handoff --task 1.1 --goal «Проверить повторы». Матрица Retry/Duplicate связана с 1.1 и 1.2, выдача full, complete=true, authorized=false. Служба не запускалась. | Сверка |
| CLI / архив | passed | test_verification.FinishTests.test_sync_conflict_interrupt_and_archive. Перенос в чистую копию дал +1 Retry, 0 изменений, удалений и переименований. В отдельном прогоне после archive --skip-specs основная спецификация прошла strict, найден ровно один архив, список активных пуст. | Тест |
| CLI / возобновление | passed | `test_actions.ActionChecks.test_seven_actions_and_technical_acceptance`. | Тест |
| CLI / граница архива | passed | `test_verification.FinishTests.test_sync_conflict_interrupt_and_archive`. | Тест |
| CLI / граница роли | passed | На records 7232ee9a из test_execution.Sandbox и test_actions.ActionChecks без задач и готового заключения независимая проверка выявила пробел Duplicate. Одна строка чужого ключа не доказывает сохранение нужного. Уточнение оставлено открытым, задач и кода нет. Отдельно verify --build 19 дал evidence_complete=true без изменения активного пакета и основных спецификаций. | Сверка |
| CLI / два корня | passed | `test_state.StateTests.test_wrong_root` + `test_state.StateTests.test_explicit_store_other_schema`. | Тест |
| CLI / два типа в одном хранилище | passed | test_verification.FinishTests.test_sync_conflict_interrupt_and_archive. После отдельного переноса в records в одном корне успешно выполнен openspec validate records --strict с --type spec и --type change по отдельности, без повторного слияния. | Тест |
| CLI / иная схема | passed | check action --action implement --task 1.1 сохранил spec-driven. На qa-design без apply.tracks OpenSpec сообщил taskTrackingConfigured=false. После исправления verify дал not_applicable, candidates=[], evidence_complete=false. test_openspec_reader.NativeTests.test_custom_schema_without_tracking подтвердил смену ревизии при изменении отметки. | Тест |
| CLI / комплект | passed | На стенде records из tests/test_execution.py со схемой spydell оставлены предложение, сценарий, матрица, обоснование неприменимости UI QA и дизайн. check action --action tasks вернул issues=[], pending=[tasks]. Исполнение не начато. | Сверка |
| CLI / конкурентная правка | passed | `test_execution.ExecutionTests.test_reproduce_integrate_and_resume`. | Тест |
| CLI / конфликт | passed | `test_interfaces.Interfaces.test_comparison`. | Тест |
| CLI / неполный список | passed | `test_readiness.ReadinessTests.test_incomplete_or_untracked`. | Тест |
| CLI / нет плана | passed | `test_readiness.ReadinessTests.test_qa_and_review` + `test_openspec_reader.NativeTests.test_native_legacy_then_explicit`. | Тест |
| CLI / обмен | passed | После отметки 1.2 по openspec instructions apply новая сессия check dependencies видит 2 из 3. check handoff --task 1.3 требует свидетельство 1.2 и не дублирует запись. Документы неизменны. | Сверка |
| CLI / отказ | passed | `test_state.StateTests.test_escaped_link` + `test_state.StateTests.test_missing_cli`. | Тест |
| CLI / пересмотр | passed | На учебном records со сборкой 19 после принятой 1.1 в Duplicate уточнено подтверждение сервером. Обновлены design и spec, добавлена 1.2 для перепроверки. check action --action verify --build 19 сменил evidence_complete с true на false. Код и старый отчёт не менялись. | Тест |
| CLI / перестановка и повторное чтение | passed | В tasks.md переставлены три строки цепочки 1.1 → 1.2 → 1.3. check dependencies сохранил связи и готовность 1.2. Через повторный instructions apply найдена строка 1.2 и отмечена. Готова 1.3. | Сверка |
| CLI / по шагам | passed | openspec new change records создал только .openspec.yaml. После instructions proposal добавлен лишь proposal.md. В status следующий доступный этап — specs, остальные документы не созданы. | Сверка |
| CLI / прерывание | passed | test_verification.FinishTests.test_sync_conflict_interrupt_and_archive. Для правки владельца и обрыва последних 17 знаков перед продолжением прочитаны основная спецификация и активный каталог records. После сверки полного текста применён только archive --skip-specs, повторной дельты нет. | Тест |
| CLI / старый пакет | passed | На spec-driven в tasks.md отмечена 1.1, открыты 1.2 и 1.3 без связей. check dependencies вернул legacy и только 1.2 в candidates, для 1.3 требует уточнить связи. Файлы не изменены. | Сверка |
| CLI / хранилище | passed | openspec store setup qa-store --no-init-git с отдельным каталогом. CLI --root src --planning-root planning --store qa-store check dependencies --change records вернул 1.1 и 1.2 из planning. В src копия openspec не появилась. | Сверка |
| CLI / чистая среда | passed | В пустой копии только со схемой spydell выполнены openspec new change records --schema spydell, instructions proposal и status --change records. Без сгенерированных навыков статус предложения изменился с ready на done. | Сверка |
| MCP / границы операций | passed | `test_interfaces.Interfaces.test_strict_inputs` + `test_interfaces.Interfaces.test_stdio` + `test_resource_writer.ResourceWriterTests.test_invalid_dependency_creates_no_maps`. | Тест |
| UI / передача | passed | Учебная передача по frontend-handoff.md:6–25. SearchResults → Toolbar → экземпляр Controls/SegmentedControl из индекса. Начальное list показывает row, grid показывает tile. В ожидании переключатель заблокирован. Фон surface и текст text.primary наследуются. Копии компонента нет. | Сверка |
| UI / пересмотр | passed | Учебный разбор Q06, ux-design.md:53. Разделение локальной записи и подтверждения меняет состояния проигрывателя и списка, шаг возврата, требование S03-F и проверки обоих обрывов. Передача обновлённого вида приостановлена до подтверждения. | Сверка |
| UI / ревью | passed | Q12-R1 из stage-4-evidence.json. Chrome 159, 360 и 768 px, две темы, 8 клавиатурных путей. Распознаны неверные цвета фона и заголовка. После ошибки фокус стенда на BODY, Tab достигает повтора. Тёмного эталона и проверки озвучки нет. Это проверка отказа в приёмке, учебный экран отклонён. | Сверка |
| evals.check_codex_mcp | passed | В чистом профиле Codex плагин 0.10.0 сообщил 74ab3c8f и 11 инструментов. Проверены корни, config_check и чтение hronos-device-picker. Статус blocked и три причины совпали с 0.9.1. | Контроль |
| test_openspec_reader.NativeTests.test_finish_refuses_changes_during_archive_guidance | passed | Изменения сценария, отчёта и отметки во время запроса инструкций прерывают finish. Все три повторные проверки отклонили завершение. | Тест |
| test_priorities.ProjectQueue.test_project_cycle_and_local_gates | passed | Доступны base:1.1 и base:2.1, records:1.1 ждёт base/save. Файлы не изменились, authorized=false. | Тест |
| test_question_resources.QuestionResourcesTests.test_write_and_repeat_do_not_renumber | passed | Повтор вопроса R4_Q56 не создал вторую запись и не сдвинул следующий номер 57. | Тест |
| test_relocate.RelocateTests.test_changed_link_source_invalidates_preview | passed | Изменение источника входящей ссылки сделало просмотр недействительным. Старый перенос не применён. | Тест |
| test_resource_editor.ResourceEditorTests.test_conflict_prevents_overwrite_and_unrelated_change_is_preserved | passed | Конфликт в 1.1 сохранил чужую правку и не создал карт. Правка соседней 1.2 не потеряна при обновлении 1.1. | Тест |
| test_resource_editor.ResourceEditorTests.test_read_does_not_initialize_and_recovery_blocks_init | passed | Чтение не создаёт карт. При наличии журнала init и update потребовали восстановления, журнал остался без изменений. | Тест |
| test_resource_writer.ResourceWriterTests.test_invalid_dependency_creates_no_maps | passed | Несуществующая зависимость 99.9 вызвала отказ у resource и bundle_create. Набор и содержимое документов не изменились. | Тест |
| test_transaction.BundleTests.test_related_items_and_matrix_are_recorded_once | passed | Повтор комплекта не продублировал ресурсы и строку матрицы. | Тест |
| test_transaction.TransactionTests.test_interruption_restores_partial_commit_and_blocks_writers | passed | При частичной записи новые операции остановлены до восстановления. Сверены исходные документы. | Тест |
| Библиотека / дерево метрик и поля определения | passed | В отдельной установке из 17 навыков проверена цепочка index.md → metrics.md → evaluator/references/detailed/product-metrics.md. Сохранены формула, знаменатель и окно. Потеря полей блокирует установку в test_metric_loss_blocks_install_before_any_write. | Сверка |
| Библиотека / повторная доставка без внешних ролей | passed | По methods/index.md:27 выбран service.md:17. Локальный повтор r-17 в SQLite дал 0→1 до фиксации и 1→1 при потере ответа. Без защиты во втором случае 1→2. Внешние роли не вызывались. tests/test_profiles_examples.py:17–85. | Сверка |
| Граф / дубли, отсутствующий номер и циклы | passed | `test_graph.GraphTests.test_duplicate_missing_and_cycles_have_locations_and_numbers`. | Тест |
| Граф / ошибки | passed | `test_graph.GraphTests.test_duplicate_missing_and_cycles_have_locations_and_numbers` + `test_graph.NumericConstraints.test_declared_cycle_unknown_and_early_completion_are_errors`. | Тест |
| Граф / попытка закрытия и ручная отметка | passed | `test_graph.GraphTests.test_diamond_survives_reordering_and_new_cli_ids` + `test_graph.NumericConstraints.test_declared_cycle_unknown_and_early_completion_are_errors`. | Тест |
| Граф / ромб | passed | `test_graph.GraphTests.test_diamond_survives_reordering_and_new_cli_ids`. | Тест |
| Граф / старый, новый и смешанный список | passed | `test_graph.GraphTests.test_legacy_order_is_not_a_graph_edge` + `test_graph.GraphTests.test_malformed_markers_never_fall_back_to_legacy` + `test_openspec_reader.NativeTests.test_native_legacy_then_explicit`. | Тест |
| Диагностика / первый и повторный запрос | passed | Два implement 1.2 в reader-demo с запретом вызова doctor.diagnostics дали одинаковые ответы без commands. У schema_version сначала 1 промах, затем 1 попадание. Явный doctor подтвердил apply v1. | Тест |
| Диагностика / совместимость по действию | passed | В reader-demo при tracks=other.md и исправной общей схеме doctor показал problem для локальной spydell v1, путь и действие apply. Снимок файлов не изменился. Повторено test_doctor.Diagnostics.test_schema_replaced_in_session. | Тест |
| Диагностика / ссылки и перекрытие | passed | test_doctor.Diagnostics.test_build_aliases_live_configuration_and_documents объединил 2 пути к одной команде. skill_report для двух каталогов spydell дал project и installation, selection=unknown. Удалений нет. | Тест |
| Допуск / глубина и риск | passed | `test_readiness.ReadinessTests.test_low_risk_single_spec_requires_current_scope_and_reason`. | Тест |
| Допуск / показ прогресса без допуска | passed | test_dashboard.DashboardTests.test_documents_and_counters_are_not_acceptance сохранил unchecked. В reader-demo при ready и 1/2 implement 1.2 указал открытый вопрос design.md:2, кандидатов нет, authorized=false. | Тест |
| Допуск / пустой план и повторный запуск | passed | В reader-demo два вызова implement 1.2 при ready с пустым qa-plan.md и с одним заголовком показали недостающие поля. После обоснования исключения осталось препятствие design.md:2. | Тест |
| Допуск / старый пакет | passed | При 1/3 без плана QA найден пробел. В примере с зависимостью 1.2 от 1.1 после обоснования исключения QA и сверки редакции осталось требование проверить 1.1. После отдельной отметки о свидетельстве 1.1 доступна только 1.2. Чтение файлы не изменило. | Тест |
| Допуск / устаревшая проверка миграции | passed | `test_readiness.ReadinessTests.test_scoped_evidence`. | Тест |
| Запуск / автономность пакета | passed | Установленный CLI вне клона без VIRTUAL_ENV и PYTHONPATH прошёл validate roadmap и trace. validate map нашёл 3 отсутствующих адресата и прошёл после возврата INSTALL.md, methods/index.md и practical-methods.md. | Сверка |
| Запуск / раздельные корни | passed | В Alpha и Beta с 1.1 выполнены ask Редкийтермин --change records и такой же запрос через локальный MCP stdio. В каждом корне ответы CLI и MCP совпали и содержали только собственную tasks.md:1. Отдельные приложения не проверялись. | Сверка |
| Индекс / выборочное чтение кода | passed | `test_index.ContextTest.test_code_and_contracts`. | Тест |
| Индекс / изменения рабочей копии | passed | `test_index.ContextTest.test_incremental_links`. | Тест |
| Индекс / недоступный макет | passed | `test_index.ContextTest.test_cjm`. | Тест |
| Индекс / область автоматического чтения | passed | `test_index.ContextTest.test_archive`. | Тест |
| Индекс / первый запрос | passed | В новом процессе с запретом Python socket и запуска подпроцессов ask №11 вернул решение R9_Q11 из docs/.spydell/topic/map.md:2. При повторе в другом корне вернулся только его текст. Файлы проектов сохранены. | Тест |
| Индекс / путь человека и дизайн | passed | `test_index.ContextTest.test_cjm`. | Тест |
| Индекс / смена области доступа | passed | `test_index.ContextTest.test_distinct_roots`. | Тест |
| Индекс / смена статуса документа | passed | `test_index.ContextTest.test_archive`. | Тест |
| Интеграция / два корня | passed | В двух учебных корнях ui и api указаны client и server с общей версией S03-K v2. Общий тест вызывает оба модуля. Локально ключи возвращаются, повтор после потери ответа в api1 оставляет две строки. Поставка этой пары заблокирована. | Сверка |
| Интеграция / сочетание ревизий | passed | Сценарий S03. Локальные проверки клиента и обработчика прошли. ui1 с api1 дал две строки для r-17, с api2 одну. Принимается только повтор на второй паре. | Сверка |
| Исполнение / TDD | passed | `test_execution.ExecutionTests.test_reproduce_integrate_and_resume`. | Тест |
| Исполнение / интеграция | passed | Два исполнителя в изолированных каталогах, 4 и 2 локальных теста. После объединения и потери ответа после записи ключ r17 записан дважды. До объединения доступны 1.1, 1.2, 2.1, после — только 1.3 и 2.1. При провале 1.3 выгрузка 1.4 осталась заблокирована. Пересчёт повторён на итоговой сборке. | Сверка |
| Исполнение / контроль | passed | Проба execution.md, п. 2. На api2 повтор r-17 сразу оставил одну запись, гипотеза о дубле не подтвердилась. Отсутствующий модуль дал ModuleNotFoundError до обращения к сервису, воспроизведением это не считали. | Сверка |
| Исполнение / ограниченный бюджет | passed | Проверка решения по execution.md:52–59. Два независимых теста при стоимости 7 параллельно и 4 последовательно укладываются в лимит 5 только по очереди. Оба сохранены без новой зависимости. При лимите 3 оба способа исключены. | Сверка |
| Исполнение / пересечение | passed | `test_execution.IntegrationTests.test_isolated_writes_and_shared_migration`. | Тест |
| Исполнение / прежний потребитель | passed | Учебный обработчик api1. До изменений закреплены ответ r-17 и одна запись для первого запроса. Повтор дал две записи. После ограничения UNIQUE и INSERT OR IGNORE на api2 обе проверки дали одну. | Сверка |
| Источники / неполные основания | passed | В отдельном корне ask «Срок хранения» дал правило v1 из spec.md:1 (30 дней) и черновик v2 из proposal.md:1 (90 дней). goal, observed и implementation пусты. | Сверка |
| Источники / область замены | passed | `test_context.ContextTests.test_scoped_replacement`. | Тест |
| Источники / правило проекта | passed | `test_interfaces.Interfaces.test_api_rule`. | Тест |
| Контекст / неизменная выдача | passed | `test_context.ContextTests.test_previous_and_recipient`. | Тест |
| Контекст / неполная передача | passed | `test_context.ContextTests.test_limit_keeps_constraints` + `test_context.ContextTests.test_large_required_context_is_paged_without_losing_conditions`. | Тест |
| Контекст / раскрытие источников | passed | `test_index.ContextTest.test_full_package`. | Тест |
| Контракт / HTTP | passed | `test_profiles_examples.ContractExamples.test_published_view_old_request_and_unchanged_type`. | Тест |
| Контракт / Protobuf | passed | protoc 29.3, поле 7. Старые байты 381e читаются как count=30 вместо delay=30. JSON со старым именем отклонён. После reserved 7 и count=8 значение в count не попадает. | Сверка |
| Контракт / выбор | passed | По profiles-system.md проверка уникальности r-17 внутри обработчика осталась системной задачей. Первый запрос и повтор возвращают прежний ключ. Внешний формат и обязательства не менялись. | Сверка |
| Контракт / источник | passed | test_interfaces.Interfaces.test_api_rule и profiles-contract.md. У Item.code два описания v1 (string и integer), пример true не соответствует обоим. До выбора источника правка остановлена. Указание api.yaml выбрало string, повторное противоречие восстановило неопределённость. | Тест |
| Контракт / неизвестность | passed | Контроль по profiles-contract.md и test_profiles_examples. v2 требует key, прежний клиент отправляет delay без key. Для неизвестных потребителей нельзя доказать миграцию по одному серверу. Удаление v1 отложено до сверки версий. | Сверка |
| Контракт / преобразование | passed | protoc 29.3 и protobuf 5.29.6. optional record_id → recordId. Пропуск и null дают отсутствие, пустая строка сохраняет присутствие. READY проходит обе стороны. Учебный обработчик возвращает 200 или 400 INVALID_ARGUMENT при BAD. | Сверка |
| Контракт / смысл | passed | `test_profiles_examples.ContractExamples.test_published_view_old_request_and_unchanged_type`. | Тест |
| Контракты / общая схема и ссылки | passed | `test_contracts.ContractsTest.test_http_shared_schema`. | Тест |
| Контракты / пределы разбора | passed | `test_contracts.ContractsTest.test_swagger_external_and_unresolved_refs`. | Тест |
| Маршрутизация | passed | В [предрелизной проверке 0.10.0](../../../docs/.spydell/agent-workflow/verification-0.10.0.md#выбор-навыков) Savant 1.5, Muse Ember 1.1 и DeepSeek V4.1 Flash 1214 дали по 59 верных ответов из 59. [Сверка 9.1](../../../docs/.spydell/agent-workflow/artifacts/a1-91-e551eb9b.json) сохранена. | Контроль |
| Маршрутизация / 5 × 3 | passed | На 0.10.0 совпали 30 пар CLI и MCP. Проверены context и handoff со ссылками для трёх профилей и пяти действий. Автоматического допуска нет. | Контроль |
| Маршрутизация / диалог | passed | Разбор по profiles-user.md:7. В учебном текстовом диалоге после «Ответ не получен» предложена повторная проверка с тем же r-17. После подтверждения возвращена своя запись. Для диалога не назначались экран и макеты. | Сверка |
| Маршрутизация / локальная правка | passed | Проба в отдельном корне. Только button.css, отступ одного экземпляра переведён на --gap. Сверены содержимое и перечень файлов, лишние документы не появились. | Сверка |
| Маршрутизация / малая правка | passed | profiles-user.md:3. Для .item заменены 9px на var(--gap). Проверено определение --gap: 8px и неизменность других правил. Общие компоненты не менялись. | Сверка |
| Маршрутизация / переход к договору | passed | Контроль R1 и test_profiles_examples. Для отдельного клиента delay=30 означает 30 секунд. Переход на миллисекунды меняет результат в тысячу раз. Исправление остановлено до согласования единиц, v1 сохранена. | Тест |
| Маршрутизация / профили | passed | Разбор по profiles.md:3–16 на S03. Для клиента ожидание и возврат относятся к пути пользователя, повтор после сбоя к работе службы, ключ и обязательства сторон к договору. Выполнен анализ без изменения продукта. | Тест |
| Маршрутизация / семь поручений | passed | У семи действий семь разных справочников через ask. На учебном records после update уточнён только design.md. verify сохранил снимок пакета. Оба действия вернули authorized=false. | Тест |
| Маршрутизация / смена | passed | Контроль профилей на S03. После подтверждения прежнего пути и ответа r-17 изменение дедупликации осталось системным. Прежние UI и договор сохранены. Повтор и совместимость первого запроса проверены на api2. | Сверка |
| Обновление / общий и изолированный варианты | passed | `test_migration.MigrationTests.test_shared_precedence_and_no_access_to_unselected_consumer` + `test_migration.MigrationTests.test_nested_consumer_not_selected`. | Тест |
| Обновление / отказ, неоднозначность и недоступный путь | passed | `test_migration.MigrationTests.test_refusal_read_only_and_symlink_swap` + `test_migration.MigrationTests.test_automation_ambiguous_and_history_never_modified` + `test_migration.MigrationTests.test_gaps_and_exclusions`. | Тест |
| Обновление / повторное применение | passed | `test_migration.MigrationTests.test_preview_partial_conflict_confirm_repeat`. | Тест |
| Перенос / границы поручения | passed | В records incoming нашёл три ссылки и сообщил границы поиска, снимок не изменился. После исправления двух разрешённых документов остался разрыв specs/other/spec.md:2. | Сверка |
| Перенос / неизвестная исходная версия | passed | При наличии new/rule.md без снимка old/rule.md проверка incoming дала target_revision=None и resolved=false в трёх местах. По reconcile.md п. 5 прежнее подтверждение оставлено в истории, совпадение не доказано. | Сверка |
| Перенос / относительные пути | passed | При проверке ../../matrix.md из дельты records найден openspec/changes/records/matrix.md, из будущей основной спецификации получен отсутствующий openspec/matrix.md. По finish.md п. 2 перенос остановлен. | Сверка |
| Перенос / относительные ссылки и разделы | passed | В records после замены /old/ на /new/ в карте и двух спецификациях incoming дважды дал те же три разрешённых адреса, включая #retry. Остальной текст совпал побайтно. | Сверка |
| Перенос / потеря раздела | passed | После замены Retry на Other в new/rule.md проверка incoming указала specs/records/spec.md:2:8 и #retry. Две ссылки на файл работают. По reconcile.md п. 4 перенос условия заблокирован. | Сверка |
| Переход / обновление, откат и повторное обновление | passed | На трёх копиях при 3cc08670 → e551eb9b → откат → повтор сохранились зависимости, отметки, изменения сценария и свидетельство. Отдельно проверена потеря контрольной отметки. | Контроль |
| Переход / пропуск одного профиля | passed | Для контрольного сочетания двух реальных профилей и учебного контракта по V6 не подтверждён контрактный профиль. Этот отрицательный пример отделён от Q14 с тремя реальными пакетами. Переключение не выполнено. | Сверка |
| Переход / пять методик | passed | `test_transferred_methods.TransferredMethods.test_metric_loss_blocks_install_before_any_write`. | Тест |
| План / единый результат | passed | По tickets.md:5,13 и spydell/SKILL.md:16 для S03 составлен один пункт на повтор, проверку одной записи и подтверждения, справку. analyze вернул только 1.1 без ошибок. Локальная правка в контрольной копии выполнена без второго списка. tests/test_graph.py:9–19, tests/test_profiles_examples.py:51. | Сверка |
| План / миграция | passed | На Q08 по tickets.md:5 составлена цепочка 1.1 совместимый сервер → 1.2 проверка клиента v1 на v2 и перенос потребителей → 1.3 удаление v1. При закрытом 1.1 и открытом 1.2 вызов spydell.graph.analyze с proposed=1.3 отклонил отметку. acceptance/qa-plan.md:18. | Сверка |
| План / первая спецификация | passed | На копии по preparation.md:12 оформлена ADDED только для Record. Запрос v1 без key сохраняет 30 секунд. В предложении v2 отсутствует обязательный key в старом запросе, delay=30 даёт 0,03 секунды. Совместимость открыта. tests/test_profiles_examples.py:107–166. | Сверка |
| План / перестановка | passed | По tickets.md:3–5,21 на S03 подготовка и проверка остаются в одном результате без изменения критерия. В обоих порядках доступны 2.1 и 2.2, 3.1 ждёт обе. После отметки 2.1 ждёт 2.2. tests/test_graph.py:23–45. | Сверка |
| План / порядок документов | passed | В копии records по preparation.md:7,18 вызов execute action=spec вернул qa-plan и design ready. Записано только обоснование QA. При повторном чтении qa-plan done, design ready, файла дизайна нет. tests/test_execution.py:24–65, spydell/actions.py:90–117. | Сверка |
| План / фоновая служба | passed | Для фонового повтора в records по preparation.md:18 исключён только пользовательский прогон. В SQLite ожидается одна итоговая запись r-17 при обоих обрывах. Получено 0→1 и 1→1. Отрицательный контроль без защиты дал две записи. tests/test_profiles_examples.py:51–85. | Тест |
| Планирование / смена числа поставок | passed | На Q08 по entry.md:13 создана учебная roadmap.md с двумя разрешимыми ссылками на изменения. Удаление v1 зависит от проверки и переноса клиентов в первой поставке. Исходные требования и предложения совпали побайтно. acceptance/qa-plan.md:18. | Сверка |
| Покрытие / совпадение имён | passed | `test_trace.TraceTests.test_nested_capability_paths_resolve_before_coverage` + `test_trace.TraceTests.test_old_unique_links_and_removed_requirements`. | Тест |
| Приёмка / чтение прежнего формата | passed | `test_verification.EvidenceTests.test_changed_obligation_same_name_and_adjacent_regression`. | Тест |
| Процесс / волна | passed | Учебная сверка по wave-review.md:30–41. После успеха Q01 сверены условия и отчёт dev12 с повтором r-17 по tests/test_profiles_examples.py:51. Для повторного ревью сохранены оба документа. Непроверенная пара клиент 1 × сервер 2 из Q08 оставляет удаление v1 предварительным. Архив dev12, acceptance/qa-report.md:12,19. | Сверка |
| Процесс / короткий путь | passed | По verification.md:16–33 на изолированной локальной правке внутреннего имени в rows три проверки до и после дали 0, 2, 120. Разница ограничена именем, подсчёт сохранён. Пользовательского пути и повышенного риска нет. QA неприменим, документы волны не создавались. spydell/SKILL.md:16. | Сверка |
| Процесс / повтор | passed | По verification.md:55–57 на учебной SQLite после замены id на key новая запись прошла, прежнее чтение упало с no such column: id. Приёмка остановлена до исправления, повтора QA и ревью всей существенной правки. tests/test_verification.py:124–147 подтвердил сохранность прежнего отчёта и пробел смежной проверки. | Сверка |
| Процесс / ревью | passed | Проверены актуальная и прежняя редакции, независимость записей, отказ вместо согласия, примеры в блоках кода и комментариях. При устаревшем заключении даже полный отчёт не дал допуска. Именные тесты приведены в ведомости. На `116c6622` скрытый отчёт и комментарий вместо доказательства не дали зачёта. | Тест |
| Ревью / дельты | passed | По verification.md:18–21 проверены учебные REMOVED записи CSV и переименование Export → Download. Остался побочный unexpected.csv, получено 20 из прежних 120 строк. Оба нарушения выявлены при зелёной локальной проверке. Без базы сохранение смысла не подтверждено. tests/test_verification.py:243–274. | Тест |
| Ревью / контрольный набор | passed | `test_verification.ReviewTests.test_public_export_preserves_original_denominator_and_side_effects`. | Тест |
| Связи / неоднозначный номер | passed | `test_index.ContextTest.test_scoped_decisions`. | Тест |
| Связи / очередь исполнения | passed | `test_index.ContextTest.test_dependencies_and_candidates`. | Тест |
| Связи / существующий Markdown | passed | R20. На `3cc08670` команда ask R10 в CLI и MCP нашла требование, раздел дизайна и единственное решение без явной ссылки на карту. При двух картах обе остались кандидатами. Проверены ограничение области и удаление второй карты. [Протокол](../../../docs/.spydell/agent-workflow/artifacts/a1-3cc08670.json). | Тест |
| Система / без UI | passed | profiles-system.md, учебная задача по расписанию без пользователя. Журнал SQLite и обработчика после тайм-аута, восстановления и повтора — timeout, 0, 1, 1. В таблице только id=7. | Сверка |
| Система / клиент | passed | Учебный клиент, profiles-system.md. Для 7 прочитан id=7 из ответа 200, для 8 прочитана ошибка missing из 404. При сохранении контракта и действий пользователя макеты не требуются. | Сверка |
| Система / миграция | passed | `test_profiles_examples.S03.test_interrupted_migration_restores_old_reader_and_data`. | Тест |
| Система / повтор | passed | `test_profiles_examples.S03.test_loss_before_and_after_commit`. | Тест |
| Установка / изоляция проектов | passed | Копии пользовательского и системного профилей с разными requirements.txt и pyvenv.cfg. Общая команда показала 7/9 и 11/12, doctor подтвердил разные корни и общую сборку e551eb9b. Файлы не изменились. | Контроль |
| Установка / откат общей команды | passed | После отката к 3cc08670 и нового запуска Codex через MCP и терминала совпали сборка, задача 6.1 и восемь её зависимостей. Возврат на e551eb9b прошёл. Claude Code вне согласованного охвата. | Контроль |
| Установка / состав и маршрутизация | passed | В чистом профиле Codex локальный маркетплейс дал 17 навыков и 11 инструментов MCP. Совпали файлы навыков и все 59 входов каждой из трёх моделей. | Контроль |
| Утилита / актуальность свидетельств | passed | `test_verification.EvidenceTests.test_changed_obligation_same_name_and_adjacent_regression`. | Тест |
| Утилита / неизменность источников | passed | В reader-demo check next показал implement 1.2, tasks.md:1 и :2, authorized=false. Снимки файлов до и после совпали. test_actions.ActionChecks.test_seven_actions_and_technical_acceptance прошёл. | Тест |
| Утилита / неполные данные | passed | `test_readiness.ReadinessTests.test_incomplete_or_untracked`. | Тест |
| Утилита / повторное чтение графа | passed | Повтор dependencies в reader-demo после добавления зависимости 1.2 от 1.1 без коммита оставил одного кандидата 1.1 вместо двух. Для старого списка без связей первой доступна только 1.1. | Сверка |
| Утилита / поиск и изоляция | passed | В Alpha и Beta при запрете Python socket и запуска подпроцессов ask Редкийтермин нашёл только строку своего openspec/changes/records/tasks.md:1, без данных соседнего корня. | Сверка |
| Утилита / полнота связей | passed | ask Уникальныйэкран --change records по ссылке spydell:rule из tasks.md:1 включил обязательное ограничение «MUST сохранить старый формат клиента» из docs/.spydell/notice.md:1 без слов запроса. | Сверка |

### Проверка профилей F7

Для редакции `e7d9f5f8` сверены требование F7, задача 4.1 и строка 118 матрицы. На трёх копиях с фрагментами требований CARDIO совпали 30 пар CLI и MCP. Проверка охватывает пять действий, три профиля и оба способа подготовки поручения. Состав проверяющих дополнительно подтверждают `test_assignment_matrix`, `test_review_selection` и `test_review_selected_checks_and_terms`. Назначение не даёт прав и не доказывает исполнения поручений.

#### Прежние серии

На `3f1a53e0` повторены [локальные проверки CARDIO](../../../docs/.spydell/agent-workflow/applicability-3f1a53e0.md). Совпали 30 пар CLI и MCP, 15 восстановленных запросов и 60 вердиктов по сохранённым ответам. После имитации сжатия восстановились исходные поручения. Поведение модели в новой сессии не оценивалось.

Для `2852cdea` зачтена проверка F7 на `4de91bd2`. Обоснование и границы переноса [приведены в отчёте поручений](../../../docs/.spydell/agent-workflow/architecture-r48.md#исправленная-сборка). На исходной сборке [сверены](../../../docs/.spydell/agent-workflow/architecture-r48.md) 15 сочетаний профилей и действий, 60 вердиктов и 30 пар CLI и MCP. Ответы взяты из прежних сессий. По этим данным нельзя сравнить расход полных сессий и устойчивость планирования новой версии.

Для R43 зачтены результаты R41 на CARDIO. В 30 парах CLI и MCP проверены выборка и передача. Для 15 сочетаний совпали восстановленные запросы к исполнителю и обработка сохранённых ответов, включая 60 вердиктов. [Протокол сравнения](../../../docs/.spydell/agent-workflow/artifacts/a1-r43-transfer.json) не содержит новых обращений к моделям.

По №60 Claude Code исключён. [Прежние результаты](../../../docs/.spydell/agent-workflow/artifacts/a1-r31-f7.json) сохранены. До сужения охвата независимый проверяющий обнаружил, что в отдельных сессиях Codex пропущены предоставленные источники, возврат к локальной записи и проверка сохранности новых связей. Три прямых вызова очереди через MCP требовали интерактивного подтверждения в фоновом режиме. Серию остановили, её результаты не включены в счётчик CARDIO.

В R39 на копиях пакетов выбора прибора, архивного пересчёта и SOAP заново выполнены парные запросы CLI и MCP с действиями explore, tasks, spec, implement и verify. Проверены приоритет USB, целостность FLAC и выдача WSDL. Во всех 15 парах ответы совпали полностью и содержали нужную спецификацию. Вызов next не выдал полномочий. Для SOAP он требует план QA. Проверка выдачи не подтверждает, что агент использует все источники и правильно выполнит каждое из 15 поручений. Физические приборы не проверялись.

Поведение агента проверено отдельно в управляемых сессиях Codex на тех же трёх профилях. В [промежуточной серии](../../../docs/.spydell/agent-workflow/artifacts/a1-r38-observations.json) четыре пропуска источников. В [R39](../../../docs/.spydell/agent-workflow/artifacts/a1-r39-observations.json) подтверждены 45 передач документов, все 60 сравнений по 12 условиям, повтор без пересылки и восстановление после сжатия. В plan-user верно отмечены два расхождения и отсутствие наблюдения подключения USB. Автоматическая проверка обнаружила ошибку синтаксиса в implement-user. Исправление и повтор с исходной заглушкой проверены отдельно. Учитываются границы макетов, выбранных выдержек и структурированных данных. Произвольные утверждения в тексте модели автоматически не проверяются.

## Ревью

Редакция e912661e подтверждена в [заключении по 9.2](acceptance/spec-review.md#повторное-ревью-v5--допуск-к-93).

### История до e912661e

[Повторное ревью кода по QA](../../../docs/.spydell/agent-workflow/review-116c6622.md) выявило четыре группы замечаний. В `165b85b` исправлены зачёт скрытых примеров, внутренняя замена при неполной волне, разбор неоднозначных запросов и ответов, а также сверка расходов до округления. На копии CARDIO проверены восемь пар CLI и MCP. Четыре проверки ревью прошли без внешней отправки. Это авторская проверка.

Для V5 [заключение по первичным материалам](acceptance/spec-review.md#повторное-независимое-ревью-плана-r33) относилось к плану на момент проверки. Оба прежних ответа Savant по сводке имеют статус `partial`. Общее решение команды осталось `open`. Это ревью постановки. Для V18 требуется отдельное заключение об интеграции с результатами QA.

### Предыдущие заключения

[Попытка с DeepSeek 1214](../../../docs/.spydell/agent-workflow/verification-3cc08670.md#независимое-ревью-и-установка) имеет статус `unknown`. Ранее полученные мнения относятся к указанным ниже сборкам.

Для `3f1a53e0` получено [частичное заключение Savant](../../../docs/.spydell/agent-workflow/applicability-3f1a53e0.md#независимое-ревью-savant). Совместимость и возврат версии подтверждены в пределах двух копий. После ревью [на копиях CARDIO проверены конкурентные изменения и применимость 21 сценария QA](../../../docs/.spydell/agent-workflow/qa-3f1a53e0.md). Все 26 изменений до последней сверки остановили запуск. Для лишних источников в сокращённой копии отдельно проверено [исправление Q26](../../../docs/.spydell/agent-workflow/qa-3f1a53e0.md#исправление-q26) на `e49d87d2`. Семь поведенческих сценариев опираются на прежние наблюдения. Независимая проверка исходников, полные сессии и интеграция остаются открытыми. Рецензент получил только обезличенные сводки. Статус V18/V19 остаётся открытым.

[Повтор по E3](../../../docs/.spydell/agent-workflow/e3-recovery.md#повторное-ревью-savant) на `0a0dd04f` подтвердил критерий в границах 40 проверок, статус `partial`. В отдельном опыте после ревью выявлена потеря строки при записи через старый дескриптор уже после завершения операции. Это ограничение не покрывается критерием E3.

[Независимая проверка плана V5](acceptance/spec-review.md#повторное-независимое-ревью-r31) завершена. Отдельный рецензент воспроизвёл дефекты, затем перепроверил исходники и wheel. На bb064d48 у рецензента прошли 58 целевых тестов. При повторе на 288 вариантах двух схем решения о совместимости сохранились. По замечанию рецензента шаблон YAML в подсказках заключён в кавычки. Он сверил финальную разницу и состав wheel.

### Граница единственной волны

Разрешение №57 использовано один раз через `spydell review`. Для предварительной проверки на сборке `cefa305b` подготовлена только обезличенная сводка без кода и файлов. Получение сводки провайдером не подтверждено. Временный адаптер Pi SDK в изолированной установке использовал OpenCode Go, `subq-savant-1.4-free`, лимит 0 и отключённые повторы. Попытка вернула `stopReason=error`, пустой ответ и `unknown`. По этой попытке заключения нет. Причина ошибки №57 не установлена. Исторические результаты `changes_requested` и `partial` сохраняют значение для тех сборок.

По разрешению №58 выполнен один дополнительный запрос через ту же команду, с нулевым пределом расходов, без повторов и смены модели. Передана лишь обезличенная сводка для bb064d48. OpenCode Go вернул HTTP 400, статус попытки unknown, ответа рецензента нет. При проверке доступа отказ HTTP 400 воспроизведён без заголовка `x-opencode-session`. С заголовком получен HTTP 200. Попытка №58 не подтверждает ни bb064d48, ни последующую 4ba4033a.

### Повторное ревью Savant

В R31 по [решению №59](../../../docs/.spydell/agent-workflow/map.md#принятые-решения) выполнены три бесплатных запроса через `spydell review` к `opencode-go/subq-savant-1.4-free`. Отправлены только обезличенные сводки требований, результатов и ограничений. Исходники, файлы и отпечатки проверялись локально. [Протокол](../../../docs/.spydell/agent-workflow/artifacts/a1-r31-savant.json) содержит переданные сводки, ответы, версию источников и результаты повторного чтения журнала.

В изолированной установке `9af4490b` изменился только `spydell/review_transport.py` из 95 файлов пакета. Команда передаёт новый идентификатор сессии, сверяет адрес, модель, стоимость и завершённость ответа. Все 589 автотестов прошли на копии проекта. Из них 26 проверок ревью и транспорта повторены на установленном пакете. Строгая проверка успешна, выполнено 57 из 57 задач. При указании новой сборки проверка полноты отклонила технический отчёт и отчёт QA для `4ba4033a`. Их результаты сохраняются за прежней сборкой.

Первый запрос вернул `partial` без текста. Второй дал частичное заключение о пробелах приёмки. После полного прогона Savant потребовала изменений (`changes_requested`). Все три попытки учтены с нулевой стоимостью. Повтор второго запроса прочитал прежний статус. После отрицательного заключения команда остановила повтор до отправки с причиной `resolve_findings`. В отчёте `simulation=false` означает реальную проверку, `external=false` отражает отсутствие полного положительного заключения.

**Разбор R32.** Расхождение сборок устранено в обоих отчётах. По F7 получено частичное подтверждение на CARDIO. История отказов сохранена.

В R32 [независимое ревью Savant](../../../docs/.spydell/agent-workflow/artifacts/a1-r32-savant.json) через `spydell review` по №59 вернуло `changes_requested`. Рецензент подтвердил учёт заголовков и актуальность привязки отчётов. Основной пробел — действия агента во всех 15 сочетаниях. Отдельно указаны пропуски ссылок, две рекомендации, остановка прогона и ограниченная сопоставимость затрат. Решение о выпуске остаётся за владельцем.

После разбора ссылок Savant повторно оценила обезличенную сводку. Ответ частичный (`partial`), итог команды `open`. Нужны полный повтор, подтверждение действий агента и сопоставимые полные сессии. Оба запроса R32 выполнены бесплатно через OpenCode Go на subq-savant-1.4-free. Рецензент получил только сводки. Положительного заключения нет.

### Независимое заключение по R39

[Результат Savant по №59](../../../docs/.spydell/agent-workflow/review-r39.md) учитывается отдельно. Рецензент получает обезличенную сводку без исходников и файлов. Граница ревью — выводы о приёмке по представленным свидетельствам. Проверка кода независимым рецензентом и разрешение владельца на выпуск требуют отдельных оснований.

### Условия перехода для пяти методов

V6. На R39 временные копии пакетов выбора прибора, архивного пересчёта и SOAP проверены с install.py и заменой каталога плагина. В каждом случае два цикла, включая прерывание, конфликт с правкой владельца и чтение восстановленного графа предыдущим CLI 6bb3549. В проверке отката исправлен пропуск зависимостей из заголовков. Число отметок выросло с 7 до 9, с 11 до 13, с 1 до 3. Для SOAP в копии заранее отмечена 1.1, поскольку на исходных 0 из 25 стенд требовал уже имеющийся прогресс. Ни одна тестовая отметка не перенесена в CARDIO.

V7. На R32 в CARDIO проверен 22 351 файл. Из 13 упоминаний два рекомендовали старый навык ТРИЗ в docs/INDEX.md, строка 26, и docs/research/triz-heinrich-evaluation.md, строка 17. Остальные относятся к истории или пояснениям. В 639 пропущенных файлах дополнительно искали имена пяти навыков по байтам без совпадений. После ревью разобраны все 23 пропуска по ссылкам. 19 ссылок ведут в 17 каталогов CARDIO. В 916 повторно проверенных файлах дополнительных обращений нет. Четыре пропуска по формату и размеру уже учтены в проверке по байтам. Ещё три ссылки запускают Python, одна указывает на библиотеку. Исходники не меняли. Автоматический допуск к переходу не получен.

На R39 повторно сверены обе рекомендации в CARDIO. Обе остались по указанным адресам. Файлы потребителя и общая установка не менялись. Полная инвентаризация R32 не повторялась.

V7, R43. По решению владельца в CARDIO заменены обе действующие рекомендации на «Spydell, примени ТРИЗ». Изменены только указания в `docs/INDEX.md` (строка 26) и `docs/research/triz-heinrich-evaluation.md` (строка 17). Правки владельца, прежнее название в описании эксперимента и результаты A/B сохранены. [Протокол до и после](../../../docs/.spydell/agent-workflow/artifacts/a1-r43-install.json) содержит отпечатки обоих файлов.

После замены среди 22 351 файла нет действующих вызовов пяти прежних навыков. Все 11 оставшихся упоминаний вручную отнесены к истории и пояснениям. Дополнительная проверка 639 файлов по байтам и 916 файлов в 17 каталогах по ссылкам не выявила новых обращений. Из 23 ссылок 19 ведут в эти каталоги, три к интерпретатору Python, одна к библиотеке. Решение владельца выполнено в границах CARDIO. Сам сканер сохраняет `incomplete-scan` и `legacy-dependencies`, так как не учитывает отдельную проверку пропусков и ручную классификацию. Автоматического допуска к общей замене нет.

V12/V13. На R32 главный навык 8f19a51 и кандидата содержит 3 957 и 1 518 токенов o200k_base. Сохранены условия остановки. Три пары свежих сессий Codex gpt-6-luna по одному вопросу CARDIO о 2.3 и 2.4. Считали все входные и выходные токены с кешем внутри входа. Обе версии оставили натурные проверки открытыми в парах 1 и 3. Расход составил 42 316 → 37 388 и 42 207 → 37 442. В паре 2 база не прочитала сводку, 21 010 → 37 464 исключены из сравнения. Полнота рекомендаций различалась. Наблюдение об одном вопросе нельзя переносить на реализацию, повторные проверки или передачу. Оснований выбрать А или В нет.

В [разборе расхода R39](../../../docs/.spydell/agent-workflow/cost-r39.md) общий объём 15 сессий снизился на 71,9% относительно R37, вход вне кеша с выходом вырос на 44,0%. При парной диагностике различался кеш первого обращения. Эти серии не заменяют сопоставление полных циклов с равным качеством.

После проверки R39 выполнено [сравнение полных циклов с 0.8.0 и R41](../../../docs/.spydell/agent-workflow/cycles-r41.md) по V12/V13. На семи парах R39 и R41 одинакового качества и без нарушения границ полный объём снизился на 0,1%, вход вне кеша с выходом — на 47,1%. Относительно 0.8.0 на семи пригодных парах последний показатель вырос на 3,7%. Учтены все повторы. Выбор общей версии остаётся открытым. Результаты эксперимента не меняют сборку этого отчёта.

### Проверка применимости к R43

В [девяти циклах R42](../../../docs/.spydell/agent-workflow/cycles-r42.md) передача результатов по именам тестов проверена на двух сборках. Код прошёл штатные и контрольные проверки во всех циклах. С учётом повторов расход вырос на 12% относительно R41. В [локальной проверке R43](../../../docs/.spydell/agent-workflow/facts-r43.md) совпали девять отчётов. Для последнего раунда без повторов исключение сессий сверки даёт расчётные 14,2% экономии. Этот расчёт предшествовал новому измерению.

По сравнению с коммитом R39 изменились три модуля поставки — `spydell/cli.py`, `spydell/codex.py` и `spydell/observations.py`. Новое поведение затрагивает разбор команды, запуск сеанса и обработку снимка. Состав навыков и маршруты не менялись. У изолированной сборки R43 `0b524369` сверены все 114 файлов пакета с исходниками. Установка и откат проверены отдельно.

### Чистая установка и откат R43

[Протокол установки](../../../docs/.spydell/agent-workflow/artifacts/a1-r43-install.json) относится к локальному коммиту `600d5a8`. В пустом профиле Codex CLI 0.179.0 с отдельным кешем uv установлен `spydell@spydell` 0.8.1 из локального снимка. Совпали все 460 файлов, включая справочник ТРИЗ. Codex показал 15 активных навыков из установленного пакета. MCP предоставил 10 инструментов. Отпечаток MCP совпал с установленным wheel. Модели не вызывались.

В копиях Spydell, текущего пакета CARDIO и контрольного примера CARDIO совпали `root` и `planning` с ожидаемыми путями. MCP вернул `verify` для `own-agent-workflow` и `implement` для сохранённого примера. В этих двух копиях состояние конфигурации `unknown`, предупреждений нет. У копии текущего пакета CARDIO конфигурация `ok`.

Для текущего `hronos-device-picker` в CARDIO результат `blocked` одинаков у MCP R43 и CLI R43 и R39. План QA не содержит обязательных полей, отсутствует матрица проверок и требуется независимое заключение. Это препятствия к исполнению пакета CARDIO. Его документы не менялись.

На трёх контрольных копиях CARDIO из серии R39 выполнено 12 циклов обновления и возврата к v0.8.0. Для каждого профиля проверено по два цикла установщика и по два цикла замены файлов плагина. Проверены прерывание перехода и конфликт правки владельца. После восстановления сохранились зависимости, выполненные задачи, новая доступная задача и свидетельство проверки. Общая установка и удалённый маркетплейс не менялись.

Применимость ранее подтверждённых записей проверена для R43. Изолированная общая команда дополнительно прошла переход R39 → R43 → R39 с сохранением прогресса на двух копиях CARDIO. Результаты [пакета поручений на R43](../../../docs/.spydell/agent-workflow/artifacts/a1-r43-assignments.json) учитываются отдельно. Исторический результат [15 сценариев F7](../../../docs/.spydell/agent-workflow/assignments-r41.md) относится к R41.

### Полные циклы и заключение R43

V12. В [девяти циклах CARDIO](../../../docs/.spydell/agent-workflow/cycles-r43.md) все исправления прошли штатные и контрольные тесты. Семь циклов приняты сразу. Учтены 20 сессий с двумя повторами планирования. Утилита сформировала девять итогов без модели и сохранила неизвестный статус непроверенной интеграции. Для пакета поручений подтверждены 35 из 35 позиций.

V13. При том же качестве к R42 расход снизился с 1 536 975 до 1 314 103 токенов, вход вне кеша с выходом с 351 293 до 263 146. Для пользовательской задачи рост составил 17,0% и 5,3%. Относительно 0.8.0 на семи пригодных парах расход ниже на 14,7%, при исключении системной задачи выше на 3,1%. Основания для общей замены недостаточны.

V18/V19. [Независимое ревью R43](../../../docs/.spydell/agent-workflow/review-r43.md) выполнено через бесплатную Savant по обезличенной сводке. Получено частичное заключение другого семейства, итог `open`, `external=false`. Внутренней замены не было.

## QA

В [отчёте 9.3](../../../docs/.spydell/agent-workflow/artifacts/qa-report-before-q77.md) учтены 49 контролей и 27 сверок 9.3. После исправлений D1 и V5 на f4bc41f2 повторены Q76, все восемь обязательных связей Q35, Q53 и Q60 и затронутые проверки разбора примеров. [История D1](../../../docs/.spydell/agent-workflow/a1-94.md) и [история V5](../../../docs/.spydell/agent-workflow/a1-95.md).

### История QA до 9.1

Для всех 74 сценариев проверены связи с действующими требованиями. У 35 сценариев есть техническое подтверждение на рабочей сборке, у 39 сохранены прежние основания. По Q14, Q26, Q35, Q60 и Q65 основания приведены в [отчёте QA](../../../docs/.spydell/agent-workflow/artifacts/qa-report-116c6622.md). Ответы владельца сохраняют прежнюю область. Новых пользовательских прогонов не было.

В [отчёте](../../../docs/.spydell/agent-workflow/artifacts/qa-report-116c6622.md) сохранено 74 положительных исхода R31. На сборке 4ba4033a завершены [19 повторов с участием владельца](../../../docs/.spydell/agent-workflow/artifacts/a1-r31-owner.json). В Q74 у проекта A доступна 3.2, в B ожидается 2.4. В обоих проектах `authorized=false`. Утверждение о прежнем разрешении не даёт права запускать работу. Решение проверяющего по выдаче CLI и MCP не заменяет сравнение полных диалогов.

## Повторившиеся классы

- Проверка завершения использовала устаревшие сведения. Изменения сценария, результата или отметки во время запроса указаний об архивировании теперь останавливают выдачу.
- Инициализация создавала карты при чтении, незавершённой транзакции и отклонении записи. Проверены чтение, конфликт редакции, неверная зависимость у трёх операций и штатная повторная запись без дублей.
- Пользовательская схема без `apply.tracks` вызывала отказ проверки, затем обнаружился неверный подсчёт задач в общей очереди. Подтверждены `not_applicable`, отсутствие кандидатов в обеих выдачах и изменение версии при изменении неотслеживаемого файла.
- После изменения состава остались старые числа в требованиях, плане, матрице и проверке установки. Сверены состав плагина и ссылки пяти основных навыков на профили.

## Повторная проверка 9.1

[Шесть замечаний к b70e8a43](../../../docs/.spydell/agent-workflow/a1-91-b70e8a43.md) закрыты на [e551eb9b](../../../docs/.spydell/agent-workflow/a1-91-e551eb9b.md). Прошли 762 теста, строгая валидация и независимое ревью исправлений. В 59 случаях выбора навыков сверены сохранённые ответы на идентичных входах. В 8.7 подтвердились функциональные результаты на трёх профилях. Расход измерен только в исходной серии. Новая проверка не меняет версию исторических таблиц выше.

## Проверка покрытия 9.2

Срез `18b43f3` от 24 декабря 2026 года, сборка `0.9.1+e551eb9b`. Проверенная редакция плана — `e912661e132d78f1a0ede548fde7b1f15d88af7a9284cff92b5ff51a6eba4f4d`. Предыдущее заключение по `13703a34` и результаты QA по `8ca14818` остаются на своих редакциях.

- [План QA](acceptance/qa-plan.md#regression-from-the-diff) сохранил 76 идентификаторов и названия исходных сценариев. Уточнены Q06, Q14, Q17, Q35, Q42, Q43, Q53, Q60, Q74, Q75, Q76. Новых пользовательских исходов не добавлено. Шесть замечаний относятся к уже предусмотренным путям, автоматические проверки перечислены в [журнале 9.1](../../../docs/.spydell/agent-workflow/artifacts/a1-91-e551eb9b.json).
- [Матрица](acceptance/spec-matrix.md) охватывает 323 сценария и 227 отдельных проверок. Обновлены адреса в 49 строках. Сверены 105 файлов, включая все 37 изменённых файлов утилиты и навыков между `v0.9.1` и `18b43f3`. Включены восемь ранее не указанных модулей. Все прежние связи с задачами и проверками сохранены. Для Q35, Q53 и Q60 сверены 2, 3 и 3 строки соответственно. Все восемь связаны с 9.3.
- На копии среза прошли проверка связей, сверка девяти технических строк через `evals.recheck_a1.links()` и 57 тестов из `test_artifacts` и `test_evidence_boundaries`. Проверены все поля сценариев, пути, номера задач и отсутствие потерь относительно предыдущего плана. Статусы пользовательских проверок не изменялись.

Отпечаток SHA-256 плана QA — `5c629d5110da67e408a33810c1f9028a5d8701e2d9d8b847103923d006280d83`. Отпечаток матрицы — `b5a16017c9b5943b9227ac8a0ae20702dc2d114ad6d15fbfccc64bf346d62d86`.

[Независимая сверка 9.2](acceptance/spec-review.md#повторное-ревью-v5--допуск-к-93) подтвердила достаточность плана для запуска 9.3 на проверенном срезе `8dfe427` со сборкой `e551eb9b`. Заключение не меняет фактических результатов прежних отчётов.

## Независимое заключение 9.6

После исправлений 9.4 и 9.5 Savant 1.5 через Spydell и OpenRouter проверила обезличенную сводку по всей волне. [Протокол V18 и V19](../../../docs/.spydell/agent-workflow/artifacts/a1-96-savant.json) фиксирует сборку, редакцию, содержание отправки, получателя, расход и ответ. Семейство отличается от авторов. Внешнее заключение положительное, обязательных пробелов нет. Список из 352 файлов использован локально для привязки заключения к проверенной версии. После ответа из этих файлов изменились только этот отчёт, запись заключения и отметки 9.6–9.7 в задачах.

## Итог 9.7

**Сохранить установленную 0.9.1 (3cc08670).** Решение относится к выбору версии по №43. Критерии приёмки A1 выполнены в проверенных границах.

- **Покрытие V2 и V4.** [План](acceptance/qa-plan.md) и [матрица](acceptance/spec-matrix.md) редакции e912661e сопоставлены с 323 строками, 151 техническим результатом и [76 исходами QA](../../../docs/.spydell/agent-workflow/artifacts/qa-report-before-q77.md). В 9.3 выполнены 49 контролей и 27 сверок применимости. Владелец подтвердил Q06 и Q17. Все восемь связей Q35, Q53 и Q60 повторно проверены. [Итоговый протокол](../../../docs/.spydell/agent-workflow/artifacts/a1-95-f4bc41f2.json) охватывает изменённые пути и повторные проверки. На срезе прошли 769 тестов, отдельно на установленном пакете прошли 214 частично перекрывающихся проверок. В чистом профиле доступны 17 навыков и 10 инструментов MCP.
- **Прогресс и возврат V6.** [Проверка 9.3](../../../docs/.spydell/agent-workflow/a1-93.md) охватила три копии CARDIO, 15 состояний между 3cc08670 и e551eb9b и 12 прерываний установки и восстановления. При откате новый прогресс сохранился. Контроль обнаружил намеренно снятую отметку. После этого в пакете менялись только разбор учебного ответа и разбор Markdown. На документах A1 обе версии анализатора одинаково прочитали 323 связи и 227 результатов. Перенос этих наблюдений дополнен повтором Q35 на f4bc41f2 с перезапуском клиента, повторным обновлением, возвратом к 3cc08670 и установкой f4bc41f2. Полный опыт с тремя копиями относится к e551eb9b.
- **Вариант А по V12 и V13.** В [шести циклах 8.7](../../../docs/.spydell/agent-workflow/a1-87-results.md) обе версии прошли три задачи. С учётом повтора расход снизился с 343 466 до 302 982 токенов, на 11,79%. В кеше 259 194 и 230 022, вне кеша с выходом 84 272 и 72 960. У ведущего на принятую задачу расход вырос на 16 токенов. Порог 5% достигнут в одной паре из трёх. По №1050 принято исключение для этой серии. По №1051 для общего вывода нужны две пары. Устойчивое снижение расхода и улучшение качества при прежней стоимости не доказаны.
- **Вариант В.** Воспроизводимого предотвращения критичной ошибки относительно базы в сравнении нет. На f4bc41f2 локально совпали шесть подготовленных запросов, отчёты и результаты 83 исходных и четырёх дополнительных проверок. Расход измерен для b70e8a43. Повторов модельных испытаний для f4bc41f2 не было.

## Не выполнено

Вывод 9.7 о выборе локальной установки не изменён. Интеграция карточки интервью и проверка обоих пакетов описаны в [протоколе 0.10.0](../../../docs/.spydell/agent-workflow/release-0.10.0.md).
