# Tasks and direct dependencies

Follow the [specification language guide](language.md) for terms and wording.

Use `to-tickets`. Check the document set and open design questions. Seek approval for changes to outcomes, commitments or scope, and whenever the project or owner explicitly requires it. Agree on any new test boundary separately. If the assignment already covers the full set of documents, moving on to tasks needs no further approval.

Split work into observable outcomes that each fit in one fresh session. Take a narrow feature through the layers it needs. For example, check a retried save by looking for a single record in storage and a confirmation in the client. For a migration, separate expansion, migration with checks on both versions, and removal of the old path once consumers confirm. Include tests, documentation and an acceptance criterion in each task. Link it to the scenario through the matrix. Check overall integration separately.

Link each task to the [engineering decision](engineering.md#before-coding) in the design. Include [scope and criteria](engineering.md#set-scope-before-work-and-check-it-afterward) in the existing plan.

When creating a task, you must specify profiles and required specialists for each action as described in the [task assignment](../../../docs/reader.md#поручение-задачи). Check the profiles against the scenarios in the matrix. Let the utility select the primary skill.

<a id="цель-эпика-и-mvp"></a>

## Epic goal and MVP

Start with Matt Pocock's tracer bullet. Choose one narrow path that already demonstrates the epic's main benefit. Name the observable outcome and the smallest check. Take the path through all necessary layers. Include a dependency only if omitting it would prevent the demonstration or violate a mandatory condition. For example, after a disconnect, the user opens the saved record exactly once. Leave export, appearance settings and extended testing for later.

Check the epic's position in the [project queue](../../../docs/reader.md#очередь-проекта) against the owner's decisions and the roadmap. Separate preferred order from required dependencies. When moving work, preserve conditions from the preamble, headings and individual items. Mandatory acceptance must be listed separately from the MVP. Resolve disputes over order using the [selection rules](entry.md#choosing-when-sources-conflict).

To enable automatic selection of the next step, record the [tree in tasks.md](../../../docs/reader.md#цель-эпика-и-следующий-шаг). Link the project goal to the initiative's concept and requirements. State the benefit in the epic heading and each task's contribution in the task. A subtask delivers a verifiable part of the outcome. One executable item is enough for a standalone task. For each branch, ask what would stop working in the MVP without it. If nothing would break, keep it out of the MVP dependencies. Account for [parallel execution](execution.md#handoff-and-integration).

<a id="оценка-исполнения-задачи"></a>

## Task execution estimates

When preparing a new list, the lead assesses each task for risk, complexity, testability and dependencies. On each `- [ ]` line, write `Execution: <class>/<effort>; Parallel: <ID or none>; Basis: "<reason>"` without line breaks. Classes are `strong`, `medium` and `light`. Effort levels are `low`, `medium`, `high` and `max`. Give each task its own recommendation. For `Parallel` candidates, check dependencies and whether the task can be split into independently verifiable parts while preserving the overall outcome and acceptance criteria. Note any uncertainty about shared files, contracts, migrations or environments in the rationale. Independence remains provisional until technical design. Follow [orchestration](orchestration.md) for actual execution and model selection. A recommendation grants no permission to run.

Keep older plans that lack these fields intact unless asked to revise them. A list without explicit dependencies stays sequential. In a plan with explicit dependencies, a missing recommendation alone does not invalidate verified dependencies. The lead repeats the assessment before execution.

Write each new rationale as a double-quoted JSON string, for example `Basis: "the check depends on 1.1". Depends on 1.1.`. Escape internal quotes and backslashes as in JSON. Keep control fields `blocked-by:`, `allowed-paths:`, `repository:`, `Areas:` and tags `[profiles: ...]` and `[required-skills.<action>: ...]` outside the rationale. End the rationale with a period or another separator before the next field. An unclosed quote or ambiguous entry stops graph parsing. Keep the actual dependency field separate.

## A single plan

Before preparing linked resources for a batch, use the [bundle preflight](../../../docs/reader.md#bundle-preflight). Share the result across workers using the same planning root and revision. Recheck after changes to the inputs or history.

Draft the links with [`check matrix --markdown`](../../../docs/reader.md#выборка-задачи). Look for gaps and provide exact task and check numbers. Preserve manual explanations.

Write a completed item using MCP `execute`, `operation=resource`, `arguments.change` and `arguments.resource.kind=task` in the [utility's format](../../../docs/reader.md#задачи-требования-и-проверки). Use [resource_edit](../../../docs/reader.md#изменение-существующей-записи) to change an existing item. Use the returned number and link.

Give new items in `tasks.md` stable numbers and list only direct blockers in their descriptions. Each predecessor supplies a specific, verifiable prerequisite. Numbers, section order and group letters create no dependencies. Keep the literal dependency field shown in this example for an agreed S03.

- [ ] 1.1 The server accepts both old and new requests. Check both versions against S03-K and update examples. Execution: strong/high; Parallel: none; Basis: "shared compatibility contract". Depends on none.
- [ ] 1.2 Retrying through the UI after a lost response leaves one record. Verify S03 and update the help text. Execution: medium/medium; Parallel: none; Basis: "relies on the verified server contract". Depends on 1.1.

When replanning, keep existing numbers and actual completion marks. Leave a legacy sequential list intact until migration of the entire graph is agreed. Mixed formats block work. After writing, run the `tasks` check. Fix missing links, duplicates, cycles and premature completion marks before handoff. Show each task's outcome and direct dependencies. Do not publish tasks, start implementation or maintain a second tracker.
