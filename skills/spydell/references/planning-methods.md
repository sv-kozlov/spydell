# Methods for progressive refinement

Read the section for the current level. For step-by-step checklists, see [detailed/requirements-guide.md](detailed/requirements-guide.md).

When testing a hypothesis or looking for a counterexample, choose the relevant section of [practical methods](practical-methods.md).

## From idea to aspects

Distinguish the symptom, hypothesized cause, need, expected outcome and proposed solution.
For each aspect, trace what is known → what choice remains open → what it affects → what it depends on → when an answer is needed.
A deferred technical area does not block the concept. In each scenario, distinguish the business process, system behavior
and what the person does in the interface.

<a id="требования-и-правила"></a>

## Requirements and rules

Clarify and standardize the meaning of a stakeholder’s wish before treating it as a requirement. Mark facts, assumptions, conflicts and decisions separately.

```text
ID / state / source and revision
Need or goal
Actor, trigger, precondition
Required observable behavior
Main path, alternatives and exceptions
Postconditions and acceptance criterion
Decisions, constraints and dependencies
Linked epic/change/scenario and evidence as they become available
```

Never invent field values. For a small task, one paragraph covering the same points suffices. Keep the ID stable when reordering
epics or moving a wave. Separate the rule from the goal, step and implementation. Use a decision table for complex choices.

| Condition | Result | Exception or priority | Example / counterexample | Decision source |
| --- | --- | --- | --- | --- |

Row order does not resolve conflicts. A decision table alone does not justify a rules engine.
For a quality requirement, specify the flow or operation, conditions, observable outcome and verification method. Set a threshold, load and measurement
window only with a basis or a decision. Never invent an SLA. An unverifiable commitment is an open risk.
A required outcome leaves the choice of cache, queue or database open.

## Types of outcome verification

Distinguish business acceptance, system acceptance (contract, states, permissions, errors), QA (what ran, on which build,
with what result) and impact measurement. Acceptance criteria still need test cases. A plan provides no execution evidence, and passing UI tests
cannot prove impact. If impact determines the initiative’s future, see [Evaluating usefulness](methods/index.md).

<a id="сценарии-и-состояния"></a>

## Scenarios and states

For a stateful flow, use a Mermaid state diagram in requirements or design. Use TLA+ only when risk warrants it, without introducing a new
mandatory dependency. For UI, check applicable states and accessibility. Use this matrix as input to requirements and the QA plan.

| Trigger / state | What the user sees | Available action | Recovery | Requirement / QA case |
| --- | --- | --- | --- | --- |

Derive the expected outcome from agreed behavior. Use the actual diff to define the scope of risk and regression checks.

## Dependencies and impact of changes

For a dependency, record the required outcome, reason, source and owner of confirmation, readiness criterion, status and work
affected. Never invent dates, resources or estimates.

After a decision changes, follow the chain from need → requirement → epic/change → design/tasks → tests/QA → documents →
dependent waves. When risk is material, examine any new requirement introduced mid-initiative as if it had been present from the start,
including a roadmap review.

Verify decisive facts about the safety of a change and decisive claims in executor reports
using the evidence ladder, from weakest to strongest. A statement < a `file:line` reference
< a demonstration that the bad case is impossible < a script or test run < reproduction in the application.
Decisive facts require at least a script or test run.

```text
What changed and on what basis
Type: implementation defect / agreed change / new choice / outdated description
Affected source and its new revision
Dependent artifacts and waves
Action, owner and closure check
Which earlier evidence still applies and why
```

Code does not automatically become a requirement. Correcting outdated text leaves the scope unchanged.

<a id="диаграммы"></a>

## Diagrams

In the concept, roadmap and technical design, prefer a diagram when it makes dependencies, interactions,
states or structure easier to read. Skip diagrams added only for symmetry.

- Use Mermaid in Markdown. Use PlantUML, C4-PlantUML, Structurizr or BPMN 2.0 XML only if the project already maintains them.
- For a concept, show system context (C4 level 1, `C4Context` or a flowchart) and the user journey (`journey`).
  For a roadmap, show a dependency graph of slices and waves and a capability map. Omit dated Gantt charts.
  For technical design, show C4 containers and components, sequences, states and an ER data model.
  For UX, show flows and an information architecture tree. For processes, use BPMN or a flowchart with swimlanes.
- Treat text and decisions with IDs as authoritative. Keep diagrams within the facts stated in the text.
- Use one diagram per relationship or process, with at most 15–20 nodes. Use glossary terms for labels and the same IDs as in the text.
  Explain unfamiliar notation nearby.
- For interviews, see [how to present a choice](../../spydell-interviewer/SKILL.md#how-to-present-a-choice).
  For process animation, see [motion in diagrams](../../spydell-interviewer/SKILL.md#motion-in-diagrams).
- Link to approved frames or screenshots for mockups.
- When available, use `npx @mermaid-js/mermaid-cli` or the environment’s renderer to check syntax. Update text and diagram together.

## Handoff between skills

```text
Recipient and level
Task and decision it supports
Inputs: links, revisions, accepted decisions and constraints
Expected artifact and its sole author
Class and effort ([orchestration.md](orchestration.md)), excluding the model name
Readiness criterion
Open questions, permitted actions and next recipient
```

Describe a task for a separate agent or session in terms of behavior. Avoid specifying it through file paths and line numbers. Provide full acceptance criteria
and explicit exclusions. The specialist returns questions to the lead without starting a second interview. Give an independent reviewer
the primary artifacts and withhold the desired verdict.

Assess readiness for the specific next step. A concept does not require an API, and a roadmap does not require an architecture.
A post-wave review requires actual evidence from the completed wave.
