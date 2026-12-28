# Testing services in Go and Python examples

[Back to the guide](../service-testing.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — Table-driven test (Go)
```go
func TestParse(t *testing.T) {
    tests := []struct {
        name    string
        in      string
        want    Order
        wantErr error
    }{
        {"empty", "", Order{}, ErrEmpty},
        {"valid", `{"id":"a"}`, Order{ID: "a"}, nil},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            got, err := Parse(tt.in)
            if !errors.Is(err, tt.wantErr) {
                t.Fatalf("err = %v, want %v", err, tt.wantErr)
            }
            if got != tt.want {
                t.Errorf("got %+v, want %+v", got, tt.want)
            }
        })
    }
}
```

### Good — TestMain with testcontainers (Go)
```go
func TestMain(m *testing.M) {
    pg, _ := postgres.Run(context.Background(), "postgres:16-alpine",
        postgres.WithDatabase("test"), postgres.WithUsername("test"), postgres.WithPassword("test"),
    )
    defer pg.Terminate(context.Background())
    dsn, _ := pg.ConnectionString(context.Background(), "sslmode=disable")
    os.Setenv("DB_DSN", dsn)
    os.Exit(m.Run())
}
```

### Good — Deterministic time (Go)
```go
type Clock interface { Now() time.Time }
type fakeClock struct{ t time.Time }
func (f *fakeClock) Now() time.Time { return f.t }
// Tests inject fakeClock; production injects realClock.
```

### Bad → Good — Mock for behaviour vs fake (Go)
```go
// Bad: mock couples test to call order
m.EXPECT().Get(gomock.Any(), "a").Return(Order{ID:"a"}, nil)
m.EXPECT().Save(gomock.Any(), gomock.Any()).Return(nil)

// Good: fake checks state
type fakeRepo struct{ orders map[string]Order }
func (f *fakeRepo) Get(_ context.Context, id string) (Order, error) { ... }
```

### Bad → Good — Monkeypatching vs Protocol-based fake (Python)
```python
# Bad: test coupled to import path
@patch("orders.application.service.stripe")
async def test_place_order(mock_stripe): ...

# Good: explicit fake; no patching
class FakePaymentCharger:
    async def charge(self, amount: Decimal, idempotency_key: str) -> str:
        return f"tx_{uuid4()}"

async def test_place_order_saves_and_returns_id() -> None:
    service = OrderService(repo=FakeOrderRepository(), payment=FakePaymentCharger())
    order_id = await service.place(items=["item-1"], currency="USD", total=Decimal("9.99"))
    assert order_id is not None
```

### Good — testcontainers session-scope + rollback (Python)
```python
@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16") as pg:
        yield pg

@pytest.fixture
async def session(engine):
    async with engine.begin() as conn:
        await conn.execute(text("BEGIN"))
        yield async_sessionmaker(bind=conn)()
        await conn.execute(text("ROLLBACK"))
```
