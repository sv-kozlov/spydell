# Spydell Systems artifacts

Reuse the existing hidden document set for this work. If none exists, follow the [Spydell placement rule](../../../artifacts.md#location) to choose `docs/.spydell/<project-slug>/`, `doc/.spydell/<project-slug>/` or `.spydell/<project-slug>/`. Do not create the legacy `spydell/` path without the dot or duplicate a set found at an older location.

Unless asked to write files, return the result in chat. The sections below describe the requested documents. Do not create or change `map.md` or a separate `research.md`. Send the lead your conclusion and links to existing materials.

## Required document

Create `system-model.md` using this outline.

```markdown
# System model: <name>

## Question, decision and time horizon
## System boundary and levels
## Participants, goals and incentives
## Resources, stocks, flows and capacity
## Bottlenecks, constraints and reserves
## Causal links and confidence
## Feedback, delays and adaptation
## Possible regime shifts
## Critical unknowns
## Conclusion and conditions for reconsideration
```

Add a compact Mermaid diagram if needed. Explain the mechanism, sign of each link, delay and confidence in the text. A web of arrows cannot replace the analysis.

## Conditional documents

For impact analysis, create `transmission-chain.md` using this outline.

```markdown
# Transmission chain: <impact>

## Initial event and triggering conditions
## Transmission channels
## Delays, amplifiers and constraints
## Bottlenecks and cascading effects
## Participant responses and feedback
## Early signals and points where the chain can break
```

For scenario analysis, create `scenarios.md` using this outline.

```markdown
# Scenarios: <system>

## Baseline trajectory without intervention
## Table of assumptions and branching points
## Scenarios
## Thresholds and phase transitions
## Early signals
## New equilibria and recovery
## Decision robust across scenarios
```

Skip a conditional file if its content fits in `system-model.md` without making navigation harder.

## Map and chat

Keep the final answer to the conclusion, confidence, up to three decisive mechanisms, the next step and links.
