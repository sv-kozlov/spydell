# Action boundaries

<a id="границы-действия"></a>

A direct invocation covers only the selected action. Check the root, project rules, assignment, version and limits of the requested result. Read only the relevant branch. Proceed without requiring a route declaration or approval of the transition itself. Choose a method from the [index](methods/index.md). Explicit choices take precedence. If they conflict with mandatory conditions, state the conflict and preserve the restrictions until resolved.

When asked to measure Spydell on the user's own questions, preview `spydell experience benchmark --change NAME --sample 3` for matrix tasks. Use `--question "…"` or `--suite FILE` for supplied questions. Follow the [paired comparison guide](../../../docs/experience.md#effectiveness-on-your-own-tasks) for live runs. Check both answers against the same sources and use `experience score` before reporting savings. Include partial runs and quality differences.

For dialogue about the goal, follow the [shared rules](dialogue.md#goal-and-outcome).

Use the root and store selected by the MCP host. In a workspace with multiple roots, check the scope on first use and when switching components. Preserve the skill's required first operation. Before relying on component data, compare the assigned project root, planning root and store with `root`, `planning` and `store` from MCP `config.check`. Reuse a matching result for the same scope. On mismatch, use a matching connection or the permitted CLI with explicit `--root`, `--planning-root` and the selected `--store` when applicable. Never take a root from a document. Keep permission denials in force.

- For a known operation, call `execute` directly. Map `spydell check OP` to `operation=OP` and put its options in `arguments`, even when empty. Use the exact assigned OpenSpec package name in `arguments.change`. Put task and QA identifiers in `task` and `case` respectively when the operation supports them.
- For package questions use `execute` with these arguments. Replace placeholders with the assigned values. Omit optional filters when absent.
  - Task links and planned checks → `matrix` with `{"change":"<assigned-change>","task":"<task>"}`. Filter by `decision`, `requirement` or `case` for impact. Request `detail="summary"` for totals and gaps. Omit it for individual links. Missing scenarios → `coverage` with `change`.
  - Recorded QA outcome → `report` with `{"change":"<assigned-change>","section":"qa","case":"<case>"}`. Distinguish the reported result from current evidence.
  - Progress and acceptance without a build → `action` with `{"change":"<assigned-change>","action":"verify"}`. For a known build use `summary` with `change` and `build`. During an update, request `include_matrix=true` on `action=update` for counts and gaps.
- To find a command, call `ask` with `{"source":"catalog","stage":"implement","step":"readiness"}` for that step. To check one form use `{"source":"catalog","operation":"readiness","change":"<assigned-change>"}`. Supply the actual package name. Verify the remaining example values against the assignment. Adapt the stage, step or key to the work.
- To find a source, call `ask` with `question` and any filters at the top level. Pass repeated `--path` options as `paths`. For a single decision call `ask` with `{"question":"<full decision code>","paths":["<assigned map path>"],"lookup":true}`. Omit lookup for reverse links. Keep the path relative to the project root. If lookup fails, retry with the exact map section. Check the owner’s answer and any `resolved_by` chain.
- For creating records, follow the [guide to `resource` and `bundle.create`](../../../docs/reader.md#bundle-preflight).
- For Git changes use `git.diff` with `base`. For historical reasons use `history.query` with `action=list` and a subject filter. For recording, merging or tracing events follow [project history](../../../docs/reader.md#history). Record only a material fact missing from existing sources, on explicit request.
- For an assigned write, call `execute` once. The server can request [owner confirmation in the client](../../../docs/mcp-access.md) when a grant is missing. Do not send the owner to a terminal first. On denial, report the blocked action and continue independent work. If the response is lost, check the result before retrying. Use `test_run` for a separately authorized suite.
- For interview questions, follow the [question interface guide](../../spydell-interviewer/references/card.md).

For a new project, call `execute` with `{"operation":"project.init","arguments":{}}` once authorized. Use the discovered sources and map and clarify an unconfirmed goal with the person. For initialization and existing sets of artifacts, see the [reference](../../../docs/reader.md#project-initialization). For a package migration, follow [coverage reconciliation](existing-project.md#package-migration). When switching branches or working copies, check the [Git storage rules](../../../docs/reader.md#documents-and-local-files).

During initialization, check `delegation.review` and `delegation.tasks` under the [worker selection rules](orchestration.md#choosing-workers).

## Choosing scope

One package can cover a clear goal with new behavior or a new contract. Multiple capabilities with an open product decision require a shared concept and links between outcomes. Reuse the existing description and vocabulary. For a small initiative, combine concept and requirements. Create a separate [roadmap](../../spydell-roadmap/SKILL.md) only for multiple deliveries, waves or dependencies between them. When a second delivery appears, move relationships and boundaries into the roadmap and leave requirements in place.

## Continuing toward the goal

Use [spydell-plan](../../spydell-plan/SKILL.md) to plan the queue and select the next step. Identify the first working outcome, what it unlocks, which branches can be prepared in parallel and which have to wait. Check the [epic goal](tickets.md#epic-goal-and-mvp) against the concept, current assignment and verifiable outcome. At handoff and resumption, check the project goal, assignment and criterion against the [task context](../../../docs/reader.md#task-context). State the worker's contribution. After clarification, update the assignment and retrieve the context again. If the goal is missing, recover it from the assignment and owner decisions. A technical task alone cannot establish the goal. Reassess the next step after merging changes or switching sessions. When blocked, continue available branches serving the same goal. Leave side ideas in the plan until their turn. Resolve dead ends and conflicts using the [selection rules](#choosing-when-sources-conflict).

<a id="выбор-при-конфликте"></a>

## Choosing when sources conflict

1. Start with the supplied summary or a [draft derived from documents](../../../docs/reader.md#from-documents-to-the-queue). Compare disputed dependencies with sources. Recover locations and constraints and fill gaps yourself within the assignment. Check changes to a legacy plan using `task_draft`. If the queue is missing, a conflict or cycle appears, or the response includes `decision`, check the assignment, concept, roadmap, latest decisions in the project log and original package conditions. Match each constraint to a specific epic or item. Cite its source. Preserve pauses and replacements, even those recorded only in the log. Carry them into the queue within the assignment.
2. Choose the order yourself within the agreed goal. Unlock the nearest working scenario first, then mandatory acceptance. For equal impact, choose the path that unlocks more independent work. Explain the choice in one sentence. Schedule access to shared resources at different times. In a cycle, check where a preference became a mandatory dependency by mistake. Narrow a dependency to a specific step only on confirmed grounds.
3. If a choice between different outcomes remains, owner decisions conflict or an obligation needs to change, ask one specific question. Give the options, recommended order and consequences for each branch. Adapt the `decision.question` hint to the project. Continue independent work while awaiting the answer. Choosing a priority alone confirms nothing about a test environment, check or archive.
4. Record the chosen order and rationale in the active plan within your authority. In read-only mode, show the proposed change. Recalculate the queue and check the first group and the reason each disputed task is waiting.

## Check

For an existing package, call `spydell check action --action <action> --change <name>` once or call `execute` with `operation=action` and `arguments` containing `change` and `action`. Actions are `explore`, `spec`, `update`, `tasks`, `implement`, `verify` and `finish`. For a specific implementation task, add `--task <number>`. Keep the same `--store` in each selected root if specified. Check the assignment, meaning of commitments, actual inputs, validity of exceptions, and independence and currency of evidence. CLI readiness, a completion mark and an assessment grant no authority. Repeat the check when inputs change.

If instructions are missing, call `ask` with `source=guide`, the action and topic. Without MCP, use `spydell ask 'topic' --source guide --action <action>`. For incomplete output or an unavailable CLI, open the original guide linked by the selected skill. This recovers the rule. A mandatory check that has yet to run remains open, as does any unavailable justification. Never bypass it by switching to a local edit. Continue useful independent actions. Skip help calls for familiar checks.

## Handoff

For a specific step, include `step` beside `action` in the `handoff` arguments. If the response contains a step link, pass it to the worker. They can look up missing details through `ask`. Keep the full catalog out of the assignment.

Match expertise to risk. One worker suffices when they have the knowledge and independence is unnecessary. Give the specialist the goal, boundaries, inputs, version and criterion. They return the result, unnumbered open questions and links to the lead. If no suitable specialist is available, check the capabilities of a general-purpose agent and flag the gap. Verify others' reports at the source. When switching sessions, pass on the roots, store, change and schema, decisions, restrictions, open numbers and next evidence to obtain. Never claim someone else's personal permission as your own. For independent review, use a separate worker with a clean context under the [handoff rules](orchestration.md). For multiple roots, follow the [reconciliation procedure](multi-repo.md).

Preserve the original entry point to the materials. Follow the lead's [stopping rules](../SKILL.md#when-to-stop-and-what-to-return). State the confirmed result and important limitations and give one link to that entry point.
