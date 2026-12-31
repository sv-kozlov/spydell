# Архитектура поручений и записи

[Исходная модель](model.arch) охватывает подготовку управляемого поручения и запись документов внутри утилиты. Граница модели не включает внешние сервисы ревью, накопление опыта и внутреннее устройство OpenSpec.

[Правила взаимодействия](../../../openspec/changes/prepare-task-assignments/design.md) · [Требования](../../../openspec/changes/prepare-task-assignments/specs/task-assignments/spec.md) · [Проверка](../../.spydell/agent-workflow/architecture-r48.md)

После изменения модели пересоберите [Arch](generated/architecture/arch/system.arch), [LikeC4](generated/likec4/spydell.c4) и [Easement](generated/easement/spydell/easement.yml) из корня проекта.

```sh
python3 skills/spydell-architecture/scripts/generate.py --model docs/architecture/spydell/model.arch
python3 skills/spydell-architecture/scripts/generate.py --model docs/architecture/spydell/model.arch --check
```

Команда `--check` выявляет расхождения производных файлов с моделью. Границу между редакторами и файловыми операциями и циклы импортов дополнительно проверяет [автотест](../../../tests/test_assignment_pipeline.py).

<a id="dashboard-views"></a>

## Представления для дашборда

[Области](views/index.mmd) и [подготовка поручения](views/detail_workflow.mmd) — экспорт LikeC4. Обновляйте его после пересборки модели из корня проекта.

```sh
likec4 gen mermaid -o docs/architecture/spydell/views docs/architecture/spydell/generated/likec4
```

В `spydell dashboard` откройте «Документы» → «Схемы и изображения». Дашборд строит SVG из экспорта локально. Правки вносите в [модель](model.arch).
