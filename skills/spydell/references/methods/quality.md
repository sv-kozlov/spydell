# Risk-based testing

[Choosing a method](index.md)

<a id="проверка-api-потребителем"></a>

## Consumer API testing

When an API changes, take the smallest real consumer expectation. Test it against a schema-based double and separately against a compatible provider. Check permissions, boundary values, unknown fields, a missing required value, the machine-readable error code and the effect of rejection.

Send a syntactically valid message with the wrong unit or a new enum value. Show that the check detects the semantic mismatch. Save the schema version, both parties, the request, the read result and the observable effect. Mark schema-only checks without a provider separately.

<a id="исследовательская-сессия"></a>

## Exploratory testing session

If risks remain after listing scenarios, define one question, the time available and a sign of failure. Choose a dimension to explore from structure, functions, data, environment, operations or time. Vary one factor, then explore combinations.

For example, interrupt submission by navigating back, then repeat while switching networks. Record the sequence, observation and conjecture separately. At the end, list defects found, boundaries checked, untested branches and the next question. Turn a reproducible failure into a regression case.

<a id="нагрузочная-проверка"></a>

## Load testing

If the decision depends on throughput, first specify the load, request mix, data volume, warm-up, duration and agreed stopping conditions for an authorized test environment. Separate normal load, spikes, sustained operation and recovery.

Compare target and achieved throughput, latency percentiles, errors, queue length and resource saturation over the same interval. Check the load generator itself and how it counts timeouts. Change one factor and repeat. State what limited throughput and whether the system returned to baseline.
