# Документ продуктовых требований. Примеры

[К справочнику](../prd.md) · [Лицензия](../LICENSE.txt)

Фрагменты из исходного руководства на английском. Пометки Good и Bad передают оценку автора примера. Это материал для разбора, включая намеренные ошибки. Код не проверен на вашем проекте. Выбор библиотек, сроки и числа в примерах не задают требований.

### Good — Measurable goal with threshold
"Reduce checkout drop-off from payment step by 15pp within 60 days of launch."
Specific metric, direction, magnitude, time window.

### Bad — Vague goal
"Improve checkout conversion." No baseline, no target, no window. Cannot be evaluated.

### Good — P0 story with AC covering error state
```
AC-001-01: Given user has items in cart, when payment is submitted and card is declined,
then system shows error code PAYMENT_DECLINED with retry option; booking is not created.
```

### Bad — AC without error state
"User can complete checkout." No error paths specified. QA discovers gaps during regression.

### Good — Explicit non-goal
"Out of scope: saved payment methods (separate initiative, requires PCI compliance work)."

### Bad — Missing non-goals
Team adds payment method saving mid-sprint because "it seemed like part of checkout."
Scope doubles. Launch delayed 3 weeks.
