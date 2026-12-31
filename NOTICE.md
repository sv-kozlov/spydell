# Происхождение

- Семейство Spydell — пользовательская разработка.
- Часть методов адаптирована из авторской коллекции пользователя `specialist-profiles`;
  пути к исходным файлам — в [skills/spydell/references/sources.md](skills/spydell/references/sources.md).
  Примеры, шаблоны, инструменты PRD и их тесты из сборки startup-team распространяются с [исходной лицензией MIT](skills/spydell/references/specialized/LICENSE.txt).
- Схема OpenSpec и шаблоны получены из `@fission-ai/openspec` 1.14.1 и адаптированы под Spydell.
  Сверено 23 октября 2026 года с 1.14.3: upstream-схема `spec-driven` не изменилась.
  Оригинальная MIT-лицензия сохранена в [licenses/OpenSpec-MIT.txt](licenses/OpenSpec-MIT.txt).
- [Методика редактуры](skills/spydell/references/methods/unslop/guide.md) — адаптация навыка `unslop` из pstack (Lauren Tan, 2026): номера правил сохранены,
  текст переработан под русский язык и дополнен. Оригинальная MIT-лицензия сохранена в
  [licenses/pstack-MIT.txt](licenses/pstack-MIT.txt).
- Лестница достаточности ([skills/spydell/references/method.md](skills/spydell/references/method.md)) и формат
  пометки `shortcut:` адаптированы из правил ponytail (DietrichGebert, 2026) «The smallest complete change»:
  ступени перенесены на уровень замысла, требований и процесса и переписаны по-русски. Оригинальная MIT-лицензия
  сохранена в [licenses/ponytail-MIT.txt](licenses/ponytail-MIT.txt).
- Правила режима упрощённого технического языка в методике редактуры написаны своими словами по мотивам
  ASD-STE100 и ГОСТ Р 58049-2017; тексты этих стандартов и словарь STE не воспроизводятся.
- [Правила компонентных токенов](skills/spydell-ui-design/references/component-tokens.md) опираются на опыт Екатерины
  Ларионовой в дизайн-системе «Сова» и материалы к её [статье о компонентных токенах](https://habr.com/ru/companies/lukit_ru/articles/1078626/).
- [Пробная массовая правка и проверка контента](skills/spydell/references/ux-methods.md#trial-run-for-a-bulk-edit)
  адаптированы из [разбора работы с Figma AI](https://habr.com/ru/companies/lukit_ru/articles/1107522/) Екатерины Ларионовой.
- Навыки Matt Pocock, OpenSpec CLI и PyYAML не включены; их устанавливают из исходных источников.

Новая лицензия для авторских материалов пользователя не назначается.
Сохранение upstream-лицензии относится к соответствующим производным файлам OpenSpec.

## Отображение диаграмм

Дашборд использует локальную сборку [Mermaid 13.0.0](https://www.npmjs.com/package/mermaid/v/13.0.0). [Лицензия MIT](spydell/assets/Mermaid-LICENSE.txt). Файл `spydell/assets/mermaid.min.js.gz` содержит оригинальный `dist/mermaid.min.js` из npm, сжатый `gzip -n -9`. Уведомления о библиотеках сохранены внутри сборки.
