# Assessing the result

For terminology and wording, follow the [specification language guide](language.md).

## Basis for assessment

To check published results, supply the build label under review to `spydell check report --change NAME --build BUILD`. For local attempts and publication, follow [v2 acceptance](../../spydell-verify/SKILL.md#приёмка-v2). You must check the original evidence and restrictions across the entire change. See the [reference](../../../docs/reader.md#единый-источник-результатов) for format and export.

For files produced by checks, follow the [test output rules](../../spydell-qa/SKILL.md#test-output).

Before assessment, record the goal and criteria, checks required by risk and assignment, comparison baseline,
revisions of documents, inputs and builds, and the actual diff including uncommitted changes. For multiple
repositories, specify the combination of versions. Recover an unknown baseline or flag what remains unverified.
Tie each conclusion to a version, reviewer and their contribution to authorship. An author switching roles
still performs a self-check. A mandatory independent assessment requires a different reviewer in a fresh context.
Without one, keep the check open.

## Separate conclusions

- **Code quality.** Perform an [engineering review](engineering.md#review). Use the diff and an isolated copy without editing source files.
- **Compliance.** Trace each approved decision to the design, requirement, scenarios,
  implementation and results. Then trace back from each changed effect. For each omission
  and extra effect, separately report location, scenario, expectation and observation. Use the original baseline
  to check for residual paths of a removed rule and preservation of meaning after a rename. [Reconciliation](reconcile.md) requires
  a separate assignment. Preserve [spec](../../spydell-spec-review/SKILL.md)
  and [UI](../../spydell-ui-review/SKILL.md) assessments with all discrepancies.
- **QA.** Compare actual changes with the original plan. For example, when a shared converter changes,
  add a case for reading the previous format. Mark the new case unverified until run.
  Perform [QA](../../spydell-qa/SKILL.md) on the integrated version or explain why it does not apply.
  Without write permission, return additions and results in the reply.

On the full route, use the [wave acceptance cycle](wave-review.md), including another code review
with the QA plan and report even after successful QA, and an independent check of final documents,
decisions and prerequisites for the next wave. Follow [project rules](../../../docs/review.md) for external review.
On a short route with neither user interaction nor elevated risk, report the three conclusions
in the reply with the reason QA does not apply.

<a id="внешнее-заключение"></a>

## External assessment

Check `delegation.external_review` in the assignment or action check. For `ask`, clarify the [choice of workers](orchestration.md#choosing-workers). If the owner chose the current model for internal review or explicitly declined an external reviewer (`not_required`), waive the project's external assessment and different-family requirements. Send no materials. Record why external review is inapplicable and retain independent internal review, QA, tests and open findings. Never record a positive external verdict in this case. A temporary service failure or lack of an owner response leaves the requirement in force.

For `by_policy`, follow these rules. Before a dependent decision, check for material risk, unresolved disputes and explicit requirements. At each wave boundary, check integration and QA. Use the client chosen by the user under the [connection and confirmation rules](../../../docs/review.md#выбор-способа-подключения). Critical architecture, a contract change or risk of data loss requires a known different model family. If external review is unavailable, substitute independent internal review only at a routine wave boundary with no other grounds for external review. Record the reason, author, version, coverage and absence of external review. A simulator cannot issue a verdict. Resolve findings on the affected version. Report the interaction check between components separately.

Give the reviewer the decision at issue, agreed boundary, example and counterexample. Distinguish facts about the target deliverable from the behavior of a temporary adapter. Check the response against primary materials. Record the attempt status and overall command result separately. `external=false` alone cannot establish that no request was made.

## Checking evidence

Match the matrix by full capability path, requirement and scenario name. Across packages, add
the root and change. Provide implementation location, test or QA case, version, expectation, observation,
evidence link and status. Accept a legacy address if it resolves unambiguously. For a duplicate within
a requirement, show both locations and obtain separate confirmation of the outcomes. One shared test
may confirm multiple obligations only to the extent that their outcomes are observable.

In Markdown mode, use `acceptance.md` for technical results. Each results table ID must match the full test identifier in the matrix.
Follow the [QA rules](../../spydell-qa/SKILL.md) for version, build and evidence formats. For a package without user cases, technical results and a rationale in the plan suffice. Omit an empty QA report.

Distinguish confirmed, failed, unverified and justifiably inapplicable outcomes. Passing components
leave a mandatory end-to-end scenario open until a joint run. Failure, an unavailable environment
or narrowing a test from 120 records to 20 leaves the original criterion intact. For each gap, give
the limitation, responsible party and next step. Reuse current evidence regardless of step order
or worker count.

After a fix, preserve history and recheck affected links, tests and QA. After a material edit,
repeat review across the entire current diff. Conclude that work is complete only with current evidence
for all obligations and all disagreements resolved. End verification here.

## Architectural debt

Compare the baseline and current version with the same indexer, rules and coverage. Check the model root and version, source, target, available roles and reachable path for every relationship. If the indexer changes, run it again on the baseline. Identify unverified areas, including unresolved imports and computed addresses.

- Report shifted lines or newly detected issues as pre-existing debt when risk and impact on the outcome are unchanged. Change rules or fix debt only when assigned.
- Replacing one bypass with another resolves one violation and introduces a new one even if the count stays the same. Adding a role to an existing bypass worsens it. Both cases block acceptance of the affected result.
- If an important relationship lacks a comparable baseline, identify the missing evidence and leave dependent acceptance open. Independent work may continue.
- Enforce a mandatory release prohibition or a block caused by a broken agreed scenario even for pre-existing violations. Name the source of the prohibition, affected scenario and halted operation.
