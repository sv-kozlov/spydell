# Spydell

[English](README.md) · **Русский**

<img src="assets/spydell.svg" width="80" height="80" align="right" alt="">

**Spydell — навыки и локальная утилита для совместной разработки с ИИ-агентами.**

Spydell связывает требования с задачами, кодом и результатами проверок.
Даже через месяц в новом чате можно выяснить, зачем нужна функция, почему команда выбрала это решение и как его проверили.

[Как это работает](#как-это-работает) · [Пример](#пример-повторное-сохранение) · [Быстрый старт](#quick-start) · [Навыки](#специалисты) · [Документация](#project-guide)

## Как это работает

Начать можно с идеи, готовой спецификации или ошибки в работающем проекте.
Агент с навыком [`spydell`](skills/spydell/SKILL.md) сначала ищет ответы в коде и документах.
Если есть несколько вариантов, он показывает последствия каждого и уточняет, что подходит команде.

```mermaid
flowchart LR
    B([Цель и критерии])
    B --> C[Код и тесты]
    C --> D{Проверка}
    D -->|Успех| E([Приёмка])
    D -->|Дефект| C
    D -->|Нужны уточнения| B
    style B fill:#5140c8,color:#fff,stroke:#9589ff
    style E fill:#87efe0,color:#102f3c,stroke:#26b8ab
```

| Вопрос команды | Что делает Spydell | Что остаётся в проекте |
| --- | --- | --- |
| О чём договорились? | Сверяет [выводы интервью](skills/spydell/references/dialogue.md#draft-signals) со словами участников. Отделяет решения от предположений | Карта решений и открытых вопросов |
| Как понять, что функция работает? | Разбирает обычный сценарий, ошибки и восстановление. Сверяет требования с архитектурой | Спецификация с примерами и план проверок |
| Что можно делать параллельно? | Проверяет зависимости задач и находит пересечения по файлам и ресурсам | Очередь задач с критериями готовности |
| Что готово в этой сборке? | Сверяет изменения в коде, замечания ревью и результаты тестов с требованиями | Отчёт о приёмке с дефектами и пропущенными проверками |

## Пример. Повторное сохранение

> Пользователь нажал «Сохранить». Сервер записал текст, но ответ потерялся.
> Что произойдёт после нажатия «Повторить»?

Команда договаривается, что **в списке должна остаться одна запись с исходным текстом**.

1. Разработчик пишет тест, который воспроизводит ошибку, а затем исправляет код (TDD). Интеграционный тест проверяет число записей в хранилище.
2. Сквозной тест (E2E) воспроизводит потерю ответа и повторное сохранение.
3. На общей сборке инженер QA выполняет [сценарий](tests/fixtures/testing/case.yaml) в браузере. После повтора он открывает список, считает записи и сверяет текст.

А если E2E прошёл, но в браузере остановились на сообщении «Сохранено»?
В [примере из проекта](tests/fixtures/testing) для приёмки нужны две отдельные проверки. Вот что показывает команда `spydell test status`.

| Результат на общей сборке | Прошло проверок | Сценарий подтверждён? |
| --- | :---: | --- |
| E2E прошёл, в браузере пропустили повторное открытие записи | 1 из 2 | Нет, остался шаг в карточке `Q01` |
| E2E прошёл, в браузере сверили и число записей, и текст | 2 из 2 | Да |

Из одной карточки YAML утилита [собирает лист для QA и задание агенту](docs/testing-render.md).
В каждом шаге указано, что сделать и что увидеть. На [учебном стенде](tests/direct/README.md) этот же сценарий можно пройти вручную или запустить в Playwright.

<a id="quick-start"></a>

## Быстрый старт

Для установки нужен доступ к репозиторию `sv-kozlov/spydell`. Выберите свой клиент.

<details>
<summary><strong>Codex</strong></summary>

```sh
codex plugin marketplace add sv-kozlov/spydell
codex plugin add spydell@spydell
codex plugin add spydell-plan-hook@spydell
```

Для подсказки планирования один раз подтвердите `spydell-plan-hook@spydell` в `/hooks`. У хука та же иконка Spydell и своя версия, поэтому при обновлении основного плагина подтверждение сохраняется.

Плагин подключает сервер MCP. Для запуска нужны `python3` и `uv` в PATH. [Настройка Codex](INSTALL.md#codex)

</details>

<details>
<summary><strong>Claude Code</strong></summary>

```sh
claude plugin marketplace add sv-kozlov/spydell
claude plugin install spydell@spydell
```

[Настройка Claude Code](INSTALL.md#claude-code)

</details>

Для [других агентов](INSTALL.md#other-agents) можно установить навыки отдельно.
Для работы со спецификациями установите [OpenSpec CLI](INSTALL.md#3-openspec-cli) и [подключите схемы Spydell](INSTALL.md#connect-spydell-to-a-project).
Агенту нужен доступ к утилите через MCP или [командную строку](INSTALL.md#spydell-cli).
[Команда в PATH](INSTALL.md#spydell-in-path) может автоматически использовать версию установленного плагина Codex.

Откройте новую сессию в проекте и попробуйте один из запросов.

> **Есть идея.** Spydell, хотим, чтобы при обрыве связи черновик не пропадал. Что нужно решить до разработки?

> **Уже есть код.** Spydell, где сейчас сохраняется черновик? Что произойдёт при повторе? Пока только разбор.

> **Пора проверять.** Spydell, какие сценарии подтверждены на этой сборке? Что ещё нужно пройти в браузере?

## Работа в команде

### Как продолжить работу через месяц?

В [карте проекта](docs/reader.md#project-initialization) записана цель. В карте инициативы (`map.md`) есть принятые решения, открытые вопросы и следующий шаг.
В `openspec/changes/` лежат спецификации и задачи по каждому изменению.
[В существующем проекте](skills/spydell/references/existing-project.md) документы остаются на своих местах. Агент добавляет в карту ссылки на них.

Утилита [собирает для исполнителя](docs/reader.md#task-assignment) критерии задачи, нужные фрагменты кода и инструкции.
В новой сессии можно продолжить работу без пересказа всей переписки.

При [выборе исполнителей](docs/reader.md#selecting-executors) `spydell init` сначала предлагает текущую модель для ревью и задач. Команда `spydell init --inspect` показывает найденных агентов, модели, провайдеров и права без изменения проекта. Чтобы проверить один аккаунт без вызова модели, добавьте `--check-provider openrouter` или `--check-provider opencode-go`.

Ведущий следует [правилам завершения работы](skills/spydell/SKILL.md#when-to-stop-and-what-to-return). [Разбор процесса](skills/spydell-retro/SKILL.md#when-to-run) — отдельная задача.

[Сводка по интервью](skills/spydell-grilling/SKILL.md#progress-by-goal) показывает, что осталось решить для достижения цели. Команда согласует [общий пример](skills/spydell/references/test-strategy.md#shared-example) для нескольких компонентов и [сверяет сборку на стенде](skills/spydell-qa/SKILL.md#shared-environment) при приёмке. Из [результатов тестирования](skills/spydell-qa/SKILL.md#test-output) в Git попадает только отчёт. `spydell init` добавляет `docs/qa/evidence/` в `.gitignore`.

[Операции CLI и MCP](docs/workflow.md) сверяют связанные изменения, проверяют макеты и восстановление в CJM, показывают общую правку записей и сохраняют результат проверки вместе с отметкой задачи.

### Что можно поручить агенту?

Можно ограничиться планом или заказать реализацию с тестами и [независимым ревью](skills/spydell/references/wave-review.md).
От проектирования до приёмки автор и рецензент используют общие [проверки реализации](skills/spydell/references/engineering.md#implementation-checks).
Spydell отдельно отслеживает [подтверждение редакции плана](skills/spydell-spec-review/SKILL.md#bind-the-verdict-to-the-revision) и приёмку конкретной сборки.
Если в план добавили новый сценарий QA, прежний отчёт оставляет его открытым.
Для [автономной работы](skills/spydell/references/autonomy.md) команда заранее согласует объём и условия остановки.
Внешние и необратимые действия требуют отдельного разрешения в сессии, где их выполняют.

### Что работает без модели?

Локальная утилита читает документы и проверяет зависимости. Она запускает [разрешённые наборы тестов](docs/testing-permission.md) и принимает результаты из CI.
17 навыков подсказывают агенту порядок работы. У сервера [четыре инструмента MCP](docs/reader.md#mcp). `ask` ищет материалы и команды для текущего шага, `execute` выполняет одну операцию, `show_interview` показывает вопросы с графикой, а `test_run` запускает разрешённые наборы тестов. [Интервьюер](skills/spydell-interviewer/references/card.md) использует стандартные вопросы клиента. Карточка Spydell показывает по одному вопросу. К вопросу и вариантам ответа можно добавить изображение PNG или JPEG, линейный график, столбчатую диаграмму или схему. Для выбора нажмите на строку, иллюстрацию или соответствующую цифру. Можно ввести свой ответ. Перед отправкой можно проверить ответы. По умолчанию проект доступен только для чтения. Владелец может один раз подтвердить [полный доступ](docs/mcp-access.md) в чате или через CLI. Он действует во всех сессиях этого проекта до отзыва. В каталоге проекта команда `spydell mcp-access mode full` открывает доступ, а `spydell mcp-access mode read_only` отзывает его. Перед выдачей сводки `summary` проверяет совместимость сборки и навыка приёмки так же, как `verify`. Если задачу блокируют зависимости, `readiness` подсказывает, какую задачу завершить первой. Приёмка MCP проходит в Codex.

[Каталог MCP](docs/reader.md#mcp) ищет команды по цели на русском и английском языках. Передайте имя пакета OpenSpec в `change`, чтобы увидеть его в примере. Для [совместного создания записей](docs/reader.md#bundle-preflight) есть `bundle.create`.

| Команда из корня проекта | Результат |
| --- | --- |
| `spydell check next` | [Следующая задача](docs/reader.md#project-queue) или черновик очереди, если приоритетов пока нет |
| `spydell migrate` | [Предпросмотр английских имён полей](docs/reader.md#service-field-migration) в рабочих планах и картах. Для записи добавьте `--apply`. Если план изменился, проверьте актуальность прежнего ревью |
| `spydell dashboard` или MCP `dashboard.open` | Открывает [живой дашборд](docs/reader.md#live-dashboard) в браузере. Для MCP нужно [локальное разрешение](docs/mcp-access.md) |
| `spydell diff --base origin/main` | [Изменения и затронутые проверки](docs/reader.md#semantic-diff) от общей базы до рабочей копии |
| `spydell knowledge --change retry-save --markdown` | Сводка по документам Git без запуска OpenSpec |
| `spydell history list --change retry-save` | [История значимых событий](docs/reader.md#history). Флаг `--navigate` добавляет поиск маяков в коммитах. Для записи через MCP нужно право на `history.record` |
| `spydell history merge --right feature` | Проверка конкурирующих замен и конфликтов ID в двух ветках |
| `spydell check matrix --change retry-save --decision R1_Q2` | [Затронутые задачи и проверки](docs/reader.md#matrix-impact) |
| `spydell check action --change retry-save --action update --include-matrix` | Состояние пакета и замечания матрицы за одно чтение |
| `spydell experience benchmark --change retry-save --question "Чем проверяется задача 1.1?"` | Предпросмотр [сравнения с плагином и без него](docs/experience.md#effectiveness-on-your-own-tasks). Укажите `--model MODEL`. После просмотра добавьте `--expected HASH --run` |
| `spydell check matrix --change retry-save --markdown` | Связывает сценарии с задачами, тестами и карточками QA |
| `spydell check matrix --change retry-save --compare-matrix before.json` | [Сравнивает связи](docs/reader.md#matrix-comparison) с прежней выгрузкой |
| `spydell doctor --bundle` | [Проверяет историю и лимиты](docs/reader.md#bundle-preflight) до подготовки набора связанных записей |
| `spydell test plan --change retry-save` | [План проверок](docs/testing.md) без запуска тестов |
| `spydell test status --change retry-save --build build-18` | [Сводка по сборке](docs/testing-report.md) с результатами и пробелами |
| `spydell check action --action verify --change retry-save --build build-18` | Отдельно показывает корректность плана и пробелы в доказательствах для этой сборки |

В примерах `retry-save` — имя изменения в OpenSpec, `build-18` — номер сборки. Подставьте свои значения.

[Q80](docs/.spydell/agent-workflow/compact-mcp-interface/measurement.md#q80-luna) сравнивает расход токенов двух версий MCP на восьми задачах. Для сравнения на своих задачах с плагином и без него используйте `experience benchmark`.

## Специалисты

Ведущий агент подбирает навыки под задачу. Каждый можно вызвать напрямую.

<details>
<summary>Все 12 специалистов</summary>

| Задача | Навык |
| --- | --- |
| Разобрать спорный случай на примерах | [`spydell-grilling`](skills/spydell-grilling/SKILL.md) |
| Провести интервью в удобном темпе и сверить выводы с собеседником | [`spydell-interviewer`](skills/spydell-interviewer/SKILL.md) |
| Согласовать термины продукта и кода. Пример — [глоссарий Spydell](GLOSSARY.md) | [`spydell-glossary`](skills/spydell-glossary/SKILL.md) |
| Найти слабые места в предложении по явной просьбе команды | [`spydell-critic`](skills/spydell-critic/SKILL.md) |
| Разбить работу на этапы и учесть зависимости | [`spydell-roadmap`](skills/spydell-roadmap/SKILL.md) |
| Восстановить архитектуру по коду и проверить связи модулей | [`spydell-architecture`](skills/spydell-architecture/SKILL.md) |
| Сверить требования, технические решения и задачи | [`spydell-spec-review`](skills/spydell-spec-review/SKILL.md) |
| Спроектировать экраны и состояния компонентов | [`spydell-ui-design`](skills/spydell-ui-design/SKILL.md) |
| Подготовить макет в Pencil и связать его с дизайн-системой | [`spydell-pencil`](skills/spydell-pencil/SKILL.md) |
| Сверить экраны и переходы с утверждённым макетом и путём пользователя | [`spydell-ui-review`](skills/spydell-ui-review/SKILL.md) |
| Подготовить сценарии, [коллекцию API](skills/spydell-qa/references/api.md) и проверить сборку | [`spydell-qa`](skills/spydell-qa/SKILL.md) |
| Разобрать поправки и переделки по сессиям и предложить улучшения навыков и процесса | [`spydell-retro`](skills/spydell-retro/SKILL.md) |

</details>

<a id="project-guide"></a>

## Состав

Для ссылок на разделы используйте английские якоря. Прежние русские ссылки продолжают работать.

| Часть проекта | Где посмотреть |
| --- | --- |
| Основные навыки | Ведение проекта [`spydell`](skills/spydell/SKILL.md) · Спецификации [`spydell-spec`](skills/spydell-spec/SKILL.md) · Планирование [`spydell-plan`](skills/spydell-plan/SKILL.md) · Реализация [`spydell-implement`](skills/spydell-implement/SKILL.md) · Приёмка [`spydell-verify`](skills/spydell-verify/SKILL.md) |
| Схемы и шаблоны OpenSpec | [Устройство проекта](docs/spydell-openspec-setup.md) · [Схемы](openspec/schemas) · [Установщик](install.py) |
| Утилита и плагины | [CLI и MCP](docs/reader.md) · [Codex](.codex-plugin/plugin.json) · [Claude Code](.claude-plugin/plugin.json) |
| Разработка и проверка | [Инженерный справочник](skills/spydell/references/engineering.md) · [Выбор тестов](skills/spydell/references/test-strategy.md) · [Внешнее ревью](docs/review.md) · [Анализ опыта](docs/experience.md) · [Исследование работы агента](docs/.spydell/agent-workflow/agent-ergonomics.md) |
| Ретроспективы | [Уроки и предложения по улучшению](docs/.spydell/spydell-lessons.md) |
| Пользовательские пути | [Ведение CJM](skills/spydell/references/journeys.md) · [Шаблон пути](skills/spydell/assets/journey-template.md) · Запрос «шаблон CJM» в поиске по справочникам |
| Методы и источники | [Прикладные методы](skills/spydell/references/methods/index.md) · [Навыки Мэтта Покока](https://github.com/mattpocock/skills) · [Авторы и лицензии](NOTICE.md) |
