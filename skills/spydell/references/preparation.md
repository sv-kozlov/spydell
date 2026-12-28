# Preparing a specification

For terminology and wording, see [specification language](language.md).

## Where to stop for each assignment

1. Check the source files, current specifications, active changes, manual edits and [boundaries](entry.md). When resuming, open every declared file. One existing scenario cannot establish full coverage of all capabilities. Preserve manual edits.
2. Before creation, check `openspec context --json` and `openspec list --json` in the selected root. For an empty skeleton, use `openspec new change <name> --schema spydell`, verify the paths created and stop. Never reinitialize the project. If another schema is in use, continue under its rules.
3. For an existing package, request a `spec` check. For a single step, take one available document and stop after it. Before writing it, read the rules, template, dependencies and paths from `openspec instructions <type> --change <name> --json`. Verify them on disk. Recheck status after writing. Preserve any stage explicitly declared as skipped under the schema, along with the reason. Omit empty files.
4. For a package through design, follow the procedure below and obtain the required independent [specification review](../../spydell-spec-review/SKILL.md). For a full package, add [tasks](tickets.md) before the final independent verdict. Recheck the plan revision after any plan change. When the request covers one document, identify missing supporting information and leave the other documents unwritten.

## From goal to design

Use the `to-spec` method. In the proposal, link the problem, benefit, roles, end-to-end stories and boundaries to capabilities and checks. Find a case where the literal criterion passes but the outcome is lost. Clarify the promise before design. If there is no main specification, establish existing guarantees from tests and consumers. Use ADDED only for the affected scope. Distinguish the current baseline from proposals and actual behavior.

For each capability, create a delta with observable conditions and outcomes. Include negative outcomes, failures and retries wherever they change the criterion. Link scenarios to checks in the matrix by path, requirement and name. Resolve ambiguous names.

Write a completed requirement and its scenario through MCP `execute` with `operation=resource`, `arguments.change` and `arguments.resource.kind=requirement` using the [utility format](../../../docs/reader.md#задачи-требования-и-проверки). Use the returned identifier and link.

For check planning, see [strategy and plan](test-strategy.md).

The design describes the mechanism, risks, migration and rollback. Specify the public verification boundary, behavior and limits. Agree on any new boundary before defining tasks. Handle mismatched baselines and open product choices using the [decision rules](dialogue.md).

For implementation design, see the [engineering reference](engineering.md#before-coding). If the text is unavailable in the assignment or installed skill, request `spydell ask engineering --source guide --action spec`.
