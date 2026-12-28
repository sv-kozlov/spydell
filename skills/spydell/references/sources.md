# Origin of Adapted Methods

The source was the user's collection `specialist-profiles`, reviewed on October 9, 2026.
Paths below are relative to its root. Spydell can run without this collection.
Spydell adapts the methods without importing role prompts or installation schemas.
To repeat the review, locate the checkout the user specifies. Do not assume a fixed absolute path.

## Concept, Aspects, Requirements

- `business-analyst/subagent/skills/business-problem-framing/SKILL.md`:
  symptom, hypothesis of cause, need, outcome, and solution.
- `business-analyst/subagent/skills/stakeholder-analysis/SKILL.md`:
  affected people, knowledge, decision-making authority, and missing perspectives.
- `business-analyst/subagent/skills/user-story-and-use-case-modeling/SKILL.md`:
  actor, trigger, main/alternative path, exceptions, and postconditions.
- `shared-skills/shared-requirements-analysis/SKILL.md`, `shared-business-rules/SKILL.md` in the same skills catalog:
  candidate classification, normalization, rules, counterexamples, and conflicts.
- `shared-skills/shared-facilitation/SKILL.md`:
  decision question, source material, result recording, and next recipient.
- `system-analyst/subagent/skills/non-functional-requirements/SKILL.md`:
  scope of a quality requirement, conditions, observations and how to flag unverifiable commitments as open risks.

## Roadmap and Readiness

- `product-manager/subagent/skills/roadmap-management/SKILL.md` and `prioritization-and-tradeoffs/SKILL.md`:
  value, selection basis, horizon, and trade-offs. The second path is relative to the same skills directory.
- `product-owner/subagent/skills/scope-and-mvp-management/SKILL.md` and `backlog-refinement/SKILL.md`:
  scope, deferred work, slices and readiness. The second file is in the same skills directory.
- `project-manager/subagent/skills/dependency-management/SKILL.md`, `project-planning/SKILL.md`:
  dependency outcome, owner, evidence, actual resource, and confirmed deadline.
- `system-architect/subagent/skills/target-and-transition-architecture/SKILL.md`:
  baseline, target, intermediate states, exit criteria, and reversibility.

## Review, QA, and Documentation

- `shared-skills/shared-quality-gates-review/SKILL.md`, `shared-impact-analysis/SKILL.md`,
  `shared-documentation-management/SKILL.md`, `shared-acceptance-criteria/SKILL.md`:
  readiness for the next step, consequences of changes, whether sources are current, and various types of acceptance.
  Short paths here are relative to `shared-skills/`.
- `system-analyst/subagent/skills/functional-specification/SKILL.md`:
  scenarios, validations, states, permissions, data, and edge cases after product clarification.
- `ui-ux-designer/subagent/skills/interaction-states-and-edge-cases/SKILL.md`:
  trigger, visible result, action, and recovery.
- `ui-ux-designer/subagent/skills/forms-and-complex-workflows/SKILL.md`, `usability-review/SKILL.md`:
  boundaries of a multi-step path, validation, and separation of the observed obstacle from the hypothesis.
  The second file is located in the same `skills` directory.
- `ui-ux-designer/subagent/skills/accessibility-and-inclusive-design/SKILL.md`:
  keyboard path, focus, labels, and errors; the checklist does not certify compliance with the standard.
- `system-architect/subagent/skills/architecture-review-and-governance/SKILL.md`:
  significant deviations, conditions for review, and verification of compliance with the accepted decision.

## Evaluation and System Constraints

- `product-analyst/subagent/skills/product-hypothesis-analysis/SKILL.md`, `analytics-methodology/SKILL.md`:
  decision, method, sufficient evidence, and an inconclusive result.
- `product-analyst/subagent/skills/product-metrics/SKILL.md`, `data-quality-and-tracking/SKILL.md`:
  metric meaning, denominator, segment, event timing, identity, deduplication, and comparability.
- `system-architect/subagent/skills/non-functional-architecture/SKILL.md`:
  quality of a specific flow, load/failure conditions, trade-off, and verification.
Resolve the second path in each pair from the same skills directory.

## Additions for the Spydell process

The user required the full wave cycle, verifiable revisions, findings with stable IDs and rechecking subsequent waves against the actual implementation. The source skills supply methods. Spydell implements the protocol.

`spydell-grilling` builds on Matt Pocock's `grilling` (MIT), including the decision tree, frontier, rounds and fact-finding by a subagent. Spydell adds question types, codes and questions grounded in the owner's words. It draws on the requirements engineering meta-model (Chris Rupp, SOPHIST, IREB), the critical incident technique, questions about past experience from The Mom Test and Gary Klein's premortem. Matt's Wayfinder provides the decision map. OpenSpec manages the CLI lifecycle.

Spydell uses the original Role Modes as levels and areas of review without creating a separate hierarchy of agents. Source links in the original skills do not imply that this local review rechecked the external publications.

## Practical verification methods

The [guide](practical-methods.md) dated December 20, 2026 adapts techniques from the author's `specialist-profiles` collection and its `startup-team` 0.2.0 build (`dc82c6b`, MIT, © 2026 sv-kozlov). In the build, the original methods live in `roles/<role>/<method>.md`. The guide works independently. The following references are for maintainers.

- Value and measurement — `product-manager/product-discovery`, `product-analyst/data-quality-and-tracking` and `product-analyst/product-metrics-and-northstar`.
- Journey and interface — `ui-ux-designer/forms-and-complex-workflows` and `frontend-developer/accessibility-and-i18n`.
- Contracts and retries — `system-analyst/api-contract-design`, `system-analyst/integration-analysis` and `backend-developer/event-driven-integration`.
- Transition and review — `fullstack-developer/fullstack-release-and-migration`, `tech-lead/incident-and-on-call-review`, `qa-engineer/test-strategy-and-planning` and `qa-engineer/performance-and-load-testing`.
- Special cases — `mobile-developer/mobile-data-and-offline`, `ml-engineer/training-pipelines-and-reproducibility` and `ml-engineer/ml-observability-and-drift`.

The short guide was rewritten. The [method index](methods/index.md) links to techniques adapted from 55 original role and method pairs, taking account of working versions and detailed guides. For maintenance, see the table in `docs/.spydell/agent-workflow/specialist-methods.md` in the Spydell repository. The examples in `specialized/examples/` come from the source collection. The `specialized/prd/` directory contains PRD materials, tools and tests. [MIT, © 2026 sv-kozlov](specialized/LICENSE.txt). The examples and their thresholds are illustrative.
