---
name: spydell
description: >-
  Lead an initiative, explore an idea, or complete, sync or archive an OpenSpec change. Review scope and
  overengineering against a commit or upstream. Improve, rewrite or edit human-facing text for clarity while preserving facts. Apply
  TRIZ to conflicting requirements. Analyze feedback loops, delays and cascading risks. Design AI
  agents, permissions and human oversight, or choose between agents, rules and scripts. Assess product
  or process value and plan how to compare costs and benefits.
---

# Spydell

Check the assignment and project rules. For file work, start with a terminal call. Use its output to verify access, including in temporary directories. Preserve the goal, accepted decisions, contracts, criteria, availability, data safeguards, limits and any explicitly requested method. Own the overall outcome. Do not start a second lead.

Spydell commands are available through MCP. Follow the [invocation rules](references/entry.md#action-boundaries).

**Short path.** Before each task, [assess execution](references/orchestration.md#before-each-task) and [set scope and criteria](references/engineering.md#set-scope-before-work-and-check-it-afterward). For an assigned local, reversible fix with unambiguous behavior, no changes to external contracts, data or migrations, and no tie to an OpenSpec change, make the fix and run applicable checks against those criteria. If requested, add regression tests and run them on the fixed version. Report the result in one line. Reassess scope before dependent work if a new obligation or risk emerges.

For a named method or a matching task, open the [method index](references/methods/index.md). Apply the method within the assignment and stop before the next action.
For a direct request to improve or rewrite human-facing text, apply [Editing](references/methods/unslop/guide.md) to the supplied text.

## Choose an action

Choose by the requested outcome. Proceed only as far as the assignment allows. When invoked directly, each stage retains its own boundaries.

- Plan the next cycle, prioritize work or choose what to do next in an OpenSpec project. Start with [spydell-plan](../spydell-plan/SKILL.md). Follow its [scope rules](../spydell-plan/SKILL.md#from-plan-to-result) for any further work.
- Explore. Separate facts, hypotheses and decisions. Check primary sources, examples and current constraints. For a complex initiative, clarify the overall intent before the details. You can finish without writing files. When uncertain, you must use the [interview guide](references/dialogue.md).
- Build the domain vocabulary with [spydell-glossary](../spydell-glossary/SKILL.md).
- Write specs, update documents or prepare tasks with [spydell-spec](../spydell-spec/SKILL.md).
- Implement the assigned part with [spydell-implement](../spydell-implement/SKILL.md).
- Review an existing screen or mockup with [spydell-ui-review](../spydell-ui-review/SKILL.md). Keep findings separate from design edits.
- Review unnecessary complexity and change scope separately using the [engineering guide](references/engineering.md#separate-redundancy-check).
- Plan checks using the [test strategy and plan](references/test-strategy.md). Assign cards, direct runs and API checks to [spydell-qa](../spydell-qa/SKILL.md). Hand off one assignment through `spydell test render`. The lead retains the other materials.
- Verify the result with [spydell-verify](../spydell-verify/SKILL.md).
- Finish using the [sync and archive guide](references/finish.md). Each action requires separate permission. Verification grants none.

**Reasoning from supplied facts.** When asked to solve a fully specified example, check each dependency against the current facts. Accept other conditions stated as satisfied without requesting confirmation again. Advice in a note creates no requirements on its own. If explicitly asked to read through a tool, do so and check the result before drawing conclusions. On failure, identify what remains unknown. Assessing a scenario grants no permission to run it.

<a id="полномочия"></a>

### Authority

**Before the first edit for a task in a change**, and when checking readiness from working files, follow the [implementer's instructions](../spydell-implement/SKILL.md), even for assessment alone. Read the scenario in `openspec/changes/NAME/specs/` relative to the planning root and the current contract if applicable. When the schema omits or explicitly skips a delta, use criteria from the schema documents. Before writing code or tests, run `spydell check action --action implement --change NAME --task ID` once. Use the supplied executable path if given. Do not edit task files without the check result. Read the files at the specified paths. Before declaring a file missing, check the path returned by the command in the selected store. Give one verdict across all applicable sources. The field `authorized: false` is constant. The current assignment grants authority within its scope. A discrepancy between code and agreed requirements is a defect to address when implementation is authorized. If mandatory sources conflict with each other, start with “Task blocked” even when the CLI returns `ready`.

For external and irreversible actions, see [when to stop and what to return](#when-to-stop-and-what-to-return).

Before each task, assess execution using the [orchestration rules](references/orchestration.md#before-each-task). For work on a change and handoffs, apply the [shared boundaries](references/entry.md). Use [profiles](references/profiles.md) to choose the scope and common criterion. Honor an explicit request for a built-in OpenSpec skill. For autonomous work, check the [run contract](references/autonomy.md).

Follow the [engineering guide](references/engineering.md#set-scope-before-work-and-check-it-afterward) to set the scope before starting and review the result against the same criteria.

<a id="остановка-и-результат"></a>

## When to stop and what to return

Honor outstanding requests and mandatory steps in the [wave procedure](references/wave-review.md) first.

**Done means stop.** A verified fix that succeeded on the first attempt completes the assignment. Report the result directly. No additional skill or handoff is needed. A question about who comes next can have the answer “no one”.

**Process review is a separate assignment.** Use [spydell-retro](../spydell-retro/SKILL.md#when-to-run) for a requested retrospective or to investigate a problem in how the agent worked. Before proposing one yourself, identify the event and check it against the linked criteria. Reuse an existing lesson for the same event.

When asked what can start, name the first useful step, what it unlocks and what can run in parallel. Explain any wait in terms of the task. On failure, distinguish available work, the obstacle and how to remove it. Report the new check result after a fix. Separate readiness from permission to execute. At handoff, check the note against current facts. Execution requires an assignment in the current session or a confirmed run contract. Yesterday's permission alone does not carry over. Say when a task is ready.

Choose the next step by the evidence still needed. If risk changes, name the new fact, its consequence and the remaining check. When authority, required information or a material decision is missing, pause only the dependent work. Continue independent work within the assignment. A request to explore alone does not authorize creating documents, changing code or calling external services.

Respect the file allowlist. If no separate note is needed, report in the reply. Give the result, limitations and one entry point to any materials. To support resumption, preserve the current state, open IDs, rationale and next step in the existing source or a brief handoff.

When reading or creating annotated links, apply the [link types](references/link-types.md).
