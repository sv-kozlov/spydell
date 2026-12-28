# Detailed level: requirements, interface and RFC

Read this when the project’s AGENTS.md or a request enables the detailed level, when the lead delegates a task
marked “read the detailed level”, or when the same gate fails twice.

## Requirements

- Classify each candidate as a need, user outcome, functional obligation, quality attribute,
  constraint, data or measurement.
- An observation or correlation alone cannot establish cause.
- Check decision tables for overlapping conditions, gaps and conflicting exceptions.

## Interface

- Cover normal operation, loading, empty results, failure, validation, insufficient permissions, partial results, success and
  recovery. Include saving and resuming, resubmission, cancellation and connection loss where relevant.
- Check keyboard navigation, focus, labels, status messages and errors for accessibility. A checklist cannot establish certification.
- For a multi-step journey, identify entry and stopping points, required data, validation timing, progress and confirmation of the outcome.
- For usability, treat an observable obstacle with a reproducible scenario as a defect. Treat a hypothesis about human behavior as a research question.
- A state matrix leaves the choice of frontend state management open.

## Dependencies

- Distinguish a promised date from an estimate.
- A risk may still materialize. A problem is already observable. They require different next actions.
- After a decision changes, also check the UI, integrations, compatibility, data, operations and impact measurement.

## Disputed hypothesis

Record the symptom and evidence, segment and situation, proposed cause, competing explanation,
change → behavior → outcome, necessary conditions, disconfirming observation, cheapest test and next
decision. Persuasive wording alone cannot turn an impact hypothesis into a MUST requirement.

## Conflict of interest

Distinguish who experiences the consequences, who knows the facts and who has decision authority. Flag any missing perspective or unknown
owner. Never invent approvers.

## RFC

Alongside the problem, goals and alternatives, cover non-goals, constraints and invariants. Describe architecture and component boundaries, interfaces,
contracts, schemas and data lifecycle. Cover states, concurrency, idempotency, errors, security,
privacy, threats, performance, scaling, observability, operations, compatibility
and versioning. Address migration, phased rollout, stopping, rollback, testing strategy, lifecycle cost,
owners, open questions and readiness at each level — component, module, process and integrated system.

For data mutations, describe the exact sequence of actions, atomicity boundaries, source of each decisive read,
side effects of standard APIs, direct writes and caches, and the data explicitly persisted. If several paths are valid, compare them
against the invariants before choosing. Increase coverage as potential impact and irreversibility grow.

## Requirement categories

Include only relevant categories. Consider stakeholders, users and scenarios, goals and outcomes, functional requirements and quality
(reliability, performance, scalability, security, privacy, availability, maintainability,
observability). Cover data, interfaces, compatibility, integrations, legal, organizational, time and budget
constraints, dependencies, migration and decommissioning. Include acceptance and verification method, priority, owner, decision
state and explicit exclusions. Each requirement must be unambiguous, necessary, agreed, feasible, verifiable and traceable
to a need or risk. Leave implementation choices open.
