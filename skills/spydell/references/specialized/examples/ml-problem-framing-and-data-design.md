# ML problem framing and sampling examples

[Back to the guide](../ml-problem-framing-and-data-design.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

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
