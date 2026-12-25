---
name: spydell-roadmap
description: >-
  Build an initiative roadmap from the concept, decisions and requirements. Identify epics, slices,
  causal dependencies, delivery waves and conditions for parallel work. Replan after a wave. Keep
  Wayfinder decision maps and technical OpenSpec tasks separate.
---

# Spydell Roadmap

Only the full Spydell route (multiple capabilities or waves) needs a roadmap. Follow the [coordination protocol](../spydell/references/sdd-coordination.md) and [planning methods](../spydell/references/planning-methods.md).

## Inputs and boundaries

Use the concept, decisions, requirements, existing capabilities and constraints. For revision, also use the verified implementation of the previous wave, its review and QA. If information is scarce, produce a provisional roadmap with open questions. Keep blocked slices out of ready states. Deliver `roadmap.md` following [artifacts.md](../spydell/references/artifacts.md). Do not create code, changes, tickets or environments from the plan. Never invent dates, staff availability or estimates.

When embedded, the lead owns the conversation and `map.md`. Update the roadmap and return questions. When working independently, use `spydell-grilling` only for material priorities, boundaries and trade-offs. Start with a brief map of epics, slices, dependencies, waves, open decisions and what you need from the owner.

Give three views of one plan, optionally as sections in one document. The product view explains value and order. The delivery view covers epics, slices, mandatory, deferred and excluded work, and acceptance. The execution view covers dependencies, resources, integration, release and evidence. Distinguish preferred priority from technical blockers. A topological layer implies no calendar commitment.

## Build the roadmap

1. Link requirements to goals and decisions. Prioritize by value, strength of evidence, risk and urgency. Estimate effort only with a basis. Favor user experience over implementation convenience. Complete fewer slices, put the primary scenario first and justify every option. Users include API consumers and code maintainers. If an epic can be omitted or covered by existing functionality, a rule or configuration, use the [decision ladder](../spydell/references/method.md) and move it out of scope with a reason. The owner decides.
2. Split independently valuable epics into narrow vertical slices. A slice is the smallest increment that delivers the main benefit. Use one change for a small epic and split large ones. Fit each slice's change into one apply session. Aim for up to 15 tasks and split larger sets. When new behavior requires preparatory refactoring, isolate it in a slice or the first task group. Keep it separate from behavior changes. Distant waves need no detailed tasks. For the nearest dependent wave, prepare a provisional change without tasks.
3. Separate the value hypothesis (why A helps the goal) from the execution dependency (what outcome of A is needed by B). Treat unverified effects as hypotheses.
4. For a blocking dependency, record the required outcome, reason, type (product, decision or knowledge, contract, integration, resource), readiness criterion and evidence. State whether it blocks start, integration or release. A preferred order alone creates no blocker. Level A design is a decision dependency before `ready-for-spec`. Level B design gets a separate slice with a contract dependency. Shared design runs one wave ahead. See [ux-design.md](../spydell/references/ux-design.md).
5. Run `python3 <spydell>/scripts/check.py roadmap roadmap.md` to detect a roadmap without slices, missing references, cycles and `ready-for-build` with open decisions. For cycles, reconsider slice boundaries, a shared prerequisite or the dependency condition. Assign no waves to unresolved cycles. Take product choices to spydell-grilling. Keep hypothetical decompositions separate from the active plan.
6. Group waves by available outcomes and shared value. Reserve Wave 0 for a specific blocker. Avoid front-loading all infrastructure. Migrate an internal API with no external consumers in full, removing the old one in the same wave. Use expand–contract for external contracts and data. Separate deployment from activation through flags and staged rollout.
7. For each wave, record the resulting state and entry and exit criteria. For migrations, cover reversibility, data, compatibility and rollback after design. Mark the wave where a trigger from the map requires revisiting a simplification.
8. Before technical design, parallelism is only logical. Afterward, check shared contracts, capabilities, files, migrations and environments. Separate branches alone cannot prove independence. Keep shared contracts (data schemas, message formats, interfaces) in one queue under one owner. Run behavior slices on top in parallel. The coordinator handles integration. For cross-repository slices, see [multi-repo.md](../spydell/references/multi-repo.md). For distributing work across agents and sessions, see [orchestration.md](../spydell/references/orchestration.md).
9. Never make a slice wait for an action the owner has deferred or prohibited, such as publication, release or external approval.
10. Before handing the first wave to OpenSpec, show the owner the slices, their granularity, blocking dependencies and what could be combined or split. Record the answer as a coded decision on the map. Until then, the roadmap is provisional.
11. Cover every requirement and justify every slice. Avoid marking all distant work `ready-for-build`.

## Slice card

```text
Stable ID / title / goal and requirement links
Outcome and acceptance / included / excluded or deferred
Decisions and unknowns / degree of certainty
Predecessor -> required outcome -> why needed -> readiness criterion
Dependency type / start, integration or release / evidence and confirmation owner
Wave / resulting state / conditions for parallel work
Исполнение: <class>/<effort>
Параллельно с: <slice IDs>
OpenSpec change / capabilities (ADDED or MODIFIED) / current source revisions / post-implementation checks
```

The states `candidate`, `needs-decision`, `ready-for-spec` and `ready-for-build` belong to the plan, separate from OpenSpec status. Preserve IDs when reordering.

Keep the following machine-readable labels verbatim for `check.py` and the dashboard ([artifacts.md](../spydell/references/artifacts.md)).
Under `## Срезы` use the columns `ID | Срез | Волна | Состояние | Предшественники | Change | Репозиторий` and optionally `Исполнение | Параллельно с`.
Below the table, describe each slice in a `### <ID> — title` card. Identify open decisions there with `R<n>_Q<n>` codes. Without a table, the utility reads the card fields `Предшественник:`, `Состояние:`, `Волна:`, `Change:`, `Исполнение:` and `Параллельно с:`.

## Wave execution plan

For the wave entering implementation, add a roadmap section listing parallel slices and why they are independent (check paths, contracts, migrations and environment using [orchestration.md](../spydell/references/orchestration.md)), concurrent executor count, the wave lead's class and effort, and the trust level for any autonomous run.
On each slice card, put `Исполнение: <class>/<effort>` and `Параллельно с: <ID>` on separate lines. List only same-wave slices without a predecessor relationship.
Use the exact class values `сильная`, `средняя`, `лёгкая` (strong, medium, light) and effort values `низкий`, `средний`, `высокий`, `максимальный` (low, medium, high, max). For example, write `Исполнение: средняя/высокий`.
Specify class and effort. The execution environment's `models.md` selects the model. Distinguish logical parallelism before technical design from confirmed parallelism afterward.

## Capability map

Before handoff to OpenSpec, map slice → capability (an existing path from `openspec list --specs` or a new name) → ADDED or MODIFIED → change → wave.
If two changes in a wave both mark the same capability MODIFIED, order them, merge them or extract a shared prerequisite. Name capabilities for stable system behavior rather than slice activities. Diagram the dependency graph and capability map following [planning-methods.md](../spydell/references/planning-methods.md). Omit dated Gantt charts.

<a id="стратегия-тестирования"></a>

## Test strategy

On the full route, include a 10–15 line roadmap section covering manual QA ownership, environments, acceptable risk, nonfunctional checks, browsers and devices, data and automation scope. Route decisions through spydell-grilling. Establish facts about frameworks, CI, environments and seed data yourself. The strategy affects slicing, dependencies (environments and data are resource dependencies, manual gates are release dependencies) and slice acceptance. Keep testing within delivery waves except for a blocking test infrastructure slice and pre-release regression at the owner's request. Keep code quality thresholds in `CONSTRAINTS.md` without repeating them here.

## Revise after implementation

Follow [wave-review.md](../spydell/references/wave-review.md). Prior specs alone cannot prove readiness. Check code, build, evidence and changes to contracts, UI and decisions. Update dependencies and subsequent slices. The lead requests independent `spydell-spec-review`. A roadmap author cannot declare their own plan reviewed. Dependent specs remain provisional until checked against the predecessor.

Collect accumulated amendments to implemented contracts in one change until the owner closes the list. Insert a wave with its own ID without renumbering. Identify the later specs it affects. In OpenSpec, use MODIFIED against archived specs. For multiple changes use one coordinator and one shared acceptance report. Start the roadmap with the current state and nearest gates. Put wave history below.

In chat, provide links and key decisions. Omit the full backlog. End with a final “Unverified: …” line in the user’s language.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
