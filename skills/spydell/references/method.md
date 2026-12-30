# Spydell analysis method

Match the depth of analysis to the decision and the current stage. A concept may include hypotheses. Define the behavior contract after clarification and choose mechanisms after requirements. For product methods, see [planning-methods.md](planning-methods.md). For step-by-step analysis checklists, see [detailed/analysis-checklist.md](detailed/analysis-checklist.md).

## Find the simplest sufficient solution

Minimize the solution while completing the whole change. For each part of an idea, requirement, mechanism or document, stop at the first step that fully meets the need.

1. Is it needed at all? If there is no need, add one line under “Out of scope”. For a vague request, choose the smallest version that achieves the main goal.
2. Does the system, process or project already have a suitable feature, API, component, rule, document or accepted decision?
3. Can a built-in platform capability, standard or existing service solve it? Look for an existing standard (`research`) before inventing a document format or convention.
4. Can a dependency or tool already in use solve it?
5. Would a rule, setting or process change suffice without writing code?
6. Only then add the minimum necessary and explain why the preceding options fell short.

Include everything the change needs to reach, including callers, data, migrations, tests, documents, instructions and QA. Exclude speculative future features.

Always preserve checks at trust boundaries, protection against data loss, security, availability, explicit user requirements, accepted decisions and the behavior contract for retries, concurrency and partial failure.

Record a deliberate simplification and its known limit in the map's “Accepted simplifications” register ([artifacts.md](artifacts.md)). Specify when to reconsider it and add a code comment, `shortcut: <limit>, <when to reconsider>`. Reject shortcuts with no review condition. Apply the same sequence to the process itself when selecting a route ([SKILL.md](../SKILL.md)).

Choose checks using the [test strategy and plan](test-strategy.md).

## Change contract

Clarify what the user's verbs mean. Before choosing an architecture, agree on `actor + input → target selection → ordered actions → observable result` and separately identify what must never happen. “Reset” could mean clearing, replacing, unlinking, deleting an object or revoking access. “Release” does not imply assigning the next item. For every mutation, define the order and postcondition. Check for a missing target, a state already reached, retries, concurrent execution and failure between steps. Keep behavior within the contract.

For target selection, use the [implementation checks](engineering.md#target-selection).

## Mechanisms

Before asking to expand scope, check public APIs, local build extensions, permitted data access, similar solutions in neighboring repositories, the smallest possible addition to the shared API and operational constraints. Distinguish a missing mechanism from one that is prohibited, requires separate permission or has unacceptable side effects. Keep the first solution you find optional. Find known workarounds yourself.

<a id="альтернативы"></a>

## Alternatives

Compare the proposal with the first sufficient option above, leaving things unchanged, and removing or combining an existing element while retaining its function. Before declaring anything redundant or obsolete, find the script, document or decision that created it and establish why. Give each alternative a fair chance.

Before committing to an irreversible decision or one at a module boundary, ask a separate agent without the author's context to find cases where the solution fails. Give it the artifact and contract without the author's arguments. Use `spydell-critic` only on explicit request. Handle findings as review comments.

If every option improves A at the expense of B and even the best trade-off is poor, use [TRIZ](methods/index.md).

## Applied methods

- If the choice depends on interactions between participants, limited resources, delays or feedback, use [systems analysis](methods/index.md).
- If the decision requires tests, metrics and a record of results, use [evaluating usefulness](methods/index.md).
- Success at a lower level (`task → module → process → project → system integration`) does not establish readiness at the next level.
