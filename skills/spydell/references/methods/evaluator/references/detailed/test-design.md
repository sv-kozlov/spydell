Read this when the project’s AGENTS.md or a request enables the detailed level, when the lead delegates a task marked “read the detailed level”, or when the same gate fails twice.

# Test design and metrics

## Comparison options

Compare against the following options.
- The current process without changes.
- A person or team with the same inputs.
- Conventional deterministic automation.
- An alternative system or configuration.
- Taking no action, if that is a real option.

## Test case types

- Ordinary and most frequent cases.
- Difficult, rare and boundary cases.
- Incomplete or contradictory inputs, or inputs in a changed format.
- Adverse and malicious inputs.
- Dependency failure and degraded operation.
- Repeated runs to assess variability.
- A hidden holdout set excluded from tuning.
- Real cases after the pilot and a regression set of known errors.

Check representativeness across participants, time, environment and consequences of error. Keep training, tuning and final holdout materials separate.

## Additional metrics

- Quality and completeness of the result.
- False positives and false negatives.
- Errors by severity and class.
- Reproducibility of the decision within specified tolerances.
- Time from task definition to a verified result.
- Shares of work that can be checked manually and automatically.
- Time to detect, contain and recover from an error.
