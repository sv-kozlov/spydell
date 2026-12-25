# One outcome per cycle

Apply Matt Pocock's TDD approach. Take one accepted example, the closest counterexample, and the expected result from a requirement or decision. Before coding, state the public boundary, observable effect, and specific reason you expect the test to fail. Drive the example through the necessary layers. Build the suite one case at a time.

1. Reproduce the case. Compare the observed cause with the prediction. Mark an environment failure before reaching the behavior under test as `blocked`. Prepare the environment, retry, and save both outcomes.
2. If the test already passes, check the data, build, and sensitivity to a known violation. For a bug fix, find an example that distinguishes correct and faulty behavior. For pure refactoring, record the initial passing result for the behavior to preserve.
3. Make the smallest change for this example and repeat the same check. Compare the new outcome with an independent expectation. If a real integration was required, identify the contract behind any test double and what the double leaves unverified. Keep real integration open until exercised.
4. With a passing test, simplify the implementation, check the counterexample, and run regression checks. After fixes, rerun the failing case and affected paths on the new build. Recheck scope after review.

## Entry in the existing log

| Scenario and basis | Data, boundary, effect | Before the change, predicted and actual | Minimal change and actual result | Rerun after review, version, and link | Remaining work |
|---|---|---|---|---|---|
| Repeat a save with the same key | A read after two calls returns one record | Expected and observed two | Added a uniqueness constraint, observed one | Specify the build, retry, and case with two distinct keys | Test a lost response in the test environment |

The example illustrates the entry format. Use observations from the actual run. To support resumption, leave the command, how to restore test data, and the first unconfirmed outcome.
