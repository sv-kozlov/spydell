# TypeScript types and boundaries

[Choose a method](../methods/index.md)

The shared API schema diverges from client types, or a screen allows an impossible combination of states.

Check generation against the schema version. Validate external data at runtime, then explicitly map it to the domain model. Represent states as a discriminated union. When tightening strictness, check indexed access, omitted fields, and explicit undefined values.

**Check.** Change the test schema and verify that the mismatch is detected. Supply an unknown value, an omitted field, and null. Confirm that the error stays at the input boundary and the screen retains a valid state.

See [examples and counterexamples](examples/typescript-and-quality.md) from the source materials. Check assumptions and library versions against the project.
