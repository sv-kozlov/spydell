Read this when the project’s AGENTS.md or a request enables the detailed level, when the lead delegates a task marked “read the detailed level”, or when the same gate fails twice.

# Method self-check

## Biases

Check for the following issues.
- Data leakage (test material was used for tuning).
- Sampling bias (the test misses the real distribution).
- Tuning to the test (parameters were chosen after viewing results).
- Evaluator dependence (the same agent creates and evaluates the result).
- False precision (the number of digits misrepresents actual uncertainty).
- Vanity metrics (the metric rises without progress toward the goal).
- Changes to criteria after receiving results.

## Protocol

Record the following before receiving results.
- Sample and test volume.
- System configuration and input version.
- Roles of executor, reviewer and decision owner.
- Order and number of repetitions.
- Tolerances and thresholds.
- Rules for continuing, changing, stopping or expanding.
- Method for analyzing uncertainty.
- How to record deviations from the protocol.

Where possible, have someone other than the developer perform the final evaluation. For an expensive or risky rollout, start with a limited, reversible pilot.

## Interpretation

- Show intervals, ranges and an error breakdown alongside the mean.
- Distinguish statistical detectability from practical value.
- Investigate conflicting results and anomalies before aggregation.
