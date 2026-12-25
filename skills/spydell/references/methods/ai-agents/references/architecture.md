# Architecture of a controlled agent

## Required controls

- A human-defined goal, a completion condition and a bounded, observable action space.
- A loop of `plan → act → observe → verify externally → correct or stop`.
- Tools with contracts, working memory and rules for keeping it current.
- Independent verification mechanisms, an operator, checkpoints and interruption with escalation.
- Execution isolation, permissions, an action log and recovery.

Self-assessment by the same model can provide a useful signal but does not count as independent verification.

## Data, state and context

- Record the authoritative source of state. Conversation context alone is insufficient.
- Version the instructions, configuration, model and data needed for reproduction.
- Select relevant context before loading it. Specify what to select and how to detect the loss of a critical detail.

## Tools and actions

Distinguish reads, reversible changes and irreversible actions. Apply least privilege, rate limits and budget limits.
For each tool, define inputs, outputs, errors, timeout, retry policy, idempotency and result verification.

Apply one of three controls to each hazardous action or action with external consequences.

- Obtain prior human confirmation.
- Require a technically verifiable condition and a safe automatic limit.
- Prohibit the action at this autonomy level.

## Verification

Match the check to the result. Options include a schema or types, compiler or tests, checksum, invariant, simulation, independent model, specialist or observation in the environment. A successful tool call confirms execution only. The goal and business logic still need verification.

## Errors in long sequences

Early errors can propagate to later steps. The design must include checks at critical boundaries, limits on steps, time and cost, state snapshots, rollback to a confirmed state, safe termination and handoff of exceptions to a human with context intact. See [detailed/architecture-errors.md](detailed/architecture-errors.md) for failure modes.

## Observability and control

Log the goal, inputs, decisions, tool calls, check results, state changes, interventions and outcome. Exclude secrets and personal data. Define degradation signals, stopping thresholds, the incident owner, fallback process and decommissioning procedure.

## Multi-agent system

Add a subagent only for an independent role with a clear contract and a verifiable result. An orchestrator adds routing, context transfer and new failure points while executor errors remain possible. Define authoritative state, subtask ownership, conflict resolution and the final check of the combined result.
