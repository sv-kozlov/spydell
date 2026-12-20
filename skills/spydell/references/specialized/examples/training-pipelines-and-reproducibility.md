# Воспроизводимое обучение. Примеры

[К справочнику](../training-pipelines-and-reproducibility.md) · [Лицензия](../LICENSE.txt)

Фрагменты из исходного руководства на английском. Пометки Good и Bad передают оценку автора примера. Это материал для разбора, включая намеренные ошибки. Код не проверен на вашем проекте. Выбор библиотек, сроки и числа в примерах не задают требований.

### Good — Parametrized script with quality gate

```python
def train(cfg: dict):
    np.random.seed(cfg["seed"])
    X_train, y_train = load_data(cfg["data"]["train_path"])
    X_val,   y_val   = load_data(cfg["data"]["val_path"])
    model = GradientBoostingClassifier(
        n_estimators=cfg["model"]["n_estimators"],
        random_state=cfg["seed"],
    )
    with mlflow.start_run():
        mlflow.log_params(cfg["model"])
        mlflow.log_param("data_version", cfg["data"]["version"])
        model.fit(X_train, y_train)
        auc = roc_auc_score(y_val, model.predict_proba(X_val)[:, 1])
        mlflow.log_metric("auc_val", auc)
        if auc < cfg["quality_gate"]["min_auc"]:
            raise ValueError(f"AUC {auc:.4f} below gate {cfg['quality_gate']['min_auc']}")
        mlflow.sklearn.log_model(model, artifact_path="model")
```

### Bad — Hardcoded notebook converted to script

```python
df = pd.read_csv("/home/user/data/my_data_v3_final.csv")
model = GradientBoostingClassifier(n_estimators=500)
model.fit(df.drop("label", axis=1), df["label"])
print("AUC:", 0.87)   # hardcoded
```

No config, no logging, no quality gate, no reproducibility.

### Good — CI job with quality gate

```yaml
jobs:
  train:
    steps:
      - run: python train.py --config config/prod.yaml
        env:
          MLFLOW_TRACKING_URI: ${{ secrets.MLFLOW_URI }}
```

CI fails if quality gate is not met. No bad model reaches the registry.
