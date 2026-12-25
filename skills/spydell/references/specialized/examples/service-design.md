# Service boundaries in Go and Python examples

[Back to the guide](../service-design.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — Consumer-side interface (Go)
```go
// internal/order: consumer defines what it needs
type PaymentCharger interface {
    Charge(ctx context.Context, amount Money) (TxID, error)
}
// internal/payment: provider exports a concrete type only
type StripeClient struct{}
func (c *StripeClient) Charge(ctx context.Context, amount order.Money) (order.TxID, error) { ... }
```

### Bad → Good — Transport leak (Go)
```go
// Bad: HTTP knowledge in service layer
return errors.New(`{"code":400,"msg":"bad"}`)

// Good: domain error; transport code only in the handler
return fmt.Errorf("create: %w", ErrInvalidInput)
// handler/error.go — the only place that maps to HTTP status
```

### Bad → Good — Error classification (Go)
```go
// Bad: string compare — brittle, breaks on driver upgrade
if strings.Contains(err.Error(), "no rows") { ... }

// Good: errors.Is for sentinels, errors.As for typed errors
if errors.Is(err, sql.ErrNoRows) {
    return fmt.Errorf("order %s: %w", id, ErrNotFound)
}
var ve *ValidationError
if errors.As(err, &ve) { respondValidation(w, ve) }
```

### Good — Graceful shutdown (Go)
```go
g, gctx := errgroup.WithContext(ctx)
g.Go(func() error { return s.consume(gctx) })
g.Go(func() error { return s.publish(gctx) })
return g.Wait()
// On shutdown: cancel root ctx → errgroup cancels both → Wait returns first error
```

### Bad → Good — Infrastructure in application layer (Python)
```python
# Bad: SQLAlchemy leaks into application
from infrastructure.db import SessionLocal
class OrderService:
    def __init__(self) -> None:
        self._session = SessionLocal()

# Good: application depends only on Protocol
class OrderRepository(Protocol):
    async def get(self, order_id: OrderID) -> Order | None: ...
class OrderService:
    def __init__(self, repo: OrderRepository) -> None: ...
```

### Bad → Good — Pydantic as domain entity (Python)
```python
# Bad: domain imports Pydantic; swapping serialisers requires domain rewrite
class Order(BaseModel): ...

# Good: plain dataclass in domain; Pydantic only at transport
@dataclass(frozen=True)
class Order: ...
class PlaceOrderRequest(BaseModel): ...  # api/schemas.py only
```

### Good — Re-raise CancelledError (Python)
```python
async def process_job(job: Job) -> None:
    try:
        await job.execute()
    except asyncio.CancelledError:
        await job.rollback()
        raise  # MUST re-raise — swallowing it stalls shutdown
```

### Good — mypy --strict with per-module opt-out (Python)
```toml
[tool.mypy]
strict = true
ignore_missing_imports = false

[[tool.mypy.overrides]]
module = ["legacy_module.*"]
ignore_errors = true  # comment: legacy, migrate by Q3
```
Never `ignore_missing_imports = true` globally — hides real type errors in your own code.
