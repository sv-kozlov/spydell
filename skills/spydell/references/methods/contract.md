# Contracts and data exchange

[Choosing a method](index.md)

<a id="договор-api"></a>

## API contract

When a boundary changes, name the consumer, operation, authoritative schema and observable effect. Choose a protocol that fits the exchange constraints. For OpenAPI, distinguish the schema from its presentation in Swagger. For Protobuf, check the source .proto against the client actually in use.

Use a pair of requests to distinguish omission, an empty value and a default value. For errors, specify the machine-readable code, client action and whether a retry is safe. For pagination, test tied sort keys and an insertion between reads. Check for omissions and duplicates against the promised pagination model. You must verify compatibility across [supported versions](../practical-methods.md#contract).

<a id="сопоставление-систем"></a>

## Mapping between systems

Identify who initiates the exchange, who owns each field and when the exchange ends. Map the source, units, precision, time zone, transformation, required status and handling of unknown values. For synchronous calls, allocate the total timeout. For asynchronous calls, specify the acknowledgment and the scope of ordering guarantees.

Send a boundary value and drop the acknowledgment. Establish who retries, when they stop, who investigates exhausted retries and how to reconcile the two systems. For example, check that rounding timestamps to seconds keeps two distinct events separate.

<a id="поток-событий-до-клиента"></a>

## Streaming events to the client

When a screen needs to update without a user request, compare polling, one-way SSE and bidirectional WebSocket against the acceptable delay. Establish who stores the read position, how to detect duplicates and where to get a current snapshot if history is unavailable.

Disconnect after event 7, skip 8, receive 9 twice and then receive the old 7. Compare the result with the source snapshot and check that no visible action repeats. For an incoming webhook, check the gap between recording the event and applying its effect using the [delivery rules](service.md#event-delivery).
