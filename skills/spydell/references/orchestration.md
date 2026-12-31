# Sessions, context, work assignments and model classes

## Context

Carry context in repository files. Conversations can be compressed, truncated or deleted. Before ending a session, the author
updates “State” and “Next step” in the map and writes a brief using the handoff template ([artifacts.md](artifacts.md)).
A handoff is adequate when a new session can continue from the map and links without asking about past work.

Within a session, delegate extensive reading to subagents. Bring conclusions and links into the main context and leave raw output out.
Discard failed attempts and their output, long tool listings and superseded drafts first.
Retain the task statement and constraints, current error or failing test, file being edited, and safety and data restrictions
until the end. Keep the active task at the end of the context and stable rules at the beginning.

At a phase boundary, consider these options in order. Continue in this session if the next phase builds on what you just read.
Start a new session with a brief for a fresh phase or a full context. Use a subagent for a side question.
Compact context as a last resort. Act before the context overflows.

## Session types

| Type | Available context | Use |
| --- | --- | --- |
| New session | Files and brief | See “When a new session is required” below |
| Dependent session launched by and reporting to the lead | Files and brief | Parallel slices and repositories in a wave, specialist work |
| In-session subagent | Brief | Short tasks that return within the turn, including execution, verification, fact gathering and routine work |
| Fork inheriting the conversation | Everything, including the author's biases | Only for a brief follow-up that requires this exact conversation before its history grows long |

## When a new session is required

- Each new wave, including the lead. Supply the map, roadmap, previous wave's acceptance document, “Review requirements”
  and run contract.
- A change of role on the same slice, such as analyst → developer → QA. Start each role from the artifacts. Exclude the previous role's reasoning.
- Independent checks, including spec review, code review, QA runs, retrospectives and the challenge cycle. Use a new session or a subagent
  without the author's context. Never use a fork for these checks.
- Parallel slices and repositories in a wave. Give each its own dependent session.
- Resuming after a lost session or context overflow.

The same session may cover interview rounds at one level, the author's work on a slice including review fixes,
and the entire code or spec route.

## Dependent sessions

The wave lead launches a dependent session with a brief. Return decisions with codes and links. Only the lead edits the map.
Use the map's “Sessions” section to coordinate work and recover lost sessions. Its fields are
session | role | slice | repository and branch | lead | state. For launch options by environment, see [usage.md](usage.md),
“Starting sessions”.

<a id="перед-каждой-задачей"></a>

## Before each task

Use the [task scope](engineering.md#set-scope-before-work-and-check-it-afterward) for both the assessment and subsequent review.

The lead assesses every assigned task before execution, even when a worker is invoked directly or an older plan has no recommendations. Reassess whenever conditions change and after merging a predecessor.

1. Check the task, readiness and current baseline. Consider running it alongside other ready tasks and splitting it into independently verifiable parts that preserve the overall outcome and acceptance criteria. Check dependencies and overlaps in files, contracts, migrations, data and environment. Allow concurrent writes only when independence is confirmed.
2. Compare execution in this session, by a subagent and in a dependent session. Consider availability, permissions, isolation, budget, handoff and integration costs. Weigh the `Execution` recommendation against risk and verifiability. Choose an appropriate permitted model and reasoning level if the environment supports selection. Explicit owner choices and active restrictions take precedence.
3. Before launch, record the task number, decision and rationale in the work log or handoff. Include the execution method, candidates for parallel work, actual model and reasoning level (or indicate what is unknown), and the reason for any departure from the plan. If writing was not assigned, return this information in your reply. Include the criterion and boundaries described below in the handoff.
4. If delegation, the model or the required isolation is unavailable, state the limitation and choose a permitted sequential method. If no method is permitted or a mandatory independent check is impossible, leave the affected task and its dependent work open. Report a launch only once it has happened. When results arrive, check integration and readiness of subsequent tasks.

A plan recommendation grants no authority. Keep the sequential order of a legacy list without explicit dependencies. An explicit dependency graph lets you reassess independence even without previous assessments.

## Assigning work

**Answer these questions before assigning work**

- What blocks other work and must go first?
- Which work streams are independent?
- Where is there shared mutable state, such as a file, branch, schema or key?
- What is the smallest safe unit you can verify separately?
- Will integrating the results fit in the lead's context?

First eliminate shared mutable state by giving each worker a separate output. Serialize work only when a single shared
writer is a genuine invariant.

**Task breakdown.** Each task is an independently verifiable vertical slice that fits in one context window for the worker.
Aim for up to five files and split larger tasks. Address risky unknowns first. Schedule a shared contract one batch
ahead of tasks that build on it. For broad refactoring, use expand → migrate in batches → contract. Make each batch a task.
Check independence across paths, contracts, migrations and environments. Separate branches alone prove nothing.

**Automate first.** If one script can process all units in a single pass, use it in place of assigning them to agents.
Delegate when units require judgment or you cannot build a tool. Do the first unit of repetitive work yourself
and turn it into a recipe or script.

**Parallel or sequential.** Run workers editing code in parallel only when you have verified that their paths are independent.
Otherwise run them sequentially. Fact gathering, exploration and different kinds of checks can run freely in parallel.

**Shared environment.** Assign one person or agent to deploy to each shared target. Coordinate replacements with active checks and pass the deployed build to QA. Keep isolated environments independent. Follow the [build check](../../spydell-qa/SKILL.md#shared-environment) for test results.

**Isolation.** Give each task its own worktree and branch. Allow one writer per branch and file. Workers communicate
only with the lead through their replies.

**Brief.** Follow the “Handoff between skills” template ([planning-methods.md](planning-methods.md)). Link to files
instead of retelling their contents. Include the goal and scope, editable paths, prohibited paths and actions, evidence
of completion, reply format, class and effort. For a dependent task, include the predecessor's verdict and key findings.

**Worker's reply**

- Status `PASS`, `ISSUES`, `BLOCKED` or `NEEDS_CONTEXT`. Never report `PASS` when unable to verify.
- Branch and revision.
- Work completed, one line per item.
- Inputs used (links and revisions) and remaining assumptions.
- Doubts, including any uncertainty even with `PASS`. The lead decides whether to investigate before merging.
- All substantiated findings with locations. Keep going after the first.
- Outstanding work and proposed next steps.

Workers from other toolkits return their own statuses. Map them by meaning, with “done” → `PASS` and “done
with caveats” → `ISSUES`. Match the rest directly or ask the worker for clarification.

**Integration.** Merge each completed task into the wave branch yourself or through a merge subagent. Run checks,
recalculate which tasks are ready and launch them immediately. Read the diff and artifacts alongside the worker's summary.
Keep raw output out of your context. Treat a merge conflict as a separate task depending on both sides.
Before launching dependent work, have another agent briefly review any prerequisite task (shared contract, data and
migrations, shared module) against the spec. Otherwise a defect may surface only at wave acceptance, after all dependent work.
Finish by checking the integrated result.

<a id="помощь-при-сбое"></a>

### Help with failures

For `spydell delegate`, follow the [tool's decision and retry limit](../../../docs/reader.md#initial-checks). On retry, pass only `retry.instruction` within the assignment context. For other retries, follow the protocol and limit below.

The lead checks the version and verification result. Reproduce the failure only if evidence is insufficient and you have permission. Pass along only the violated condition, observation and check location. For `NEEDS_CONTEXT`, identify one missing piece and what it would help distinguish. The lead checks access and provides a precise link or permitted excerpt. Leave dependent work open if the data is unavailable.

- Ambiguity → clarify the brief.
- No reply or lost connection → resend the same brief once.
- Context overflow → shrink the task.
- Tool error → check the environment and availability of the check.
- Repeated failure → compare conditions and results, change the hypothesis or return the task to the lead.

After two unsuccessful retries, treat the task as a gap. Record it in the run log and map, return it to the lead and split it again.
A gap never counts as a pass.

### Structure and limits

Use at most three levels. The lead and workers may have intermediate coordinators only for a broad program.
Claude Code subagents cannot launch subagents. Use dependent sessions for the next level. Default to at most three
parallel workers. Specify larger limits in the run contract ([autonomy.md](autonomy.md)). During an autonomous run,
reconcile the log with live state at each task and wave boundary. Check for open branches, stalled workers and gaps.

## Model classes and effort

Use two dimensions. **Class** determines which model to use. **Effort** determines how much it reasons. Specify both
by work requirements so a plan written in one environment can run in any other. The project's `models.md` table maps
available models to classes (see “Model discovery” below). For examples of environments, see [usage.md](usage.md).

| Class | Required capabilities |
| --- | --- |
| strong | Interpret ambiguity, synthesize across multiple steps, handle broad context across many files and documents, call tools reliably and fail rarely and visibly |
| medium | Follow a precise spec with acceptance criteria without needing interpretation and retain the task context |
| light | Follow a recipe for routine work that a program can verify cheaply |

Effort levels are low, medium, high and max. Each environment maps them to its own reasoning level or thinking budget.
Where no such setting exists, move up a class for high and max.

Use an inexpensive model with low effort when errors are cheap to catch. Use a strong model with high effort
when errors are silent or costly.

Raise the model class for ambiguity requiring interpretation, costly or irreversible errors (see the [simplification rules](method.md)
for safeguards that must stay in place), broad context across files, repositories or documents, novelty without a project precedent,
poor verifiability (no test or program to catch errors), synthesis and writing for an owner decision.
Raise effort within a class for long reasoning chains over narrow context, including edge cases, concurrency,
debugging and proofs.

Lower class and effort for precise specs with acceptance criteria and test seams, routine work with a recipe,
collection without synthesis, results easily checked by tests, a linter, `check.py` or `openspec validate`, and a detailed
brief marked “read the detailed level”.

| Work | Class / effort | Raise when |
| --- | --- | --- |
| Lead, orchestration, integration | strong / high | — |
| Concept, owner interview, requirements, behavior contract, roadmap | strong / high | — |
| Code exploration and fact gathering | light or medium / low | conflicting sources → strong |
| Synthesizing an explanation or conclusion from collected material | strong / high | — |
| UX options and decisions for the designer | strong / medium | — |
| Mockups from an approved layout and `DESIGN.md` | medium / medium | new design system → strong |
| Specs from agreed requirements | medium / medium | complex edge cases, shared contracts → strong |
| Technical design | medium / high | module boundaries, data, concurrency → strong |
| Task breakdown and wave execution plan | medium / medium | shared mutable state across slices → strong |
| Implementing a defined task, tests | medium / medium | safeguards → strong, debugging → high |
| Routine work with a recipe, codemods, template-based collection | light / low | — |
| Code review | medium / high | security, data, contracts → strong |
| Spec review, challenge cycle | strong / high | — |
| QA plan and strategy | medium / medium | — |
| Executing scripted QA steps | light / low | unexpected behavior → medium |
| Exploratory testing | medium / medium | risky UI → strong |
| [Editing](methods/index.md) pass, link checks, running `check.py` | light / low or a program | — |
| Retrospective and self-review of lessons | medium / medium | costly failure → strong |

- Separate collection from synthesis. Workers using inexpensive models collect material and a strong model draws conclusions.
- A stronger model handles the first unit of repetitive work and creates a recipe or script. A light model repeats it.
- Use a reviewer other than the author, at least as capable as the author. For decisions, contracts and production code,
  use a different model family through another environment's CLI ([usage.md](usage.md), “Starting sessions”). Report
  any unavailability explicitly.
- On failure, follow the [help rules](#help-with-failures). Raise effort or model class only when evidence shows that the worker lacks the required capability.
  Use a strong model immediately for work affecting the safeguards above.
- When a task type consistently passes the gates on the first attempt, you may lower the class or effort for subsequent tasks of that type.
- Record class and effort in the brief, and model, class and effort in the run log. Frequent escalations for one task type
  are a signal for [spydell-retro](../../spydell-retro/SKILL.md). The run contract may override the table.

## Choosing workers

During initialization, read `delegation.options` and the saved choices in `review` and `tasks`. If MCP lacks the terminal environment, check [local availability](../../../docs/reader.md#selecting-executors) with `spydell init --inspect --json`. Keep keys out of the conversation.

Ask the outstanding questions together in the client's standard form. Keep review and task execution independent. Offer the current session’s model first for each role. Explain that this keeps review internal. Show detected alternatives with their evidence, a custom client and the option to disable external work. Group long lists by client or provider. A configuration or key alone proves neither account access nor permission to send data. Run an online account check only on request.

Save explicit answers via [init options](../../../docs/reader.md#selecting-executors) using the corresponding `selection` fields. With `tasks=current` or `tasks=unavailable`, work locally within the assignment. Decide on review separately under the [review rules](verification.md#external-assessment). Use the [common format](../../../docs/reader.md#assignment-for-any-client) to hand work to a selected external client. A single failed call does not change availability.

## Model discovery

On the full route, run discovery before planning execution of the first wave and before drawing up an autonomous run contract
if the project's `models.md` is missing, more than a month old or a model listed there failed to launch.
The code and spec routes use the current session's model.

1. Start by [choosing workers](#choosing-workers). Check launch methods and environment restrictions for available roles. Test a model only with separate permission and monitor usage. Never read keys.
2. Clarify outstanding decisions about budget, permitted recipients and materials to share. For review, follow the [review rules](verification.md#external-assessment).
3. Write `models.md` in the `.spydell` artifact root ([artifacts.md](artifacts.md)). Use one row per model with the environment
   and launch method, class from the capabilities table above, how to set effort or “none”, context size, startup cost,
   whether a launch was tested and when.
   Use these launch commands for the run contract.
4. Express recommendations in the roadmap, `tasks.md` and briefs as class and effort. Use `models.md` in the execution
   environment to resolve them to specific models.

## Matching workers to skills

A Spydell step specifies the competence required. Keep role names from other toolkits out of the step.

| Step | Worker competence |
| --- | --- |
| Requirements, business rules, multi-party processes | Requirements and business rule analysis |
| Technical design, module boundaries, integrations | Architecture |
| Interface design levels ([ux-design.md](ux-design.md)) | UX and UI |
| Apply | Development in the slice's stack |
| `spydell-qa` | Testing |

Look for workers at runtime in this order. Check project skills and agents, then specialist agents from installed toolkits
using the role catalog and artifact registry for the installed version (for example, the startup-team role catalog),
then a general-purpose agent. When you find a specialist, include the Spydell procedure, stopping point and paths
in the brief. Provide the file set and use the worker's registry for paths to its own artifacts. If none is available,
have a general-purpose agent follow the Spydell procedure. Keep external role names, profiles and artifact IDs out
of Spydell documents. Toolkits change and hardcoded names can cause silent invocation failures.
