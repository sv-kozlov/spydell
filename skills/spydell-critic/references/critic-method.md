# Spydell Critic method

See [detailed/attack-protocol.md](detailed/attack-protocol.md) for challenge and test checklists.

## 1. Strengthen the case

Formulate the strongest version of the proposal. Cover the problem, who faces it, the mechanism, evidence, and acknowledged limits. Challenge only this version.

## 2. Try to disprove it

Examine the most decisive points in [detailed/attack-protocol.md](detailed/attack-protocol.md). For AI and automation, also check actual human review capacity, retention of critical skills, independent grounding in reality, synthetic data provenance, diversity of search, and recovery without the tool. Keep catastrophic scenarios distinct from forecasts.

## 3. Apply rigorous tests

Choose only tests that could change the decision. See the methods in [detailed/attack-protocol.md](detailed/attack-protocol.md).

## 4. Classify findings

- **Fatal defect** — defeats the goal or makes the proposal unviable under reasonable conditions, with no proportionate repair in scope.
- **Material defect** — could change the decision and requires new evidence, a decision, or rework.
- **Fixable defect** — has a clear local repair and leaves the core design intact.
- **Missing information** — evidence is insufficient to draw a conclusion. Keep this separate from defects in the idea.

For each material finding, give a testable claim, supporting grounds or reasoning that disproves it, consequences, triggering conditions, what would confirm or resolve the issue, and the smallest repair if one exists.

Before classifying a defect as fatal, check proportionate repairs within the authorized scope. Treat an unfamiliar or unexplored workaround as missing information. It cannot establish impossibility.

## 5. Develop repairs

For each fatal or material defect, consider only the applicable options in this sequence.

1. **Local repair** — specify a change that preserves the goal, scope, and permitted mechanisms. If two properties conflict (fixing A breaks B), apply [TRIZ](../../spydell/references/methods/index.md) before expanding scope.
2. **Minimal expansion** — identify the smallest change to the API, architecture, process, or permissions.
3. **Risk acceptance** — define operational constraints, monitoring, and an owner for the residual risk.

For each option, identify the invariant restored, exact mechanism, authority required, side effects, residual risk, and check. Look in the actual environment for built-in APIs, local extensions, permitted data operations, and nearby implementations. Describe the mechanism concretely. Phrases like “make it atomic” or “add a check” need a contract.

If asked only for a refutation, at least indicate whether a plausible class of repairs exists.

## 6. Structure of `critique.md`

```markdown
# Critical assessment of <title>

## Verdict
<Category, confidence, decisive grounds, and conditions for reconsideration.>

## Strongest version of the proposal
## Fatal defects
## Material defects
## Fixable defects
## Missing information
## Counterhypotheses and failure scenarios
## Critical assumptions and decision thresholds
## Minimal repair or verification plan
## What withstood scrutiny
```

Omit empty sections. Identify what withstood scrutiny.
