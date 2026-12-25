# Contract profile

For stand-alone agreement on a contract, specify the boundary owner, participants, target version, operations and permissions, data semantics and units, errors, retries, examples, and limits of verification. A first release with no predecessor can be accepted on the description and examples. Checks of the actual parties remain open. Editing the machine-readable source, generation, development on either side, and publication each require a corresponding assignment.

## Source

Find the accepted behavior rule and the editable, versioned source of the format. Trace the direction of generation. If code, export, and example disagree, show the discrepancy and establish the source and revision before editing. Update derived files through the standard generation process. If the governing rule is unavailable, limit conclusions to observations.

- **HTTP.** From Swagger UI, trace the loaded OpenAPI or Swagger document back to its original source. Check the address, method, access, required fields, body, statuses, and errors against examples. An updated page confirms only the rendering.
- **Protobuf.** Check the fully qualified message name, field numbers, types and names, presence, and enums against the source `.proto` files. Verify that a new receiver can read old bytes. Keep removed field numbers in `reserved`. Reusing a number can change the meaning of an old value even when decoding succeeds.
- **Events.** Check [what the receiver must do](methods/service.md#event-delivery).
- **Multiple representations.** Check conversion in both directions using the same examples. For JSON, separately compare names, omission, empty values and `null`, enums, and error codes.

## Updating

Identify the baseline version, owners, and consumer versions. For each client-provider pair during release and rollback, give evidence or gaps separately for format, client code behavior, and semantics. Examples include an old request missing a newly required field and a delay of `30` in seconds versus milliseconds with the same data type.

Agree on transition order before dependent changes. Find the first step after which rollback would require data or client changes. Before that step, test the new client against the old server or justify excluding the pair and describe recovery. Give a verifiable condition for retiring the old version. Keep it supported while consumers remain unknown or required pairs remain untested. A single repository cannot establish completeness.
