# Пример компонентных токенов кнопки

Условная кнопка `Button`. Имена путей и алиасов иллюстрируют структуру. Для проекта бери его каталог.

| Ось | Значения | Что меняется |
| --- | --- | --- |
| `size` | `s`, `m` | Высота кнопки |
| `variant` | `primary`, `secondary` | Оформление основного и второстепенного действия |
| `state` | `default`, `disabled` | Переопределение фона для недоступной кнопки |

Пример полного JSON для проекта с полями `value`, `type` и `description`.

```json
{
  "button": {
    "size": {
      "s": {
        "height": { "value": "{control.height.compact}", "type": "sizing", "description": "Высота компактной кнопки" }
      },
      "m": {
        "height": { "value": "{control.height.regular}", "type": "sizing", "description": "Высота обычной кнопки" }
      }
    },
    "variant": {
      "primary": {
        "background": { "value": "{action.primary.background}", "type": "color", "description": "Фон основного действия" }
      },
      "secondary": {
        "background": { "value": "{action.secondary.background}", "type": "color", "description": "Фон второстепенного действия" }
      }
    },
    "state": {
      "disabled": {
        "background": { "value": "{action.disabled.background}", "type": "color", "description": "Фон недоступного действия" }
      }
    }
  }
}
```

Сборщик берёт высоту по `size`. В состоянии `default` фон задаёт `variant`. В состоянии `disabled` общий токен
заменяет фон обоих вариантов. Так, `m / primary / disabled` получает высоту из `size.m` и фон из `state.disabled`.
Видимость иконки задаётся в контракте слота. Ширина, которая зависит от текста, остаётся правилом компоновки.

Если у недоступных кнопок разные фоны, перенеси переопределение в каждый вариант, например
`button.variant.primary.state.disabled.background` и `button.variant.secondary.state.disabled.background`.
