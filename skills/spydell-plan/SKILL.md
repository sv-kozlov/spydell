---
name: spydell-plan
description: >-
  Plan the next work cycle across existing OpenSpec changes. Prioritize open tasks, select the next MVP
  and check dependencies and parallel work across initiatives and epics. Use for questions about what to
  do next and as the first step when asked to plan and execute a cycle.
---

# Plan the work queue

When planning across existing OpenSpec changes, the lead queries the [project queue](../../docs/reader.md#очередь-проекта) directly before inspecting files. Keep the product name and user outcome in the goal. Establish the planning root and check for `openspec/priorities.md`. Run one appropriate command there.

- To choose a step within a specified change, run `spydell check next --change NAME`.
- If the project has no priorities file and the assignment or accepted decisions establish the goal, run `spydell check next --brief "GOAL"`. Pass the actual user outcome as one argument. In `brief`, check open tasks, constraints and overlapping paths against the goal. Use `match` to decide what to check first. Compare `ties` for equal matches. Follow links only for disputed or missing evidence. Request the full draft when preparing the priority table.
- If the queue is already defined or the goal is still unknown, run `spydell check next`. On `draft`, recover the goal from the sources. Ask the owner only about a material choice.

Keep the specified roots and store. For MCP, call `execute` with `operation=next` and `arguments` containing `brief` or `change` as applicable. Use `arguments={}` for the whole queue without filters. If the installed CLI lacks `--brief`, use the standard `check next`. If the check is unavailable, report the gap and propose a provisional order based on the documents. Planning grants no permission to execute.

Choose the nearest end-to-end outcome and its mandatory prerequisites first. Defer extras. Check pauses, replacements, archives, overlapping paths and shared resource availability. Row order alone cannot establish dependencies. You must resolve ambiguities using the conflict resolution section of the [shared rules](../spydell/references/entry.md).

Check sources and outcome criteria against the [profiles](../spydell/references/profiles.md). State the goal, first task and its verification criterion, what it unlocks, independent branches and reasons to wait. Give brief links to supporting evidence. For planning alone, finish with a reply without writing files.

## From plan to result

If the assignment includes execution, continue in the same turn.

1. Choose the build specified by the task conditions. Before editing, open [scenario verification](../spydell-qa/SKILL.md#verify-a-scenario) and check paths already implemented. Retain an observation or gap for each criterion. If a tool fails, immediately follow the recovery step in that section.
2. For a reproduced defect, follow [implementation](../spydell-implement/SKILL.md) within the authorized scope. Handle `trial` separately from a blocked change. Continue available checks on the existing build.
3. After the fix, repeat the failed check on the new build.
4. Only after QA, run [final verification](../spydell-verify/SKILL.md) for the change with `spydell check action --action verify --change NAME --build BUILD` or through [MCP](../spydell/references/entry.md#границы-действия), even if blocked. Report `strict_valid`, `evidence_complete` and `progress`. Give an observation or a specific blocker for each criterion. Distinguish the scenario result from acceptance of the change.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
