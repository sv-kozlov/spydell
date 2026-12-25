# Model serving and inference examples

[Back to the guide](../model-serving-and-inference.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — FastAPI with model loaded once and input validated

```python
MODEL = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global MODEL
    MODEL = mlflow.sklearn.load_model("models:/fraud-detector/Production")
    yield

app = FastAPI(lifespan=lifespan)

class PredictRequest(BaseModel):
    amount: float
    tenure_days: int
    category: str

    @validator("amount")
    def amount_positive(cls, v):
        if v <= 0: raise ValueError("amount must be positive")
        return v

@app.post("/predict")
def predict(req: PredictRequest):
    X = np.array([[req.amount, req.tenure_days]])
    prob = float(MODEL.predict_proba(X)[0, 1])
    return {"fraud_probability": prob, "model_version": "fraud-detector/Production"}
```

### Bad — Per-request model load, no validation

```python
@app.post("/predict")
def predict(data: dict):
    model = joblib.load("model.pkl")   # loaded on every request
    return {"prob": model.predict_proba([[data["amount"]]])[0, 1]}
```

### Good — Vectorized batch inference

```python
for chunk in pd.read_parquet("s3://data/scoring/", chunksize=50_000):
    probs = model.predict_proba(chunk[feature_cols])[:, 1]
    chunk["churn_prob"] = probs
    chunk["model_version"] = "churn-predictor/Production"
```

### Bad — Row-by-row loop

```python
for _, row in df.iterrows():
    pred = model.predict([row[feature_cols].values])[0]
```

10×–100× slower than vectorized inference. Unacceptable for millions of rows.

### Good — ONNX export for cross-runtime serving

```python
torch.onnx.export(model, dummy_input, "model.onnx",
    input_names=["features"], output_names=["logits"],
    dynamic_axes={"features": {0: "batch_size"}, "logits": {0: "batch_size"}},
    opset_version=17)
```
ONNX model runs in Go/Java/C++ without a Python dependency.
