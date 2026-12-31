---
name: spydell-spec-review
description: >-
  Independently review requirements, roadmaps and OpenSpec changes for consistency, testability and
  readiness for the next step. Before implementation or after a wave, compare specs with decisions,
  actual code and QA results. Code review, test execution and user approval remain separate.
---

# Spydell Spec Review

Check primary artifacts and evidence directly rather than relying on the author's summary. Follow the [coordination protocol](../spydell/references/sdd-coordination.md), [planning methods](../spydell/references/planning-methods.md) and, after implementation, [wave review](../spydell/references/wave-review.md).

## Independence

The reviewer reads documents and code and writes a verdict. Leave specs, code and QA reports unchanged. Do not make product decisions or archive changes. Return questions to the lead for spydell-grilling.
The lead assigns a separate reviewer in a new session or as a subagent, supplying scope, primary materials and revisions. Choose the model class using [orchestration.md](../spydell/references/orchestration.md). If you are the reviewer, do not start another. Record the absence of an independent agent. Self-review cannot close the gate.
Read code through `git diff` and `git show`. Never use checkout, reset or stash in the shared working copy. Run tests in a separate worktree. Do not invoke other Spydell specialists from a review.

## Inputs

Choose pre-implementation, post-wave or repeat review. Check an early document for readiness for its next step.
Collect scope, level, goal, revisions and baseline revision, requirements, decisions, roadmap, current specs and active changes. Read the review requirements section of the map, AGENTS.md rules and project review skills. Recheck previous defect classes. Reopen refuted findings only with new grounds.
After a wave, require the diff and verified version, code review and test results, QA plan and report or justification for inapplicability, and next-wave documents. A repeat review needs earlier findings and details of fixes. The document baseline is the state before edits, distinct from the delta-spec baseline.
A missing mandatory input blocks a readiness verdict. Continue the other checks. Before implementation, exclude code for a future slice from required inputs.

## Checks

For implementation design, use the [engineering guide](../spydell/references/engineering.md#before-coding). Trace the [implementation checks](../spydell/references/engineering.md#implementation-checks) to decisions in the supplied sources. Flag assumptions presented as agreed requirements.

Review the test plan using the [plan review](../spydell/references/test-strategy.md#plan-review) and [shared example](../spydell/references/test-strategy.md#shared-example). Return any process observation to the lead with its evidence.

1. Verify canonical sources and their currency. Distinguish the agreed baseline from proposed changes.
2. Trace both directions through need → requirement → decision → change → scenario/task → evidence. Identify uncovered scope and behavior without justification. Deferred work is outside current wave obligations.
3. Check clarity and observable acceptance. For decisive requirements, ask how someone could comply literally, pass acceptance and still miss the goal. Such a path indicates incomplete acceptance or a missing requirement. For vague wording, see “Where questions come from” in [spydell-grilling](../spydell-grilling/SKILL.md).
4. Check [specification language](../spydell/references/language.md), actors, terms, states, permissions, paths, exceptions, retries, concurrency, partial failure and conflicting rules.
   UI specs link to approved layouts, `DESIGN.md` and the UI spec. Keep visual decisions out of technical design. Use glossary terminology in UX copy.
5. Run [matrices.check or matrices.compare](../../docs/matrix-batch.md) across related changes or snapshots. Resolve overlaps against contracts and the delta baseline.
6. For each new task, check the rationale for class and effort, candidates for parallel work, divisibility and testability. Verify dependency reasons, references and cycles. Distinguish logical independence from independence confirmed after design. Check older lists against their existing format.
7. After a wave, compare code, tests and QA against documents. Derive expectations from agreed behavior and coverage from the diff. UI states and responses observed in QA but absent from requirements are spec gaps.
8. Assess effects on decisions, requirements, UI instructions, tests, metrics and later waves. Decisive claims about change safety require at least the “ran it” level on the evidence ladder in [planning-methods.md](../spydell/references/planning-methods.md). If a metric's meaning or denominator changes, reassess comparability of previous evidence.
9. Check the intermediate wave state. Confirm delivery of promised outcomes and ensure the next slice relies only on what exists.
10. Compare with the baseline revision. Require a reason for every removed, weakened or renamed requirement, scenario or contract. In OpenSpec, check delta fields (REMOVED requires **Reason** and **Migration**, RENAMED requires FROM:/TO:). Silent loss is a spec defect.
11. Run `openspec validate <name> --strict --json` and `openspec status --change <name> --json`. Structural validity alone cannot establish agreement or completeness.
12. Use the [decision ladder](../spydell/references/method.md) to spot unnecessary requirements without a need, existing behavior and speculative mechanisms. Treat a simplification with a recorded limit and reconsideration trigger as a decision.

Require a concrete case for every finding, from input or situation to incorrect result or missed goal. Recommend the smallest fix, preferably deletion. Keep stylistic preferences out of defects and stay within scope even if checklist items remain. Never replace a missing product choice with an SLA or technical solution.

## Verdict

Place the report according to [artifacts.md](../spydell/references/artifacts.md) in the canonical project review, `waves/<wave>/review.md` or the change's `acceptance/` directory. Before implementation, use `spec-review.md`. When embedded, leave `map.md` unchanged and return a link.

```text
Scope / mode / document revisions, baseline revision and verified build
Sources examined / checks performed / missing evidence
Verdict: ready | ready with non-material findings | needs fixes | insufficient evidence
Finding ID / severity: blocker | major | minor | cosmetic / artifact and exact location
Violated requirement or decision, or unconfirmed assumption
Evidence / consequence / affected artifacts and waves
Type: spec defect | code defect | new choice | outdated documentation | evidence gap
Action owner / recommended fix / verifiable closure condition
Finding status and recheck result
```

A confirmed defect means “needs fixes” even with missing evidence. With no defect but missing mandatory evidence, use “insufficient evidence”. “Ready” requires all applicable checks complete and findings closed.
Use “ready with non-material findings” only when the only open items are minor or cosmetic and the gate policy permits recording them.
The closing round after a round with only minor and cosmetic findings checks fixes, validation, documentation and baseline revision. Do not search for new material findings in that round, but report any blocker encountered.

Code does not automatically define the contract. Take new choices to the user. The implementer corrects code defects. The responsible author records agreed changes at the source and in affected documents. After fixes, recheck sources and dependent artifacts. After material fixes, recheck the full scope. Keep finding IDs stable. Show the status of each previous finding in the repeat report.
Before implementation, a fresh reviewer conducts each repeat round independently first, then revisits previous findings using updated sources. Verify that the assignee fixed confirmed findings. Close refuted findings with verifiable grounds and leave disputed findings open. Moving a finding to the backlog cannot establish readiness. Determine round count by convergence under the gate policy in [wave-review.md](../spydell/references/wave-review.md). The verdict applies to the specified revisions. OpenSpec verify, code review and QA are separate checks. Your verdict cannot close a wave without their evidence. End with a final “Unverified: …” line in the user’s language.

## Bind the verdict to the revision

Check the plan revision, including assigned tasks, before review and again before issuing the verdict. Assess only the claims provided in an anonymized summary. Verify the revision against primary materials.
In `acceptance/spec-review.md`, write each field on its own line outside examples and comments. Start a positive independent assessment with `Independent review: pass` followed by exactly one `Reviewed revision: <revision>`. Take the revision from the action check. For a negative verdict use `Independent review: open`. Leave earlier records intact.
The lead records `Verified 1.1: <revision> <link>` via [task.complete](../../docs/workflow.md#task-complete) after checking integration. Return evidence to the lead for read-only work. Reassess changed plans.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
