# Spydell AI Agents artifacts

Reuse the existing hidden document set for this work. If none exists, follow the [Spydell placement rule](../../../artifacts.md#location) to choose `docs/.spydell/<project-slug>/`, `doc/.spydell/<project-slug>/` or `.spydell/<project-slug>/`. Do not create the legacy `spydell/` path without the dot or duplicate a set found at an older location.

Unless asked to write files, return the result in chat. The sections below describe the requested documents. Do not create or change `map.md` or a separate `research.md`. Send the lead your conclusion and links to existing materials.

## Feasibility assessment

Create `agent-assessment.md` using this outline.

```markdown
# AI agent assessment: <process>

## Verdict and confidence
## Problem and non-AI baseline
## Level of work and environment
## Options considered
## Suitability gates
## Recommended autonomy level
## Verifiability and human oversight
## Total time, cost and value
## Risks and conditions for reconsideration
## Next reversible step
```

## Design

If an agent is justified, create `agent-design.md` using this outline.

```markdown
# AI agent design: <name>

## Goal, requirements and boundaries
## Environment, role, topology and horizon
## State, memory and data
## Loop and completion condition
## Tools and contracts
## Independent verification mechanisms
## Permissions and hazardous actions
## Checkpoints, interruption and escalation
## Observability and audit
## Retries, rollback and recovery
## Time and cost limits
## Pilot and conditions for increasing autonomy
## Open decisions
```

If the pilot needs a full `evaluation-plan.md`, the lead applies [Evaluating usefulness](../../index.md). If the recommendation is to forgo the agent, skip `agent-design.md`. The assessment and proposed alternative suffice.

Keep the final answer to the verdict, recommended autonomy level, main limitations, next step and links.
