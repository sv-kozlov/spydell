# Data and services

[Choosing a method](index.md)

<a id="модель-данных"></a>

## Data model

If two parties count records differently, define what one instance represents, its identity, relationships and allowed states. Distinguish its identifier from its editable name. Specify the source of reference data, rules for missing values and what happens to references when the object closes.

Test duplicate creation, a change of owner, an obsolete reference value and a forbidden transition. For each invariant, show where the system enforces it, including during concurrent writes. Link the business rule to storage constraints and the observable result.

<a id="доступ-к-данным"></a>

## Data access

For an operation with multiple writes, draw the transaction boundary around a single business outcome. Check who can end the transaction prematurely. Interrupt the operation between writes on an authorized copy and check that no partial state remains.

For a slow read, compare query counts for one row and many rows, inspect the plan at typical volume and check connection wait time and the total limit across instances. For a cache, test expiration and stale reads. Choose a change based on the measured cause. Assess migrations using [version migration](delivery.md#version-migration).

<a id="доставка-события"></a>

## Event delivery

If nobody processes the message, has the consumer received the promised outcome? If not, specify who owns the action, what confirms it and what happens at timeout. Examine the case where the recipient is unavailable. Check that publishing “order accepted” alone does not confirm stock reservation.

If a change produces an event, check the gap between committing data and publishing. One option is to save an outgoing record in the same transaction. On the receiving side, atomically bind the deduplication key to the effect or ensure that unfinished actions can be detected and completed.

Replay the message after a failure before the effect, then after a failure between the effect and acknowledgment. Separately test a late duplicate, out-of-order delivery within a key and an incompatible message. Specify how long duplicates remain detectable, when to isolate failed messages, who investigates and how to verify safe reprocessing.

<a id="наблюдаемость-сервиса"></a>

## Service observability

For an important operation, define the proportion of good outcomes, denominator, window and source of the target level. Distinguish attempts from operations. For requests, compare rate, errors and latency. For resources, compare utilization, saturation and errors.

Follow one test failure from the signal to the trace and log entry across a queue or service boundary. Check that metric labels have bounded cardinality, identifiers do not expose data and the signal leads to a specific action. Compare detection with the actual deterioration in outcomes.

<a id="границы-сервисов"></a>

## Service boundaries

When someone proposes extracting a service, identify the data owner, rules that change together, independent release requirements and tolerance for temporary inconsistency. Compare an in-process application module with a separate process under the same failure scenario.

For each new dependency, say whether the caller can wait and what outcome is acceptable during an outage. Describe the intermediate migration state, how to reconcile data and a measurable condition for removing the old path. If separation requires a shared transaction, show who preserves the invariant.
