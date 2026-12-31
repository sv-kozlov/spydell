---
name: spydell-verify
description: >-
  Verify acceptance of an implemented Spydell change. Compare the code changes with requirements and QA
  results. Separate confirmed outcomes, defects and gaps in testing.
---

# Verify the result

Review the implementation using the [engineering guide](../spydell/references/engineering.md#review). Send it to the reviewer with the original criteria. Compare the [implementation checks](../spydell/references/engineering.md#implementation-checks) with evidence from the integrated version. If no local copy is available, use Spydell MCP `ask` with `source=guide`, `action=verify`, `question=engineering`.

In a separate `review` assignment, check only the supplied materials against the criteria. Report findings, gaps and any contribution to authorship. Leave verification of the full change and recording the result to the lead. The following steps cover full verification.

1. For both direct invocation and handoff, follow the [shared entry procedure](../spydell/references/entry.md).
   Identify the versions under review, assignment boundaries and [profile](../spydell/references/profiles.md).
   For task assignments, check [review skill selection](../../docs/reader.md#review-skill-selection). Apply `assignment.required_skills`.
   Give `assignment.review.independent` to a separate reviewer. Check availability of candidates in `assignment.review.code_quality`.
   Record a missing verdict as a gap. Never count your own check as independent.
2. For screen acceptance, assign [UI review](../spydell-ui-review/SKILL.md) and collect the comparison for the selected state. For checks and tool failures follow the [QA rules](../spydell-qa/SKILL.md#verify-a-scenario).
   Collect [verdicts and evidence](../spydell/references/verification.md). Check the change mode with `spydell test plan --change NAME`. For `v2` follow [v2 acceptance](#v2-acceptance). For `legacy` retain the [legacy format](../spydell-qa/SKILL.md#legacy-format). Report a read failure as a gap.
3. After the latest tests and QA, run `spydell check action --action verify --change NAME --build BUILD` from the planning root with the actual build. If unknown, omit `--build` and record the gap. Keep the selected store. Run this step even if implementation is blocked or no edits were made. Reuse a result obtained after these tests while the inputs remain unchanged.
4. Report `strict_valid`, `evidence_complete` and `progress` from the action check or the invocation error. For `review_issue`, give the reason and compare `reviewed_revision` with `revision` when both are available. Report coverage and the acceptance verdict separately.
5. Return process observations with their evidence to the lead for the [retrospective decision](../spydell-retro/SKILL.md#when-to-run).
   Give a verdict for each mandatory check, open discrepancies and conditions for rechecking.
   Leave the source, main specs and active change in place. Write a report only when assigned.

<a id="приёмка-v2"></a>

## V2 acceptance

1. Check [shared build coverage](../spydell/references/test-strategy.md) and the [executor's summary](../../docs/testing-report.md#executor-summary). Match the original evidence to each obligation. Distinguish attempts from fully confirmed scenarios. Check versions, exceptions, open defects, retest scope and cleanup. For an empty plan, explain why instead of giving a percentage.
2. Run `spydell test report --change NAME --build BUILD` for the [published record](../../docs/testing-portable.md). When run history is available, compare with the same command using `--source local`. The `--case` filter narrows only the details. Note discrepancies with the publication and unavailable evidence. When the assignment requires a human, keep the assessment open until they confirm it.
3. Use the [verdict format](../../docs/testing-report.md#verdict) to distinguish formal completeness, evidence content, independent review, QA verdict and the owner's separate acceptance and release decisions. Verify the author and basis for each decision received. Leave missing decisions `pending`. Even with `complete=true`, the utility keeps `authorized=false`.
4. When assigned to record the outcome, use [test publish](../../docs/testing.md#publishing-acceptance). Check the selected attempts, anonymization, `findings` and `decisions` in the preview. Keep the same inputs and `--review` file when writing with `--write --expected`. Read back the result. The sole source of results in the change is `acceptance/results.json` in `spydell.acceptance/v2` format. Even empty `acceptance.md` or `acceptance/qa-report.md` files cause a conflict.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
