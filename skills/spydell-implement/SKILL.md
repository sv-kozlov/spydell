---
name: spydell-implement
description: >-
  Implement or resume specific tasks in an existing OpenSpec change. Check prerequisites and permission,
  start with a test and verify completion against the plan before checking off a task.
---

# Implement a task

In the `proposal` role, read only missing materials you are allowed to access. Return replacement functions or a [request for context](../spydell/references/orchestration.md#помощь-при-сбое). Leave terminal use, edits, checks and marking the task complete to the lead. Stop here.

If asked to select an MVP and run the cycle, and the choice is still open, start with [queue planning](../spydell-plan/SKILL.md). Implement according to the plan.

For scenario checks and tool failures follow the [QA rules](../spydell-qa/SKILL.md#verify-a-scenario). Try an available authorized alternative before declaring a blocker.

For both OpenSpec changes and local edits, follow project rules, the [assignment boundaries](../spydell/references/entry.md) and the [profile](../spydell/references/profiles.md).

## Task readiness within a change

First run `pwd && ls -a` in the terminal. Confirm the working directory, including any temporary directory. Read-only mode permits file inspection and read checks. Establish that the environment is unavailable through a tool response or an explicit restriction.

1. Read the scenario in `openspec/changes/NAME/specs/` relative to the planning root. If the schema omits or explicitly skips a delta, read the criteria in the schema documents. Read the applicable contract and check actual values, errors and consequences for the consumer.
2. From the project root, run `spydell check action --action implement --change NAME --task ID` once. Substitute the supplied executable path for `spydell` if given. Keep the selected store. Before declaring a file missing, check the returned path relative to the planning root. Omit `--task` for a schema without task tracking.
3. Start the reply with one overall verdict. The field `authorized: false` is constant. Check authority against the current assignment. A discrepancy between code and agreed requirements is a defect to address when implementation is authorized. A conflict between mandatory sources blocks the task even when the result is `ready`. Cite the applicable sources, command result and condition for proceeding. Missing mandatory data leaves readiness unconfirmed. On failure, include the actual invocation error with secrets removed. For assessment alone, stop here.

## Implementation

Apply the [engineering guide](../spydell/references/engineering.md) before starting. Carry the [implementation checks](../spydell/references/engineering.md#implementation-checks) from the first edit through self-review. If no local copy is available, request it through Spydell MCP `ask` with `source=guide`, `action=implement`, `question=engineering`.

Before the first edit and when resuming, check [permission, execution and completion](../spydell/references/execution.md). Before each task, [assess execution](../spydell/references/orchestration.md#перед-каждой-задачей). Handle `trial` using the [trial edit rules](../spydell/references/execution.md#пробная-правка). Reuse the result until the inputs change.

Before changing behavior or fixing a defect, start the [single-outcome cycle](references/tdd.md) with the agreed example. For refactoring, retain the original check as described in the same guide. Before marking the task complete, compare the actual change and test results with the initial criteria.

Distinguish results in a copy from confirmation on the shared version. In a full cycle, perform the [final verification](../spydell-verify/SKILL.md) specified by `final_check`. Return the scope of edits, versions, links to tests and observations, unfinished work and the next achievable outcome to the lead. Stop at the assignment boundary.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
