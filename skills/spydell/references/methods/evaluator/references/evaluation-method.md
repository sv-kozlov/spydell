# Evaluation method

## 1. Decision and unit of outcome

Start with the decision to launch, continue, expand, adjust, stop or choose an option.
Identify the level along the sequence `response or action → task → module → repeatable process → project → integrated system`.

The unit of outcome is work brought to practical use. Success at individual steps cannot establish success across a dependent sequence.

Distinguish **compliance testing** (did the system meet the specification?) from **usefulness testing** (did it solve the real problem?).

## 2. Traceability

`need → requirement → hypothesis → metric → test case → evidence → decision rule`.

Mark any missing link. Use a proxy metric only when you can explain its connection to the final outcome and the risk of divergence.

## 3. Baseline and comparison

Record the baseline before intervention. See [detailed/test-design.md](detailed/test-design.md) for comparison options.

## 4. Test set

Cover common, boundary, adverse and repeated cases. Include a hidden holdout set. See [detailed/test-design.md](detailed/test-design.md) for the full list of case types.

## 5. Outcome metrics

Start with the share of tasks ready for practical use under predefined criteria. Add the following measures.
- Share of results accepted without corrections.
- Frequency of interventions and escalations to a human.
- Irreversible actions, constraint violations and missed stops.
- Quality maintained as data, environment and requirements drift.

Define acceptable variability for probabilistic systems instead of requiring identical text. See [detailed/test-design.md](detailed/test-design.md) for additional metrics.

## 6. Total cost

Calculate the cost of completed, verified work. Include formalizing the task, collecting and preparing context, computation, tools and external services, waiting time, integration and maintenance, retries, automated and manual verification, corrections, incident handling and recovery, and keeping tests current as the environment changes.

Compare time and cost **to an acceptable, verified outcome**. The speed of one step can mislead. A weaker option may be more economical if its result is cheap to verify and correct.

## 7. Reliability across dependent steps

Measure success across the entire sequence of dependent steps. Reserve step-level metrics for diagnosis and retain the final outcome metric.

Assess each of the following separately.
- Probability of a silent error.
- Ability of the verification mechanism to detect it.
- Propagation of the error to subsequent steps.
- Containment and return to the last correct state.
- Residual risk after retries and checks.

## 8. Protocol

Before receiving results, record the configuration, roles, tolerances, thresholds and rules for continuing, changing or stopping. See the checklist in [detailed/selfcheck.md](detailed/selfcheck.md).

## 9. Interpretation

- Keep conclusions within the sample, environment, time and level of work observed.
- Flag any metric improvement accompanied by higher cost, greater risk or worse performance against the final goal.
- Specify the information and thresholds that would change the conclusion.

## Product measurements and wave outcomes

Before interpretation, define success, failure and an inconclusive result. For each, specify how much data suffices and what to do next. Qualitative discovery need not take the form of an A/B test.

Record the fields in [detailed/product-metrics.md](detailed/product-metrics.md) for each material metric. Check whether a proxy can improve while value declines. Check sensitivity, lag and guardrails for quality and cost. Check randomization and sample ratio mismatch only for experimental designs.

After a wave, check for changes in event meaning, denominator, source or composition of observations. Earlier measurements cannot confirm a new outcome without evidence of comparability. User QA establishes observable behavior in tested cases. A causal product effect requires separate evidence. Existing or manual observations can suffice without new telemetry infrastructure.
