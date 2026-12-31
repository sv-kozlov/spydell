# Установка

Кандидат A1 проверяется в отдельном окружении клиента. Начните с пустого `--skills-dir`. Проверьте 17 навыков (5 основных и 12 специализированных, включая `spydell-glossary` и `spydell-interviewer`), справочник `spydell/references/language.md` и четыре инструмента MCP — `ask`, `execute`, `show_interview` и `test_run`. Для обновления копии есть [защищённый переход](#version-transitions). Общую установку сохраняйте до приёмки.

Репозиторий приватный: для установки нужен доступ к `sv-kozlov/spydell` через git
(`gh auth login` или SSH-ключ GitHub).

Для [работы с архитектурой](skills/spydell-architecture/SKILL.md) дополнительных обязательных зависимостей нет.
[Генератор модели](skills/spydell-architecture/references/model.md) запускается на Python 3.10+ без сторонних пакетов.
Зависимости [проверки сервисов](skills/spydell-architecture/references/verification.md) и инструменты Arch, LikeC4 и Easement устанавливаются отдельно в целевом проекте.

Основной сервер `spydell mcp` отдаёт [карточку интервью](skills/spydell-interviewer/references/card.md) из пакета. Для него нужен Python с `mcp>=1.30,<2`. Node.js для показа не требуется. После обновления пакета переподключите MCP и проверьте наличие `show_interview`. Если уже запущена старая сборка, откройте эту же беседу после перезапуска клиента.

Для проверки из рабочей копии есть [настройка единого MCP](evals/interview-mcp-prototype/README.md#setup). Она подключает `spydell` только в проекте. Секция `[mcp_servers.spydell_interview]` больше не нужна. Удалите только эту секцию прежнего стенда, если она осталась в проекте или в папке прототипа. После перезапуска клиента проверьте наличие `spydell.show_interview`. Устанавливать второй сервер не требуется.

Что проверено в средах (ноябрь 2026):

| Среда | Статус |
| --- | --- |
| Claude Code и Claude Desktop | Основная: навыки, субагенты, связанные сессии Desktop, `claude -p` проверены запуском |
| Codex | Установка навыков и `codex exec` проверены запуском; навыки Matt, `$wayfinder` и хуки ponytail в Codex не проверялись |
| Gemini CLI и другие | Не проверялись; имена навыков — по списку доступных в среде, модели — по разведке ([orchestration.md](skills/spydell/references/orchestration.md)) |

Пакет CLI и MCP содержит тексты 17 навыков для [подготовки поручений](docs/reader.md#task-assignment). При обновлении используйте одну редакцию программы и навыков.

Для [отчёта по снимку тестов](docs/reader.md#matching-test-names) достаточно CLI Spydell с командой `spydell facts`. Установка Codex и доступ к модели не требуются.

Для [управляемой сессии Codex](docs/reader.md#managed-codex-session) установите CLI Spydell и настройте Codex CLI с доступом к выбранной модели. Проверьте `spydell codex --help` и `codex --version`. Адаптер проверен с Codex CLI 0.179.0. Он использует экспериментальный метод `thread/inject_items` локального `codex app-server`. Если сервер не подтверждает доставку, поручение не запускается. Обычному MCP эта команда не требуется.

<a id="selecting-a-go-function"></a>

### Выбор функции Go

Для [определения строк по матрице или имени функции](docs/reader.md#planning-from-source-excerpts) нужна команда `go` в PATH и доступный для записи кеш сборки Go. Проверено с Go 1.26.5. В wheel включён исходник небольшого анализатора. Команда `go run` компилирует его локально со стандартной библиотекой и отключённой загрузкой модулей. При первом обращении подготовка кеша может занять время. Пользовательский исходник поступает анализатору как данные. Остальные команды, включая ручной диапазон, работают без Go.

<a id="document-writing"></a>

## Запись документов

Для замены существующих документов требуется атомарный обмен двух файлов. На macOS используется `renameatx_np` с `RENAME_SWAP`, на Linux — [`renameat2` с `RENAME_EXCHANGE`](https://man7.org/linux/man-pages/man2/rename.2.html). Функция должна быть доступна в системной библиотеке, а файловая система должна поддерживать обмен. Документы и каталог `docs/.spydell` должны быть на одном томе. Если обмен невозможен, утилита останавливается. [Порядок восстановления](docs/reader.md#write-conflict) описан в справке.

## 1. Навыки Spydell

### Claude Code

```bash
claude plugin marketplace add sv-kozlov/spydell
claude plugin install spydell@spydell
```

То же внутри сессии: `/plugin marketplace add sv-kozlov/spydell`, затем `/plugin install spydell@spydell`.
Для одного проекта добавьте `--scope project`. Навыки доступны как `spydell:spydell`,
`spydell:spydell-roadmap` и т. д.

### Codex

Плагин подключает MCP Spydell автоматически: для запуска в PATH Codex нужны `python3` и `uv`. Серверу нужен Python 3.12+. При первом запуске `uv` подготавливает пакет и зависимости. Для чтения состояния пакета нужен OpenSpec CLI 2.4.1 в PATH Codex. По умолчанию используется защищённый временный кеш пользователя; явно заданный `UV_CACHE_DIR` сохраняется. MCP получает корень из текущего проекта Codex, отдельный сервер запускается для каждой сессии. Для команд `spydell` в терминале предусмотрена [отдельная установка CLI](#spydell-cli); навыки могут вызывать те же проверки через MCP.

Подсказка [планирования очереди](skills/spydell-plan/SKILL.md) поставляется отдельным пакетом `spydell-plan-hook@spydell`. При первой установке и переходе с 0.12.1 или старше откройте `/hooks`, проверьте `SessionStart` нового пакета и подтвердите его один раз. Откройте новый чат из папки проекта. Нужен Python 3. Обработчик проверяет только наличие каталога `openspec/changes` в текущей папке или выше. Он добавляет краткое правило выбора навыка, не читает сообщения и файлы проекта, не вызывает модель и ничего не записывает.

Обновление основного плагина сохраняет доверие к неизменному пакету хука. При изменении самого пакета Codex может запросить повторное подтверждение. Из корня исходников Spydell можно выполнить `python3 evals/check_codex_hook.py /путь/к/проекту`. Скрипт запрашивает `hooks/list` у локального `codex app-server` без сессии модели и изменения доверия. Используйте тот же Codex, что и при работе с проектом.

- `ready` означает, что Codex считает обработчик включённым и доверенным, а каталог OpenSpec найден. Доставку подсказки проверяйте отдельно в новом чате по первому вызову очереди и событию SessionStart.
- При `modified` или `untrusted` проверьте источник и изменения плагина. Если доверяете установленной версии, подтвердите её в `/hooks`. Одной отметки «включено» недостаточно. Не правьте кеш плагина для испытаний.
- `disabled` означает отключённый обработчик, `missing` — отсутствие в списке, `outside` — неверный корень OpenSpec. При `unknown` проверьте доступность Codex и поддержку `hooks/list`. Любой ответ кроме `ready` возвращает ненулевой код.

Для независимого от хука выбора навыка в конкретном проекте добавьте в его `AGENTS.md` строку о `spydell-plan` из [правил Spydell](skills/spydell/assets/agents-block.md). Правило работает как текстовая инструкция и не запускает обработчик. Для прямого вызова используйте `$spydell-plan`.

```bash
codex plugin marketplace add sv-kozlov/spydell
codex plugin add spydell@spydell
codex plugin add spydell-plan-hook@spydell
```

Откройте новую сессию проекта и проверьте, что в списке MCP подключён `spydell`, а запрос на чтение относится к нужному проекту. При ошибке запуска проверьте доступность `python3`, `uv` и зависимостей. Запускатель сначала ищет включённый плагин в маркетплейсе `spydell`. Если там его нет, среди остальных маркетплейсов нужна одна включённая копия. После исправления перезапустите сессию. Плагин обновляется через маркетплейс или [команду в PATH](#spydell-in-path). Установка отдельного wheel его не обновляет.

Из корня проверяемой версии исходников на Python 3.12+ выполните

```bash
python3 evals/check_codex_mcp.py --root /путь/к/проекту --change ИМЯ
```

Скрипт открывает временную сессию Codex без вызова модели и изменения доверия хукам. Он сверяет источник `spydell@spydell`, версию сервера с `pyproject.toml`, формат отпечатка, наличие инструментов, оба каталога `root` и `planning` с указанным проектом и чтение пакета. Для проекта без пакета опустите `--change`. Для точной сверки добавьте `--expect-build VERSION+SHA256`, соединив через `+` поля `running.version` и `running.build` из `spydell doctor` для независимо установленного [wheel](#spydell-cli).

При ошибке скрипт возвращает `problem` и ненулевой код. При `ok` проверьте также `config` и `change.issues`. Без локального файла конфигурации `config.status` равен `unknown`. Успешная проверка подключения не подтверждает приёмку пакета или разрешение на выпуск.

<a id="other-agents"></a>

### Другие агенты

Через [skills CLI](https://github.com/vercel-labs/skills); `-a` выбирает агента:

```bash
npx skills@latest add sv-kozlov/spydell -g -a codex
```

Или из клона репозитория: `python3 install.py` копирует каталоги с `skills/*/SKILL.md` в `$CODEX_HOME/skills`
(по умолчанию `~/.codex/skills`); другой каталог — `--skills-dir "/path/to/agent/skills"`.
При отдельной установке справочники `reader.md`, `review.md`, `dashboard-data.md` и `testing*.md` находятся в `spydell/docs/` внутри каталога навыков.
Установщик меняет относительные ссылки в копии. Резервирование и восстановление охватывают справочники вместе с навыком.

Устанавливайте навыки одним способом. Если раньше они копировались вручную
(например, в `~/.codex/skills/spydell*`), удалите старые копии, чтобы одноимённые навыки не загружались дважды.
Если текущая сессия не видит новые навыки, откройте новую.

Для `spydell-pencil` подключите [Pencil MCP](https://docs.pencil.dev/getting-started/ai-integration).

## 2. Навыки других наборов

Для работы с пакетом требуются OpenSpec CLI со схемой и доступ к Spydell через [MCP плагина](#codex) или [CLI](#spydell-cli). Навыки Matt подключаются по применимости и требованиям проекта. Ponytail и инженерная планка — по желанию:
без них Spydell идёт запасным путём.

Если у вас установлен superpowers, его `brainstorming` и `writing-plans` при работе по Spydell не запускаются:
замысел, требования и план ведёт Spydell. Удалять superpowers не нужно. Чтобы это правило срабатывало раньше, чем
загрузится Spydell, допишите в AGENTS.md (CLAUDE.md) проекта блок
[skills/spydell/assets/agents-block.md](skills/spydell/assets/agents-block.md): superpowers сам ставит AGENTS.md
проекта выше своих навыков.

[Формирование глоссария](skills/spydell-glossary/SKILL.md) входит в Spydell. Отдельная установка `domain-modeling` для этого не требуется. Обновите также схему проекта и блок AGENTS.md по инструкции ниже.

### Matt Pocock

Spydell использует `research`, `prototype`, `codebase-design`, `tdd`, `diagnosing-bugs`
и `code-review`; по условиям — `wayfinder`. Они ставятся из marketplace Matt:

```bash
claude plugin marketplace add mattpocock/skills
claude plugin install mattpocock-skills@mattpocock
```

```bash
codex plugin marketplace add mattpocock/skills
codex plugin add mattpocock-skills@mattpocock
```

Для других агентов: `npx skills@latest add mattpocock/skills -g -a <agent>`.
Ставьте навыки Matt один раз на уровне пользователя. `npx skills add` внутри репозитория создаёт
копии и `skills-lock.json`, которые расходятся с плагином и перекрывают его.
`research` и `code-review` требуют поддержки subagents и соответствующих инструментов.

`wayfinder`, `to-spec`, `to-tickets`, `grill-me`, `handoff` и ряд других помечены
`disable-model-invocation`: агент не может вызвать их сам. Когда процессу нужен Wayfinder,
Spydell готовит передачу и просит пользователя запустить `/wayfinder` (Claude Code)
или `$wayfinder` (Codex). Агент сам вызывает `research` и `prototype`. Для разработки и проверки действуют [правила подключения навыков](skills/spydell/references/engineering.md#using-skills).
Затем выполните `setup-matt-pocock-skills` в проекте для выбора tracker и размещения документов;
при использовании Spydell согласуйте его с существующими каноническими документами, не создавайте дубли.
Опрос владельца ведут вместе [spydell-grilling](skills/spydell-grilling/SKILL.md) и [spydell-interviewer](skills/spydell-interviewer/SKILL.md). Навыки `grilling` и `grill-me` Matt в работе по Spydell не нужны.
Matt обновляется отдельно; после обновления сверяйте границы хранения решений и review.

### Ponytail (по желанию)

Наименьшее полное изменение при реализации, [ревью качества кода](docs/reader.md#review-skill-selection) в приёмке волны и реестр осознанных упрощений (`ponytail-debt`):

```bash
claude plugin marketplace add DietrichGebert/ponytail
claude plugin install ponytail@ponytail
```

```bash
codex plugin marketplace add DietrichGebert/ponytail
codex plugin add ponytail@ponytail
```

В Codex после установки откройте `/hooks`, доверьте два хука ponytail и начните новый тред.
Ponytail работает всю сессию; `/ponytail off` выключает его, `/ponytail band` скрывает панель в Claude Code.

### Инженерная планка (по желанию)

Навык `constraint-driven-development` из набора Addy Osmani проводит интервью о планке качества проекта,
записывает её в `CONSTRAINTS.md` и следит, чтобы агент её не понижал. Без него Spydell записывает
короткую планку в тот же файл сам. Ставьте только этот навык, не весь набор: остальные навыки Osmani
(`spec-driven-development`, `planning-and-task-breakdown`, `idea-refine`, `interview-me`) запускаются сами
и перехватывают работу Spydell и `spydell-grilling`.

```bash
npx skills@latest add addyosmani/agent-skills -g -s constraint-driven-development -a claude-code codex
```

Агенты в `-a` перечисляются через пробел.

### GitHub CLI для ретро (по желанию)

`spydell-retro` после волны оформляет отобранные уроки о самих навыках как issue в `sv-kozlov/spydell` через `gh`. Нужны установленный
`gh` и вход с доступом к репозиторию (`gh auth login`). Каждое issue агент сначала показывает вам и отправляет
только после согласия. Без `gh` тексты issue остаются в `spydell-lessons.md` проекта, и агент даёт команду для их создания.

## 3. OpenSpec CLI

Для OpenSpec 2.4.1 нужен Node.js 22.20.0 или новее с npm. Проверено на Node.js 26.7.0.

```bash
npm install -g @fission-ai/openspec@2.4.1
openspec --version
```

Можно выбрать более новую версию, но сначала проверьте совместимость схемы (раздел 6).

По прямой просьбе можно использовать штатные навыки `new`, `continue`, `ff` и `verify` — в профиле по умолчанию `core`
их нет. Включите их в глобальном конфиге OpenSpec (пресета `expanded` нет):

```bash
openspec config set profile custom
```
```bash
openspec config set workflows '["propose","explore","new","continue","apply","update","ff","sync","archive","verify"]'
```

То же интерактивно: `openspec config profile` без аргумента. Конфиг задаёт набор навыков,
а сами файлы появляются при следующей генерации (`openspec init`/`openspec update` или способ из раздела 4).

<a id="connect-spydell-to-a-project"></a>

## 4. Подключить Spydell к проекту

### Навыки OpenSpec — в одном месте

В OpenSpec 2.4.1 для Codex и Claude Code можно держать одну общую установку. Для нового проекта
настройте профиль из раздела 3, затем выполните в корне проекта следующие команды.

```bash
openspec config set skillsScope global
openspec init --scope global --tools codex,claude
```

Общие навыки лежат в `~/.agents/skills/openspec` и `~/.agents/skills/openspec-*`.
Claude Code на macOS использует ссылки из `~/.claude/skills/`. В проекте остаются его
`openspec/config.yaml`, изменения и спецификации. Для нового корня при уже установленных
навыках достаточно `openspec init --tools none`. Схемы Spydell устанавливаются отдельно.

После обновления CLI проверьте план в проекте с глобальными навыками и обновите их один раз.

```bash
openspec update --dry-run --json
openspec update
```

Обычный `init` в старом проекте может сохранить проектный режим. Перед переходом проверьте
правки в сгенерированных каталогах и сохраните нужные материалы отдельно. При необходимости
переключите проект явно через `openspec init --scope global --tools codex,claude`, затем
проверьте изменения файлов. Ключ `--scope project` оставляет отдельную установку для проекта.
Старые команды Claude заменены навыками, например `/openspec-apply-change` в Claude Code
и `$openspec-apply-change` в Codex. См. [переход на OpenSpec 2](https://github.com/Fission-AI/OpenSpec/blob/main/docs-lab/help/upgrade-to-2.md).

### Схемы и config

Spydell ставит две схемы: `spydell` — срезы с поведением (proposal → specs → qa-plan → design → tasks)
и `spydell-design` — дизайн-change уровня В (proposal → задачи дизайна с контрольными точками, без specs).

Из клона Spydell (нужен Python 3.10+ и PyYAML):

```bash
gh repo clone sv-kozlov/spydell
cd spydell
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Схемы держите тоже в одном месте — выберите вариант.

**Один раз на уровне пользователя** (удобно для нескольких проектов на одной машине):
обе схемы ставятся в каталог схем пользователя OpenSpec (`$XDG_DATA_HOME/openspec/schemas`,
по умолчанию `~/.local/share/openspec/schemas`, в Windows — `%LOCALAPPDATA%\openspec\schemas`),
а в проект пишется только config:

```bash
.venv/bin/python install.py --user-schema --project "/path/to/project" --project-only --dry-run
.venv/bin/python install.py --user-schema --project "/path/to/project" --project-only
```

Для следующих проектов схемы уже стоят; повторный запуск только объединяет их config.
Если в проекте осталась копия `openspec/schemas/spydell` или `spydell-design`, она перекрывает общую — удалите её.
Разработчик Spydell может вместо копии сослаться на клон, чтобы правки действовали сразу;
установщик такую ссылку не трогает:

```bash
ln -s "$PWD/openspec/schemas/spydell" ~/.local/share/openspec/schemas/spydell
ln -s "$PWD/openspec/schemas/spydell-design" ~/.local/share/openspec/schemas/spydell-design
```

**В каждом проекте** (когда репозиторий должен быть самодостаточным — команда, CI):

```bash
.venv/bin/python install.py --project "/path/to/project" --project-only --dry-run
.venv/bin/python install.py --project "/path/to/project" --project-only
```

В Windows используйте `.venv\Scripts\python.exe`.
Установщик ставит `openspec/schemas/spydell` и `openspec/schemas/spydell-design` (в проект или на уровень пользователя)
и добавляет context/rules/operations в config проекта.
Существующие schema, store, references, дополнительные ключи и правила сохраняются.
Контекст Spydell добавляется к имеющемуся отдельным абзацем, повторная установка не дублирует его и списки правил.
Прежние формулировки контекста и правил Spydell (`openspec/superseded.yaml`) переустановка убирает, свои абзацы
и правила проекта остаются.
Это структурное объединение, а не смысловой арбитраж: противоречащие пользовательские правила нужно согласовать.
При записи YAML комментарии и форматирование нормализуются; исходный config сохраняется в backup.
Существующий `config.yml` поддерживается; при наличии одновременно `.yaml` и `.yml` установка останавливается.
Содержимое `openspec/specs` и `openspec/changes` не изменяется.

Проверьте из корня проекта:

```bash
openspec schema validate spydell --json
openspec schema validate spydell-design --json
openspec schema which spydell --json
openspec new change <change-name> --schema spydell
```

`schema which` показывает источник: `user` или `project`.
Последняя команда создаёт реальный change: выполните её только для выбранной инициативы.
Схемы не назначаются default автоматически; используйте явный `--schema spydell` или `--schema spydell-design`.

## 5. Обновить

```bash
claude plugin marketplace update spydell
claude plugin update spydell@spydell
```

```bash
codex plugin marketplace upgrade spydell
codex plugin add spydell@spydell
codex plugin add spydell-plan-hook@spydell
```

После обновления откройте новую сессию агента.

Схему обновляет повторный запуск `install.py` из свежего клона с тем же вариантом размещения;
схема-ссылка на клон обновляется вместе с ним. Совпадающие файлы пропускаются.
Context, rules и guidance объединяются по точному совпадению строк. Переформулированные Spydell правила
установщик вытесняет сам: замещённая запись удаляется из проектного config и выводится строкой
`Superseded entry removed from ...`. Правила самого проекта не затрагиваются.
Если skill или schema отличается, сначала выполните dry-run, а для сознательной замены укажите `--replace`:

```bash
.venv/bin/python install.py --user-schema --project-only --replace
```
```bash
.venv/bin/python install.py --project "/path/to/project" --project-only --replace
```

После обновления OpenSpec CLI перегенерируйте его навыки тем же способом, каким они ставились (раздел 4).
Ponytail обновляется как плагин (`claude plugin update ponytail@ponytail`),
`constraint-driven-development` — командой `npx skills@latest update constraint-driven-development -g`.

Перезаписываются только выбранные каталоги и config. Все существовавшие изменяемые targets сохраняются
в `~/.spydell-backups/<id>/`; путь выводится после установки. Можно задать `--backup-dir`.
Резервные копии должны находиться вне каталогов обнаружения skills.
`restore-map.json` содержит исходные пути и соответствующие backup-файлы/каталоги.
Для отката закройте использующие их процессы и скопируйте нужный backup на указанный target;
у записей с `backup: null` прежнего файла не было. Не удаляйте более поздние правки без сравнения.
Если запись завершается ошибкой, установщик пытается восстановить уже затронутые targets автоматически.

Установщик не запускает npm, git, OpenSpec или публикацию. Git commit не создаётся.
После подключения закоммитьте проектные schema/config обычным процессом вашего репозитория.

<a id="version-transitions"></a>

### Переход между версиями

Для плагина проверяйте целую копию в отдельном профиле клиента. Закройте клиент, смените выбранную копию целиком и запустите снова. При откате верните прежний выбор. В обоих случаях проверьте фактически загруженные навыки, ведущего и вызовы MCP в каждом проекте.

При переходе с 14 инструментов остановите новые задания, запишите номера незавершённых запусков и проверьте состояние каждого. Сохраните прежний комплект. Обновляйте утилиту, плагин, инструкции и клиентские вызовы вместе. Оставьте одну регистрацию Spydell. Перезапустите клиент, заново запросите все страницы `tools/list` и сравните с [перечнем MCP](docs/reader.md#mcp). Проверьте `execute` с `{"operation":"config.check","arguments":{}}`, затем `spydell mcp-access show`. Прежние имена не поддерживаются.

При откате снова остановите работу и восстановите весь прежний комплект. Обновите список инструментов и проверьте прежний `config_check`. Старый сервер не применяет новые запреты. До проверки прав ограничьте инструменты в клиенте и не разрешайте запись. Сохраните локальные правила и журнал запусков. Проверьте состояние по номеру запроса до повтора, при неизвестном исходе выполните [сверку](docs/testing.md).

Для самостоятельных навыков сначала выполните [поиск и согласование обращений](docs/migration.md). Одного `--replace` недостаточно. Пример для отдельной проверенной копии с пятью исходными каталогами 0.8.0 и Python 3.12+

```bash
python3 install.py --skills-dir "$SKILLS" --backup-dir "$BACKUPS"   --replace --check-root "$PROJECT" --isolation-verified   --retire triz --retire systems --retire ai-agents --retire evaluator --retire unslop
```

Задайте абсолютные пути в переменных. Укажите только согласованные методики. Чужие изменения в удаляемом каталоге блокируют обновление. Для общей установки укажите все проверяемые корни через `--check-root`, всех потребителей через `--consumer` и после проверки полноты `--coverage-confirmed`. Флаг изоляции для общей установки не подходит.

Сохраните выданный идентификатор копии. Закройте клиентов. Для восстановления укажите те же пути назначения и идентификатор

```bash
python3 install.py --skills-dir "$SKILLS" --backup-dir "$BACKUPS" --restore "$ID"
```

При конфликте сначала сверьте новые правки. После аварийного прерывания проверьте журнал и оставшиеся скрытые каталоги `.имя.ID.transition` перед перезапуском клиента. Сохраните изменённые файлы отдельно, исключите незавершённые копии из обнаружения навыков. Для замены обращений в проектах действует отдельный порядок отката из инструкции по миграции. Сверьте задачи и зависимости с состоянием непосредственно перед откатом.

## 6. Проверить изменения Spydell

Перед полным прогоном установите [OpenSpec CLI](#3-openspec-cli). В GitHub Actions тесты используют Node.js 22.20.0 и OpenSpec CLI 2.4.1.
Для проверки MCP установленного плагина выберите проект без локального переопределения `mcp_servers.spydell`. Подойдёт чистая копия репозитория.

```bash
.venv/bin/python -m unittest discover -s tests -v
claude plugin validate .
```

Для проверки выбора навыка установите и настройте Pi, затем укажите в команде доступную бесплатную модель и её провайдера:

```bash
python3 evals/run_routing.py --transport pi --model PROVIDER/FREE_MODEL
```

Перед запуском проверьте доступность и стоимость модели у её провайдера: имя модели само по себе не гарантирует бесплатность. Pi передаёт модели описания навыков, правила маршрутизации и тестовые запросы; каждый запрос идёт в отдельной сессии без инструментов и дополнительного контекста. Параметр `--jobs 1` отключает параллельные запросы (по умолчанию их три), `--timeout` задаёт тайм-аут в секундах. JSON-отчёт выводится в stdout, ход проверки — в stderr. Ненулевой код означает недостаточную точность или незавершённый прогон.

При необходимости можно запустить прежнюю проверку напрямую через OpenRouter: `OPENROUTER_API_KEY=... python3 evals/run_routing.py`. OpenRouter для проверки не обязателен.

Проверки установщика используют временные каталоги и не трогают настоящие глобальные skills.
После обновления OpenSpec сравните `openspec/schemas/spydell` с новой upstream-схемой `spec-driven`
пакета `@fission-ai/openspec`, прежде чем менять проектную схему.

<a id="утилита-чтения-a1"></a>

<a id="spydell-cli"></a>

## Утилита Spydell

[Расчёт блока](docs/reader.md#questions-and-numbering) входит в пакет CLI и MCP. При установке только навыков тот же расчёт выполняет `spydell/scripts/questions.py` из каталога навыков. Для скрипта достаточно стандартной библиотеки Python.

Номер выпуска в `running.version` команды `spydell doctor` совпадает с версией плагина. Сервер MCP сообщает тот же номер с отпечатком сборки через `+`. Для проверки установленного плагина передайте оба поля из `doctor` в `evals/check_codex_mcp.py` через `--expect-build VERSION+SHA256`. Сверяйте отпечатки для одной и той же поставки, например установленного wheel и MCP из плагина.

<a id="spydell-in-path"></a>

### Spydell в PATH

Для настроенного [Git-маркетплейса Codex](#codex) выполните из корня репозитория

```bash
python3 scripts/spydell-path --install
spydell doctor
```

Команда обновляет маркетплейс `spydell`, устанавливает свежий плагин и проверяет запуск CLI. Затем она атомарно заменяет файл или ссылку `~/.local/bin/spydell`. Старое окружение по ссылке сохраняется. Каталог `~/.local/bin` должен быть в PATH перед другими копиями команды. Проверьте путь через `command -v spydell`.

Начиная с 0.12.2 установщик добавляет пакет подсказки, если он отсутствует, и обновляет его при смене его собственной версии. Отключённый пакет остаётся выключенным. При переходе со старого запускателя 0.12.1 через `spydell --install` выполните ещё раз `codex plugin add spydell-plan-hook@spydell` и подтвердите новый хук в `/hooks`. При откате на 0.12.1 отключите отдельную подсказку, чтобы не получить две.

Для следующего обновления выполните `spydell --install` из любого каталога. При обычном запуске команда берёт активную версию `spydell@spydell` из Codex. После обновления или отката плагина следующий вызов использует выбранную версию. Если плагин выключен или недоступен, команда сообщает об ошибке. Нужны `codex`, `python3` и `uv`. При первом запуске новой версии uv может загрузить зависимости.

### Отдельная установка CLI из wheel

Для проверки версии из исходников нужны Python 3.12+ и uv. Из корня репозитория в отдельном окружении выполните

```bash
LAB=$(mktemp -d)
export UV_TOOL_DIR="$LAB/tools" UV_TOOL_BIN_DIR="$LAB/bin"
uv build --wheel --out-dir "$LAB/wheels"
uv tool install --python 3.12 "$LAB"/wheels/spydell-*.whl
export PATH="$UV_TOOL_BIN_DIR:$PATH"
spydell doctor
```

Команды приведены для macOS и Linux. Сохраните каталог и точный путь к wheel. Для обновления и возврата версии используйте в том же окружении `uv tool install --force --reinstall-package spydell --python 3.12 "$WHEEL"` с нужным файлом. Если команды изначально не было, в созданном окружении выполните `uv tool uninstall spydell`. После смены перезапустите клиентов и сверьте путь и сборку. Для [живого дашборда](docs/reader.md#live-dashboard) запустите `spydell dashboard`. В wheel включены сборщик, выгрузка снимков, шаблон и Mermaid, зависимость `markdown-it-py` устанавливается с утилитой. Для просмотра Node.js не нужен. При ручной настройке MCP без плагина используйте абсолютный путь к тому же файлу, аргументы `--root`, путь проекта и `mcp`. Плагин Codex подключает сервер самостоятельно. Запись вопросов и ресурсов пакета использует файловую блокировку macOS/Linux и доступна только при записи в проект. Установка пакета не переключает навыки и схемы. Для запросов состояния нужен штатный OpenSpec 2.4.1. [Примеры и ограничения](docs/reader.md).

Перед настройкой [исполнения и ревью](docs/reader.md#selecting-executors) выполните `spydell init --inspect` в корне проекта. Установщик подсказывает эту команду после установки для проекта. При обычном `spydell init` та же локальная проверка выполняется автоматически. Первым вариантом для каждой роли идёт текущая модель. Её можно выбрать сразу для обеих ролей командой `spydell init --review-agent current --tasks-agent current`. Дополнительные клиенты и ключи не обязательны. Установка не запускает модели.

После установки выполните `spydell init` или вызовите через MCP `execute` с `{"operation":"project.init","arguments":{}}` после [выдачи прав](docs/mcp-access.md) в корне документов. Команда создаёт недостающие карты и настраивает `.gitignore`. В ранее настроенном проекте без правила `/docs/qa/evidence/` повторите `spydell init` один раз. Уже отслеживаемые файлы останутся в Git. В рабочей копии Git нужен доступный клиент `git`. Зафиксируйте правила `.gitignore` вместе с картами проекта. Повторять `init` при смене ветки или создании рабочей копии с этими правилами не нужно. Установка и обновление навыков и схем выполняются отдельно. [Правила для Git, веток и рабочих копий](docs/reader.md#documents-and-local-files). Для [автоочистки выгруженных снимков](docs/reader.md#dashboard-cleanup) достаточно установленной утилиты Spydell.

В изолированной установке доступны все семь действий через [ядро проверок](docs/reader.md). Wheel включает справочники типов ссылок и приёмки волны; навыки устанавливаются отдельно. Сгенерированные навыки OpenSpec нужны только при выборе штатного навыка. Способ [внешнего ревью](docs/review.md#connection-method) выбирает пользователь. Оператор отдельно [настраивает и проверяет подключение](docs/review.md#setup-and-diagnostics). Установка сама по себе полномочий, учётной базы и бюджета не создаёт.
