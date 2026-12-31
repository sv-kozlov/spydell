# Лист прогона и поручение

Для исполнителей `human` и `agent` задайте видимые входные данные в `data` самой карточки. В `parameters` проверки допускаются только `cost`, `detects` и `exploration`. Произвольные параметры исполнения остаются у `runner`.

В [подготовленном плане](testing.md) выберите один случай по ID проверки или карточки. Для группы используйте `--suite` вместо `--case`.

```sh
spydell test render --change retry-save --case Q01 --recipient human
spydell test render --change retry-save --case records.retry --recipient agent
spydell test render --change retry-save --suite regression --recipient human --session qa1 --limit 1
```

Первый вызов печатает Markdown с полями для факта, доказательства и дефекта на каждом шаге. Второй выдаёт агенту JSON с теми же условиями, шагами, остановкой и очисткой. Оба варианта включают [правило хранения результатов](../skills/spydell-qa/SKILL.md#test-output), в JSON это поле `test_output`. Используйте только тестовые данные, которые можно показывать всем получателям из `allowed`. При запрете хотя бы одной выбранной карточки уточните выбор. Выдача не запускает проверку и не меняет назначенного исполнителя.

В MCP вызовите [`execute`](reader.md#mcp). Ответ для инженера содержит `markdown`, для агента — `cards`.

```json
{"operation":"test.render","arguments":{"change":"retry-save","suite":"regression","recipient":"agent","session":"qa1","limit":1}}
```

Каждая среда и этап получают целую карточку. В начале прогона все шаги входят в `unchecked`. Для возврата наблюдений сохраните `revision`, `check_id`, `environment` и `stage`.

Если `remaining` больше нуля, повторите запрос с `previous` из поля `version`. Для CLI подсказка с `--previous` находится под листом. Укажите одну и ту же сессию с первой части. Повтор с версией последней страницы пропускает уже выданные карточки. При смене сессии, получателя или редакции выдача начинается заново. После потери контекста передайте `restore_context: true` или опустите `previous`. История выдачи не записывается на диск.

<a id="exploration-after-instructions"></a>

## Исследование после инструкции

Добавьте в `checks.Q01` файла `acceptance/testing.yaml` параметры исследования. В `actions` укажите только ID существующих шагов.

```yaml
parameters:
  exploration:
    goal: Проверить понятность возврата к записи
    minutes: 5
    actions: [reopen]
    failure_signs: [После возврата виден пустой редактор]
```

Исследуйте до очистки. Условие остановки карточки остаётся в силе. Отдельно запишите факты и гипотезы. Воспроизводимый сбой предложите для регрессии вместе с шагами воспроизведения.
