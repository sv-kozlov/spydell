# Пример компонентных токенов кнопки

Условная кнопка `Button`. Имена путей и алиасов иллюстрируют структуру. Для проекта бери его каталог.

| Ось | Значения | Что меняется |
| --- | --- | --- |
| `size` | `s`, `m` | Высота кнопки |
| `variant` | `primary`, `secondary` | Оформление основного и второстепенного действия |
| `state` | `default`, `disabled` | Фон кнопки для выбранного варианта |

| Путь компонентного токена | Ссылка на алиас |
| --- | --- |
| `button.size.s.height` | `{control.height.compact}` |
| `button.size.m.height` | `{control.height.regular}` |
| `button.variant.primary.state.default.background` | `{action.primary.background}` |
| `button.variant.secondary.state.default.background` | `{action.secondary.background}` |
| `button.variant.primary.state.disabled.background` | `{action.disabled.background}` |
| `button.variant.secondary.state.disabled.background` | `{action.disabled.background}` |

Кнопка `m / primary / disabled` берёт высоту из ветки `size.m`, а фон — из `variant.primary.state.disabled`.
Видимость иконки задаётся в контракте слота.
