# Spydell Evaluator artifacts

Reuse the existing hidden document set for this work. If none exists, follow the [Spydell placement rule](../../../artifacts.md#location) to choose `docs/.spydell/<project-slug>/`, `doc/.spydell/<project-slug>/` or `.spydell/<project-slug>/`. Do not create the legacy `spydell/` path without the dot or duplicate a set found at an older location.

Unless asked to write files, return the result in chat. The sections below describe the requested documents. Do not create or change `map.md` or a separate `research.md`. Send the lead your conclusion and links to existing materials.

## Design

During design, create `evaluation-plan.md` using this outline.

```markdown
# Evaluation plan: <subject>

## Decision the evaluation supports
## Subject, level and boundaries
## Requirements and testable hypotheses
## Baseline and comparison options
## Test set and data
## Metrics and tolerances
## Total cost and time to result
## Reliability, errors and recovery
## Protocol and roles
## Rules for continuing, changing and stopping
## Methodological risks
## Unknowns
```

Omit irrelevant subsections. If a decisive field is empty, mark it as unknown and specify how to obtain the missing information.

## Review of an existing method

For a review, create `evaluation-review.md` using this outline. Rewriting the original plan requires a separate request.

```markdown
# Evaluation method review: <subject>

## Verdict and scope of applicability
## Decision under consideration and source of the method
## What the method actually tests
## Traceability of requirements and metrics
## Baseline, sample and protocol
## Biases, leakage and opportunities to tune to the test
## Adequacy of thresholds and decision rules
## Material gaps and minimal corrections
## Conditions for reconsideration
```

## Interpretation of results

When observations are available or the user requests interpretation, create `evaluation-results.md` separately from the plan.

```markdown
# Evaluation results: <subject>

## Verdict and scope of applicability
## Protocol actually followed
## Deviations from the plan
## Results and uncertainty
## Error breakdown
## Time, cost and human intervention
## Failures and recovery
## Limitations
## Conditions for reconsideration
```

For participant observations, use a short finding card in “Results and uncertainty” with the following fields.

- Task and step where the difficulty arose.
- What participants did and how many of those attempting the task exhibited this behavior (n out of N).
- Task outcome, assistance needed and link to an anonymized observation record.
- Decision supported by the observation and what remains to be checked.

The frequency on the card applies to participants in this test. Generalizing to the whole audience requires justification.

Do not rewrite the plan after receiving data to make new criteria look predetermined.

If no prior plan existed, do not invent one retroactively. Reconstruct the actual protocol in `evaluation-results.md`, clearly marking unknowns and criteria chosen after observing results.

## Map and chat

Keep the final answer to the verdict, confidence, main limitations, next step and links.
