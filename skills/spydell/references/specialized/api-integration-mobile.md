# Mobile app network client

[Choose a method](../methods/index.md)

Several requests lose authorization or connectivity at the same time.

Distinguish network loss, timeout, explicit rejection, session expiration, and an unknown write outcome. Coordinate authorization refresh within one session. Retry only permitted operations within the overall deadline, with a retry limit and jitter.

**Check.** Simulate two concurrent failures, sign-out during refresh, and request cancellation. Verify that old data stayed out of the new session, waiting ended, and one operation did not produce two effects.

See [examples and counterexamples](examples/api-integration-mobile.md) from the source materials. Check assumptions and library versions against the project.
