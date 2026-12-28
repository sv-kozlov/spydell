# Execution and resumption

For terminology and wording, follow the [specification language guide](language.md).

Use the [shared goal](entry.md#continuing-toward-the-goal) when selecting and resuming work. First reproduce the missing outcome of the minimal scenario, then implement it and demonstrate the result at the agreed boundary. For work after MVP verification, pass the same current build via `--build` when selecting a step, checking a specific task and preparing a handoff.

## Eligibility

Before working on a task, apply the [engineering guide](engineering.md). If the assignment and installed skill lack the text, retrieve it with `spydell ask engineering --source guide --action implement`.

[Reassess execution](orchestration.md#before-each-task) before every task, even in the same session. If the section is missing, request it with `spydell ask 'before each task' --source guide --action implement`.

Use `check context` to [retrieve task context](../../../docs/reader.md#выборка-задачи) and `check handoff` for handoff. Pass `--goal` from `brief.user_goal` or the current assignment and any known `--criterion` and `--constraints`. For a [task assignment](../../../docs/reader.md#поручение-задачи), supply the action. Reuse instructions already obtained for the same version. If details are lost or the worker changes, request context without `--previous`.

Check current session permissions, project rules and the response to the implement action. Record CLI status,
revision, reasons and locations of blockers separately. A failed mandatory check, CLI prohibition, unreliable graph
or incomplete list halts execution for the package. If the schema does not track tasks, omit `--task`
and check criteria and evidence against its documents. Completion marks do not apply.
For a legacy Spydell package missing a QA plan, reconstruct it from agreed sources within the assignment
or explain why it does not apply. Preserve the schema and completed work.

For each assigned candidate, check scenario outcomes, errors, recovery, compatibility and profile conditions
against decisions, the contract and the QA plan. Check the grounds for exceptions.
Independent [spec review](../../spydell-spec-review/SKILL.md) before coding is mandatory on the full route,
for significant risk, on explicit request or when project rules require it. For a single spec without these
conditions, record the [scope rationale](../../../docs/reader.md#объём-проверки) for the current revision.
Reassess applicability immediately before work. Check authorship, currency
and integration of predecessor results. Dependence on shared data, a module, migration or contract
always requires a current independent assessment of that foundation against requirements.

For every contradiction, missing criterion, material choice or missing check, state its source, consequences
and resolution condition. Pause dependent outcomes and overall acceptance.
A restriction specific to release or integration applies only to that step.
For example, if the response to a legacy client is disputed, show both promised outcomes. Continue separately
assigned metrics work after its own eligibility check if independence from the contract is confirmed.
When in doubt, keep the pause. Recheck eligibility after resolution.

<a id="пробная-правка"></a>

## Trial edit

When package execution stops, the `trial` field suggests checking whether a fix is independent.
Without this field, continue only with available diagnostics. A trial requires all of the following.

1. The owner assigned the fix and provided an isolated copy for the trial. Project rules permit
   a trial. You reproduced the defect in that copy on a previously working path. Record the failing check.
2. The original scenario and contract establish an unambiguous expected result. Identify the allowed paths
   and use code and observations to explain why the fix and its verification can proceed without each
   pending predecessor. Also check unmarked items and package comments.
3. The edit is local and reversible. It leaves contracts, access, data, migrations, shared foundations
   and integration unchanged. No prohibition, open decision or missing mandatory approval
   applies to the trial itself.

If all conditions are confirmed, make the smallest edit in that copy and rerun the same check and regression tests.
When in doubt, leave the trial open. Keep edits out of the project and leave the package and completion marks unchanged.
Integration requires a fresh, full eligibility check.

<a id="передача-и-объединение"></a>

## Handoff and integration

The lead selects a worker by competence, authority and risk. Assess context reloading,
costs, benefits and integration risk. Within authorized work, one worker suffices
when specialization, isolation or parallelism brings no benefit. Retain independent verification.
An external role catalog and its suggested deadlines cannot set project conditions.

Concurrent writes require permission, budget and confirmed independence of files, contracts,
data, migrations and environments. A shared migration, insufficient isolation or high cost requires
sequential work with the same criteria. If that too is unavailable, state the limitation.
Follow the [integration rules](orchestration.md). Give each worker a fresh context, separate copy,
goal, task number, paths and revisions, scenario links, permitted edits and a criterion with a verification command.
Assign one writer to each writable area. Recheck authority for external and irreversible actions
against the [run contract](autonomy.md). A handoff summary of permission is insufficient.
Before each external review attempt, check project permission under the [review rules](../../../docs/review.md).

After each authorized merge, verify the combined outcome on the shared version and reassess eligibility.
On conflict, preserve both edits and evidence from separate runs, explain the discrepancy, obtain agreement
on any change in meaning, integrate again and check affected paths. Keep the task and dependent steps open until successful.

## Testing and continuation

1. On resumption, compare the assignment, task, actual state, versions and evidence.
   Skip confirmed work, recheck disputed marks and preserve partial work. If the outcome
   of an irreversible action is unknown, establish it from the primary source before considering a retry.
2. Reproduce the original case at the agreed public boundary. Protect behavior to retain
   with a passing test. For a feature or fix, record a failure for the expected reason.
   At the boundary between two rules, choose two examples with a single difference. Check both before and after the edit.
   If a test passes immediately or the environment fails, revisit the hypothesis. For pure refactoring,
   preserve the initial result. For local checks of proposed functions, follow the [verification contract](../../../docs/reader.md#исходные-проверки).
3. After the minimal edit and again after simplification, rerun the check and affected regression tests. Include
   the command, version, expectation and observations before and after. For each unconfirmed criterion, including
   human inspection or a device check, name the responsible party and next step.
4. Before marking completion, check the [result against the original scope](engineering.md#set-scope-before-work-and-check-it-afterward). Keep the task open while mandatory checks remain outstanding.
   Only the lead, after verifying the shared version and evidence, repeats the implement action for
   the same ID with `--task ID --proposed ID`. Compare `checkpoint` with the current `sourcePath`, `line`, number, text, mark and
   file revision. On mismatch, locate the line again. A move preserves the result under the same conditions.
   A changed criterion requires rechecking. Stop on ambiguity or loss of eligibility.
5. If assigned to mark completion, change only the relevant checkbox on the current line.
   Reread `openspec instructions apply --change NAME --json` and check the diff, text and counts.
   Preserve others' changes. Unlocking the next task does not extend the assignment.
