# Постановка задачи ML и выборка. Примеры

[К справочнику](../ml-problem-framing-and-data-design.md) · [Лицензия](../LICENSE.txt)

Фрагменты из исходного руководства на английском. Пометки Good и Bad передают оценку автора примера. Это материал для разбора, включая намеренные ошибки. Код не проверен на вашем проекте. Выбор библиотек, сроки и числа в примерах не задают требований.

### Good — Metric aligned with product outcome

```
Product goal: reduce false-positive fraud blocks (currently blocking 2% of valid transactions).
ML task: binary classification, predict fraudulent transaction.
Primary metric: precision at fixed recall ≥ 0.90 (accept missing some fraud to avoid blocking users).
Secondary: AUC-ROC for model comparison.
Calibration check: reliability diagram on hold-out set.
```

### Bad — Accuracy on imbalanced data

```
Dataset: 98% legitimate, 2% fraud.
Metric: accuracy.
Result: model predicts "legitimate" for everything → 98% accuracy, zero fraud caught.
```

### Good — Temporal split

```
Train: 2023-01 to 2024-06
Val:   2024-07 to 2024-09  (gap to avoid concurrent-event leakage)
Test:  2024-10 to 2024-12
```

### Bad — Random split on temporal data

```python
X_train, X_test = train_test_split(df, test_size=0.2, random_state=42)
```

Future rows appear in train; offline AUC is inflated; production performance is worse.

### Good — Leakage risk annotation in schema

```
feature: is_first_order        # OK — historical orders only
feature: delivery_time_minutes # RISK: computed after order completion; label is "refund requested"
feature: support_ticket_count  # RISK: tickets opened after the event we predict
```

Risky features are flagged before engineering begins, not discovered after a suspiciously high AUC.
