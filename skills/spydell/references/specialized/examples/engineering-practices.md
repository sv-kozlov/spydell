# Engineering practices and review examples

[Back to the guide](../engineering-practices.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — Intent-tagged review
```
must: nil pointer dereference on line 47 if response.Body is nil.
should: extract into a helper; same logic in OrderHandler.
question: why batch size 50? if not measured, 200 may reduce round trips.
praise: table-driven test structure is exactly what we want.
```

### Good — DoD with observable criteria
```
[ ] Unit tests: all new branches covered, CI gate green.
[ ] Metrics: new endpoint has rate, error, and duration metrics.
[ ] Feature flag: changes affecting >5% of traffic are behind a flag with cleanup issue filed.
```

### Bad — Advisory gate blocks
Integration tests are flaky. Engineers click override reflexively. The gate is theatrical.

### Good — Recurring pattern captured as standard
Same `fmt.Errorf` wrapping comment appears on 8 PRs → ADR-0015: "all service boundary calls wrap errors with `%w`". The review comment is retired; the next PR cites the ADR.

### Bad — Tech lead as single reviewer
Every PR needs Tech Lead approval. Five-person team, one review queue, one point of failure for delivery pace.

### Good — Observability standard per change type
"New REST endpoint: add histogram `request_duration_seconds{method, route, status_class}`, OTel span on critical path, INFO log at entry with `request_id`."
The next engineer adding an endpoint knows exactly what to add without asking.
