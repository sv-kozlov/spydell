# Detailed level: analysis checklist

Read this when the project’s AGENTS.md or a request enables the detailed level, when the lead delegates a task
marked “read the detailed level”, or when the same analysis gate fails twice.

## Decomposition

- Separate the observed problem from a preselected solution.
- Record the current state and trajectory without intervention.
- Name the participants, desired change, horizon, scope and constraints.
- Break the problem down into outcome → changes → mechanisms → actions → dependencies. Each lower level must serve the one above it.

## Claims

Classify each decisive claim as a fact, causal inference, forecast, estimate, constraint, assumption or decision.
Record the source, freshness, scope of applicability, confidence, impact on the decision and verification method.
Mark an agent’s inference separately.

## Causal model

Frame the hypothesis as `input → mechanism → immediate result → final effect`. For each transition, identify evidence,
conditions, competing explanations, confounders and an observation that would disprove it. State the model boundary.

## Data and scale

- Check provenance, completeness, period, units, definitions, comparability, selection bias, outliers and leakage.
- Normalize only under an explicit rule.
- Break an aggregate down into components and their contributions. Distinguish stock from flow, capacity from utilization and local speed from the final outcome.
- Separate persistent factors from seasonality, one-time effects and a low baseline. Check denominators and aggregation levels.

## Uncertainty and risks

- Give ranges and scenarios in place of point estimates. Identify the threshold at which the choice changes.
- Turn each unknown into a question, research task, prototype or experiment.
- Describe a risk as an “event → mechanism → consequence” scenario. Include probability, severity, early signal, prevention,
  fallback plan and owner. Check boundary values, dependency failure, cascades and cases where the metric improves while the outcome worsens.

## Reality check

`hypothesis → signal → measurement method → deadline → threshold → continue / change / stop / roll back`.
Prefer a cheap, reversible prototype or pilot.

## Self-check

- The decision addresses the original problem. Each material requirement traces to a need and a check.
- Intermediate and final outcomes remain distinct. The conclusion stays within what the examples support.
- What must be true for the recommendation to hold, and what would trigger reconsideration?

## Registers

Use tables when they improve traceability. Suggested fields include claim / type / basis / confidence / impact / verification,
assumption / range / threshold, risk / probability / signal / plan / owner, alternative / criteria / reason for choice,
and hypothesis / metric / target / deadline / decision rule.
