# Согласованная правка нескольких записей

Один запрос охватывает от 1 до 30 существующих задач, требований или проверок QA одного изменения OpenSpec. В одном файле можно выбрать несколько записей. Каждая запись встречается в запросе один раз. Для одиночной правки доступен [resource_edit](reader.md#editing-an-existing-record), для создания связанных записей — `bundle.create`.

## Прочитайте записи

Сохраните запрос в `read.json`. Укажите пути относительно корня планирования.

```json
{
  "change": "demo",
  "resources": [
    {"kind": "task", "path": "openspec/changes/demo/tasks.md", "id": "1.1", "mode": "read"},
    {"kind": "qa", "path": "openspec/changes/demo/acceptance/qa-plan.md", "id": "Q01", "mode": "read"}
  ]
}
```

Запустите `spydell resources-preview --request read.json`. В MCP вызовите `execute` с `operation=resources.preview` и передайте объект из файла в `arguments`. Ответ возвращает для каждой записи исходный текст `content`, ссылку `link` при её наличии и редакцию `revision`. Порядок записей сохраняется.

## Проверьте общий diff

В копии запроса `update.json` переключите все записи в режим `update`. Подставьте редакцию каждой записи из `resources` ответа на чтение.

```json
{
  "change": "demo",
  "resources": [
    {
      "kind": "task", "path": "openspec/changes/demo/tasks.md", "id": "1.1",
      "mode": "update", "revision": "<редакция 1.1>",
      "replacements": [{"old": "Старый результат", "new": "Новый результат"}]
    },
    {
      "kind": "qa", "path": "openspec/changes/demo/acceptance/qa-plan.md", "id": "Q01",
      "mode": "update", "revision": "<редакция Q01>",
      "replacements": [{"old": "Старый результат", "new": "Новый результат"}]
    }
  ]
}
```

Запустите `spydell resources-preview --request update.json` или повторите `resources.preview`. Проверьте общий `diff`, список путей `changed` и замечания `resources[].issues`. У предварительного просмотра `applied=false`. Проект остаётся без изменений.

Поля `replacements`, `references` и `dependencies` следуют [правилам одиночной правки](reader.md#editing-an-existing-record). Если фрагмент встречается несколько раз, уточните его в пределах строки. Повтор ссылки с тем же адресом и типом не создаёт копию. Зависимости проверяются по итоговому графу. Внешние ссылки не проходят сетевую проверку, поэтому для них ответ содержит `complete=false`.

## Примените согласованную правку

Добавьте в `update.json` на уровне `change` поле `expected` со значением **верхнего** `revision` из просмотра правок. Сохраните исходные редакции записей. Запустите `spydell resources-apply --request update.json` или передайте этот объект в `arguments` операции `resources.apply` через MCP `execute`.

Под блокировкой Spydell повторяет проверки и сверяет запрос, исходные документы и результат с просмотром. При устаревшей редакции ни одна правка не применяется. Прочитайте записи заново и проверьте новый diff. После применения `applied=true`, а `resources[].revision` содержит новые редакции.

Документы записываются одной транзакцией. При обычной ошибке записи Spydell пытается восстановить их под блокировкой. Если процесс прерван или откат невозможен из-за сторонней правки, проверьте [журнал и порядок восстановления](reader.md#documents-and-local-files). Как и для одиночной записи, при первом применении Spydell может создать недостающие карты проекта до транзакции.
