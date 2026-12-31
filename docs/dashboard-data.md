# Данные дашборда: формат `spydell-dashboard`, версия 1

```bash
spydell dashboard --snapshot docs/.spydell/billing
spydell dashboard --snapshot docs/.spydell/billing --repo ../backend --repo ../frontend --out /tmp/billing.html
```

Команда ищет корень с OpenSpec вверх от каталога инициативы. Для нескольких репозиториев укажите каждый через `--repo`. С `--no-openspec` используются только файлы. Ключи `--out` и `--json` задают пути к HTML и JSON. По умолчанию файлы сохраняются рядом с картой инициативы. HTML открывается из файла.

Утилита пишет `dashboard.json` и встраивает тот же объект в `dashboard.html`. В режиме снимка страница только рисует
готовые поля; всё вычисляемое — статусы, этапы, проценты, счётчики — считает скрипт. Новое поле добавляется без смены
версии; переименование или изменение смысла поля повышает `version`.

Служебная метка в конце HTML нужна для [автоочистки дашборда](reader.md#dashboard-cleanup). Она не входит в JSON.

[Живой дашборд](reader.md#live-dashboard) использует тот же сборщик и дополняет его данными проекта в памяти. Описанный здесь формат относится к файлам снимка.

## Источник: roadmap

Срезы читаются из таблицы раздела `## Срезы` в `roadmap.md`; карточки `### <ID> — название` дают описание и поля,
которых нет в таблице. Без таблицы работает разбор карточек (строки `Предшественник:`, `Состояние:`, `Волна:`,
`Change:`), а волна берётся из ID вида `W3`.

| ID | Срез | Волна | Состояние | Предшественники | Change | Репозиторий |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | Модель счёта | 1 | ready-for-build | — | `pay-w1` | `backend` |

## Как считаются статусы

У пакета один текущий статус. Реализация (`implemented`) и приёмка (`accepted`) требуют явной записи в дорожной карте. Для общего пакета учитываются все его срезы. Незавершённый план оставляет пакет в работе. Если отмечены все пункты без подтверждения реализации, виден статус «План выполнен» (`tasks-complete`). Замечания к отчёту, проваленные и заблокированные проверки препятствуют отметке о приёмке. Успешные проверки сами по себе приёмку не подтверждают. Архив определяется по каталогу `openspec/changes/archive/YYYY-MM-DD-<имя>`. Архивные пакеты учитываются отдельно от принятых.

Пункты плана суммируются один раз на пакет без архива и отменённых срезов. Для закрытия волны учитываются принятые, архивные и отменённые срезы. Эпики и задачи живого дерева определяются по полному пути заголовков внутри пакета. Вопросы и действия из открытого фронтира учитываются отдельно.

## Верхний уровень

| Поле | Значение |
| --- | --- |
| `format`, `version` | `"spydell-dashboard"`, `1` |
| `generated` | Время сборки, ISO 8601 с часовым поясом |
| `initiative`, `set` | Заголовок карты; путь комплекта |
| `summary` | `state`, `next`, `verdict`, `contract` — тексты разделов карты (markdown) |
| `kpis` | `slices`, `implemented`, `tasksDone`, `accepted`, `archived`, `wavesTotal`, `wavesDone`, `tasksTotal`, `tasksComplete`, `tasksPct`, `frontier`, `actions`, `decisions`, `issues`; отменённые срезы в задачи не входят |
| `statusCounts` | Число срезов по статусам |
| `waves` | Слои по порядку: `id`, `title`, `status` (`done`, `active`, `upcoming`), `slices` (ID), `closed`, `total`, `progressPct`, `counts` |
| `slices` | Срезы, поля ниже |
| `frontier`, `actions`, `recentDecisions` | `{code, text}` — открытые вопросы, действия и последние решения карты |
| `team`, `sessions`, `runLog` | Строки таблиц карты и журнала прогона, ключи — заголовки столбцов в нижнем регистре |
| `issues` | Замечания `check.py` по карте и roadmap: `{code, message, location}` |
| `openspec` | `roots`, `cli` — где искались changes и вызывался ли CLI |

## Срез

| Поле | Значение |
| --- | --- |
| `id`, `title`, `wave`, `repo` | Из roadmap; волна без значения — `"—"` |
| `status` | `planned`, `candidate`, `needs-decision`, `ready-for-spec`, `specifying`, `ready-for-build`, `in-progress`, `tasks-complete`, `implemented`, `accepted`, `archived`, `dropped` |
| `stage` | Этап 0–5: план, спека, задачи, код, приёмка, архив; `-1` — отменён |
| `planState` | Состояние из roadmap как записано |
| `deps`, `dependents` | ID предшественников и зависящих срезов |
| `execution`, `parallel` | Рекомендация исполнения `<класс>/<effort>` и ID срезов, идущих параллельно, из roadmap; `""` и `[]`, если не заданы |
| `openDecisions` | Коды открытых решений карты, упомянутые у среза |
| `summary` | Описание из карточки roadmap |
| `tasks` | `{total, complete, pct}` или `null` |
| `gates` | `proposal`, `specs`, `qaPlan`, `design`, `tasks`: `done`, `ready`, `blocked`, `missing` или `""` |
| `acceptance` | Состояние отчёта (`ok`, `issues` или `none`). Статус приёмки указан в `status` |
| `qa` | `{passed, failed, blocked}` или `null` |
| `change` | `{name, found, archived, path, acceptanceIssues}` или `null` |
| `readiness` | Предварительная проверка. Поле `state` принимает `unchecked`, `blocked` или `preliminary`. При доступной утилите видны препятствия и кандидаты по [правилам допуска](reader.md). |
