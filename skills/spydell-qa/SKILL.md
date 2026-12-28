---
name: spydell-qa
description: >-
  Plan and run user acceptance tests on a build. Prepare a test strategy, test cases, QA cards for
  humans and agents, runnable API collections and defect reports. Test a branch or wave of changes,
  reproduce failures and retest fixes.
---

# Spydell QA

Compare the observed result with the agreed expectation of the user or consumer. Write documents and results only within the assignment.
[Routes](../spydell/SKILL.md) determine scope. [Wave acceptance](../spydell/references/wave-review.md) defines where QA fits.

## Inputs and plan

Read the project's testing rules and skills and the review requirements section of its map. Account for confirmed defect classes and evidence behind refuted findings. Follow the [strategy and plan](../spydell/references/test-strategy.md) to select coverage and revisit it against actual changes. Refer open choices to the lead.

- When preparing a plan under the Spydell schema, run `openspec instructions qa-plan --change NAME`. Copy scenario names verbatim from `#### Scenario:` in the spec. Connect end-to-end paths across changes in the wave.
- For a build, check the plan revision and assignment. Within a change, first run `spydell test plan --change NAME`. For `legacy`, use the [legacy format](#legacy-format). On a read error, state the cause and stop the dependent run.
- In v2, edit conditions and cards in YAML. Update the matrix and Cases table through [test sync](../../docs/testing-sync.md). Retain `revision` from a fresh read of the plan.

## Test output

Before a run, direct screenshots, recordings, traces, logs and intermediate exports to a fresh `docs/qa/evidence/<run>/`. In the checkout receiving the files, verify a sample path with `git check-ignore` and confirm the run directory is untracked with `git ls-files`. [Project initialization](../../docs/reader.md#документы-и-локальные-файлы) installs the ignore rule. If the path is unsafe, use a temporary directory outside Git. For imports requiring a project-relative path, first arrange an ignored directory in the code checkout.

When staging is assigned, include only the [report](#report-and-defects) from the run. Never force-add raw files. Describe the build, checks, observations, defects and gaps so readers can understand the verdict without local files. Keep raw evidence local, even on failure. Before handoff, check the staged paths for stray output. Flag already tracked files to the lead and leave the user's index intact.

## Shared environment

For a scenario that spans a possible deployment, obtain the running build from the target at entry and exit. Check each participating service. Record both observations with the attempt. If a build changed or cannot be identified, keep the affected result unverified. Read back any side effect before retrying. Never blindly replay a payment, send or other write. Coordinate with the deployment owner and repeat only the affected checks on a stable build. Preserve independent evidence.

## Hand off a v2 card

On the shared build, run `spydell test status --change NAME --build BUILD`. Check `next_check` against the assignment. After a successful E2E run, a pending direct walkthrough needs its own `execution_id`. If the interface is unavailable, preserve the E2E success and mark the direct walkthrough `blocked` with the reason and next executor.

Issue one assigned case with `spydell test render --change NAME --case ID --recipient ROLE`. For an engineer, set `human` and send the checklist. For a model, set `agent` and send only the assignment without source files. Verify that the card revision, conditions, steps, stopping rules and cleanup match the assignment. The checklist recipient does not change the assigned executor. To resume after context loss, follow the [delivery rules](../../docs/testing-render.md).

<a id="проверка-сценария"></a>

## Verify a scenario

Check coverage against the task and assignment. For distinct paths to the result, test one example of each within scope. First locate the exact page types requested in navigation and routes. For reading, find a long article with a table of contents, open it from the menu and follow an anchor inside the article. Check that the target section is visible. If no such article exists, report where you looked. Do not substitute an arbitrary information page.

If a tool is unavailable, check the reason and try another permitted method against the same criterion. For an environment restriction, request access through the normal procedure. Explicit prohibitions remain binding.

When testing a site with an empty browser list, check whether a local automated test is available. Look for Playwright in the project or runtime and an installed Chrome or Chromium. If permitted, run the test on the local build. HTTP and HTML parsing confirm only availability and markup.

If no equivalent check exists, leave it open and continue independent checks. For a blocker, report the alternative you tried and the actual error or specific prohibition. Repeated polling of the same tool counts as one attempt.

Before closing the browser, check results at every required width. Fill gaps while the browser is open.

- Readability. Compare long-form text bounds with the visible area of clipping containers. Use a screenshot or line rectangles from `Range.getClientRects()`. Document width may stay normal even when text is clipped. Compare the actual text column width and table scrolling before and after the edit at every screen width. Investigate any new narrowing or scrolling on a previously working screen before declaring success.
- Keyboard. Follow the path with Tab and Enter. Wait for the interface to be ready and for focus on the button identified by name. Open the mobile menu, wait until visible, close with Escape and verify focus returns. Counting elements immediately after a key press is unreliable. On failure, check the active element and retry with a wait.

Keep observations from before and after the edit. For each unchecked item, give a reason specific to that check.

## Run

1. For an independent run, send the build and assignment to a separate executor without implementation context. If assigned to you, perform the check yourself. Reference the test account, setup and environment file for data and access. Keep secrets out of the plan, report and output. Leave production services, physical devices and irreversible actions to a human with their permission in the executing session.
2. Follow the steps in order through the real interface. For a site, use a [browser](#verify-a-scenario). For a CLI, run the command itself. For screen checks, use the API only for permitted setup and diagnosis. Verify layout, focus, labels and status messages. When `DESIGN.md` and the CLI are available, check contrast with `npx @google/design.md lint`. Use the existing infrastructure for visual regression.
3. Save each step ID, observation and evidence. If the outcome is unknown, stop and identify the last observation, first unverified step and data state. Establish the actual outcome before retrying. After recovery, run the whole card in one new attempt.
4. For subjective assessment, give a human the criterion, observations and screenshots from the same version. Leave the assessment open until they respond. Model opinion cannot confirm a human decision.

For public APIs use the [executable suite](references/api.md). For results follow the [adapter format](../../docs/testing-contracts.md). If units are wrong but the schema is valid, retain the structural pass and record semantic and effect readback failures for the tested version pair. For integration points and release use the [end-to-end checks](../spydell/references/methods/delivery.md).

## Exploration

For exploratory sessions and load testing, use [risk-based checks](../spydell/references/methods/quality.md). For assigned v2 exploration, complete the [exploration brief](../../docs/testing-render.md#исследование-после-инструкции) before issuing the card. Between the main steps and cleanup, respect assignment limits and card stop conditions.

Separate facts, hypotheses and unverified items. For a reproducible failure, send the lead a defect and a regression candidate. Link case and step IDs to the data, sequence, expectation and evidence. Propose a check at the boundary where the failure occurred and a similar valid case. Adding a check to the plan requires agreement. Running it requires a fresh observation.

## V2 evidence

- For a human or agent, prepare one `spydell.run/v1` attempt following the [recording rules](../../docs/testing.md#прямой-проход). Verify the build, `revision`, `case_revision`, assignment and actual author. Run `spydell test record --change NAME --build BUILD --revision REV --path FILE`. Humans must use the CLI. The operator confirms the fingerprint of the specific record in `confirmation`. An authorized agent may use MCP `execute` with `operation=test.record` and `change`, `build`, `revision` and `path` in `arguments`. Check `trusted` and recalculate the summary.
- For an automated run through Spydell, follow the [execution permissions](../../docs/testing-permission.md) and use only `test run` or MCP `test_run`. Submit an existing report through [test import](../../docs/testing.md#история-попыток). If the outcome is unknown, check the original `request_id` and cleanup before starting another run.

<a id="отчёт-и-дефекты"></a>

## Report and defects

Return process observations to the lead for the [retrospective decision](../spydell-retro/SKILL.md#when-to-run). Route visual discrepancies through [screen acceptance](../spydell/references/profiles-user.md).

For v2, send the [build summary](../../docs/testing-report.md) with reasons for open checks, next executor and QA verdict. When attempts disagree, check the [selection basis](../../docs/testing-status.md). For older changes use the [legacy format](#legacy-format). Without a writing assignment, return facts and the report to the lead. Send results with the changes for another code review even if everything passed.

- For a discrepancy with an agreed expectation, record defect ID, severity (`blocker`, `major`, `minor`, `cosmetic`), impact, reproduction, expectation, actual result, evidence, case, step, attempt, owner and retest scope. Refer unclear expectations to the lead as questions. Submit to a tracker only on explicit request with permission to send.
- After a fix, repeat the failed case and related regression tests on the new shared build. In v2, check coverage with [test retest](../../docs/testing.md#повтор-после-исправления). Keep the original attempt, fixed version and new evidence. Leave the defect open until affected paths are confirmed.
- When automation is assigned, pass stable examples to the implementer. Preserve the accessible card revision and the direct walkthrough. Send design discrepancies and new interface patterns to the lead for the UX framework and the Do's and Don'ts in `DESIGN.md`.

<a id="прежний-формат"></a>

## Legacy format

Each case has a unique `ID` such as `Q01` or `QA-1`, `Role`, `Preconditions`, `Actions`, `Expected result`, `Observed by`, `Scenario` and `Executor`. Explicitly state when no precondition applies. To write via MCP use `execute`, `operation=resource`, `arguments.change` and `arguments.resource.kind=qa` following the [utility format](../../docs/reader.md#задачи-требования-и-проверки). To edit use [resource_edit](../../docs/reader.md#изменение-существующей-записи). Keep the returned IDs and link.

For an older change with a [single JSON source](../../docs/reader.md#единый-источник-результатов), keep that format without parallel Markdown reports. For Markdown, write `acceptance/qa-report.md`. Outside a change, follow the [placement rules](../spydell/references/artifacts.md). Include `Plan revision: <revision>`, `Build: <version>` and a `| ID | Status | Evidence | Defect |` table. Use `passed`, `failed` and `blocked`. Check the report with `python3 <spydell>/scripts/check.py qa <qa-report.md>`.

For reruns, preserve detailed history locally. Keep one row per ID in the active report and summarize relevant earlier results and revisions in `Evidence`. Indicate whether cases that were not repeated still apply.

## Boundaries

Leave code and specs unchanged. Make no product decisions. When embedded, return the verdict, one line per defect (severity, location, issue) and links to the lead. Leave `map.md` unchanged.
End the reply with a final “Unverified: …” line in the user’s language.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
