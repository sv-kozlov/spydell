# Testing services in Go and Python

[Choose a method](../methods/index.md)

You need reproducible checks involving time, a database, or an external dependency.

For pure logic, use a table of inputs and expected outcomes. Inject a clock, a randomness source, and a controllable dependency implementation. Test a real transaction on an isolated instance of the required database. In Go, check cleanup after TestMain and look for races. In pytest, check fixture scope and state reset between tests.

**Check.** Repeat the checks in a different order. Trigger a timeout, a conflict, and a write failure. If a check still passes after removal of the effect under test, reconsider what the check observes.

See [examples and counterexamples](examples/service-testing.md) from the source materials. Check assumptions and library versions against the project.
