# Reproducible training examples

[Back to the guide](../training-pipelines-and-reproducibility.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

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
