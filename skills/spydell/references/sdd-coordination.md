# Coordinating Spydell, Wayfinder, and OpenSpec

Use this protocol to move from analysis to development on the full route and to hand off to OpenSpec on the spec route
(see [SKILL.md](../SKILL.md) for routes). When engaging another skill, read its current `SKILL.md`.
For a cross-repository slice or shared contract, follow [multi-repo.md](multi-repo.md).

## Layers

| Layer | Responsibility | Outside its role |
|---|---|---|
| Spydell | Problem, research, options, coherent requirements or RFC | Replacing native OpenSpec state |
| Wayfinder | Recording decisions, their dependencies, and destination boundaries | Research storage, specification, backlog |
| OpenSpec | Normative change contract covering capabilities, requirements, scenarios, design, and tasks | Research or implicit product decisions |
| Implementation | Code, tests, evidence, and conformance to artifacts | Silently changing the intent |

Give each fact, decision, and requirement one canonical home. Elsewhere, state the consequence and link to it.

## Related skills

- Use `spydell-grilling` for material user choices and experience only the user can supply.
- Use `spydell-interviewer` for [conducting the conversation and analyzing responses](../../spydell-interviewer/SKILL.md).
- For terms and boundaries, follow the [specification language guide](language.md).
- Use `research` in the background for facts that can be established. Without a project convention, record them in the set's `research.md`.
  Keep research conclusions separate from user decisions.
- Use `prototype` when the decision requires an inexpensive tangible example. Keep the prototype separate from implementation.
  Record the question and verdict in a commit on a throwaway branch or a line in the map.
- Use `spydell-critic` on explicit request. A finding becomes a requirement only after a user decision.
- Apply [value assessment, systems analysis, and agent system design](methods/index.md) within the chosen action.
- Apply [TRIZ](methods/index.md) when the choice comes down to a trade-off between two properties. Concepts become requirements only after a user decision.
- Use OpenSpec skills once decisions are ready or to edit an existing change. Leave CLI procedures to those skills.
- Use a specialist skill for implementation and [select review skills](../../../docs/reader.md#review-skill-selection) to check the result. Assess code quality and conformance to OpenSpec artifacts separately.

## Wayfinder

Suggest Wayfinder only if decisions must wait beyond the session for people, data, or prototypes,
if several participants decide asynchronously, if the project needs a decision log in its tracker,
or if the owner already manages the initiative in Wayfinder. Skip the suggestion for small or clear changes when
the session and `map.md` suffice. Also skip it if the project has no tracker and the owner has not asked. Suggest it once, identifying the
trigger and what would change. After a refusal, keep decisions in `map.md` and raise it again only on new grounds.
If Wayfinder is unavailable, keep it optional.

The user invokes Wayfinder (`/wayfinder`, `$wayfinder`). Never construct its map manually from its `SKILL.md`. Hand off
the destination and boundaries, confirmed facts with links, accepted decisions, open frontier with dependencies, and exclusions.
While Wayfinder is active, the closed card is the canonical record of the choice. Link to it from `map.md` and omit a duplicate
`decisions/*.md` entry. After closing the frontier, consolidate Spydell documents into a coherent contract and mark earlier
conflicting recommendations as superseded.

## Slice handoff

Hand off only the agreed slice of the next wave to OpenSpec. In the proposal, record the source and revision, epic and
slice IDs, requirements, decisions, predecessors, readiness conditions, shared capabilities, and deferred scope.
These fields belong in the document, outside CLI metadata. Distinguish baseline specs from behavior expected of active
changes. A predecessor file alone cannot prove implementation.

Resolve blocking product choices before handing a slice to OpenSpec. For a dependent next wave, a provisional change
may include a proposal and draft specs marked “provisional”, without tasks. Wait to apply until the predecessor is accepted
and the specs are reviewed. Use `spydell-spec` for [package preparation](preparation.md) and [tasks](tickets.md).
Honor an explicit choice of a built-in skill.

The handoff gate requires a defined purpose and observable success, a confirmed behavior contract, closed blocking decisions
or explicitly accepted assumptions, facts separated from decisions, and consistent, testable requirements with acceptance
criteria. Establish non-goals, failure, retry, concurrency, partial state, and rollout as applicable. If the gate fails,
continue in Spydell or Wayfinder. Never conceal an unresolved choice by generating artifacts. If a product choice arises
while drafting specs, ask the user immediately and leave it open pending their answer.

## Checking the package before implementation

Before the check, compare the cited inputs and predecessor contracts with their current state, including changes absent
from the recorded revision. Assess discrepancies by their impact on the slice and revisit affected artifacts and checks.
An unconfirmed input or material open conflict leaves the baseline unready. Unrelated changes alone do not block the slice.

Check [readiness](execution.md) and the [independent assessment](../../spydell-spec-review/SKILL.md) against the final revision.

## Traceability across layers

`need → capability → requirement → scenario → design decision → task → test/evidence`. The proposal explains why and what,
leaving research elsewhere. Specs define observable behavior and boundary scenarios. Keep rationale in Spydell or Wayfinder.
Design describes the mechanism and links to its basis without repeating scenarios. Tasks define verifiable steps and exclude
pending decisions. Preserve stable IDs. Before implementation, ensure links lead to every nontrivial decision, requirement,
scenario, task, and accepted risk.

## Sources of truth

Before OpenSpec, use the latest explicit user decision, then the closed Wayfinder card, then the final Spydell document,
in that order. Research and critique cannot override a later decision. Once OpenSpec is ready, active artifacts define the contract.

- For a wording clarification, update artifacts consistently.
- For a new material choice or scope change, stop implementation, return the question to the user or Wayfinder, then synchronize.
- For a new technical fact with no behavior change, update evidence or design.
- For an implementation defect, fix the code and tests. Preserve the specification.

Resolve contradictions between canonical documents.
For document updates after design changes, follow the [UX/UI guide](ux-design.md#updating-documents-when-the-design-changes).

## Implementation and archiving

Use [spydell-implement](../../spydell-implement/SKILL.md) for execution and [spydell-verify](../../spydell-verify/SKILL.md) for verification. The lead separately checks [completion conditions](finish.md).
