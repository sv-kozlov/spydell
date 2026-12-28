# Adopting Spydell in an existing project

## Package migration

For an existing package being upgraded, use the [matrix comparison](../../../docs/reader.md#matrix-comparison) before and after the edit. Reconcile the original scenarios, checks and tasks against the export and the QA plan. Identify an absent table, unsupported headers and a missing link separately. For unreadable inputs, keep the original and record the manual mapping and gaps. Compare each changed link with the approved scope. For test plan conversion, follow the [QA plan instructions](../../spydell-qa/SKILL.md#inputs-and-plan). Keep past attempts tied to the original revision.

## First adoption

Use this guide on first applying Spydell to a project that already has code, history, or documents but lacks both a
Spydell document set (`map.md` in `.spydell`) and changes using the `spydell` schema. On the code route, step 1 of
the work cycle ([SKILL.md](../SKILL.md)) suffices. On the spec and full routes, complete the steps below once, before the first document.

The main risk is changing undocumented behavior that someone relies on.
Apply the Spydell process to new work and leave existing behavior outside scope intact.

## 1. Survey the scope

Limit the survey to the assigned area. Collect the following.

- Project documents and decisions, including README, ADRs, RFCs, roadmap, QA runbook, and closed decisions in the tracker.
- OpenSpec changes in progress and their schemas via `openspec list --json`, and existing coverage via `openspec list --specs`.
- Verification information, including build and test commands, CI, and areas without tests.
- Work in progress, including branches, open PRs, and active changes.
- Risk areas, including workarounds, fragile modules, and untested behavior. For the design system, follow [ux-design.md](ux-design.md).

Record what you found.

- Link to project documents in the map's “Artifacts” section without copying them ([artifacts.md](artifacts.md)).
- Record accepted project decisions in scope under “Accepted decisions” using `R0_Q<n>` codes and source links.
  Treat these as owner decisions from then on. Only the owner can revisit them.
- Suggest that the owner add commands, conventions, and risk areas useful for future work to the project AGENTS.md.
- On the spec route there is no map. Put decisions and risk areas in the proposal, mechanisms and integration points in the design.

Finish when every item has a source link or an explicit indication that none was found.

## 2. Actual and intended behavior

Behavior observed in code establishes a fact. Keep it separate from decisions. When it differs from intent, documentation, or
owner expectations, add a question to the open frontier. Should the behavior stay, change, or become contractual?
Assume unusual behavior matters until you identify what created it and who relies on it ([method.md](method.md), “Alternatives”).

## 3. Baseline specs

The `openspec/specs/` baseline grows from archived changes. Describe only the capability the slice changes.
Document existing behavior with the first change that touches it.

- If `openspec list --specs` omits the capability, write its requirements as ADDED in the first change. Include both
  behavior being changed and behavior that the affected requirements must preserve. MODIFIED and RENAMED require
  a baseline spec. Without it, `openspec archive` stops with an error.
- In the proposal, identify which ADDED requirements preserve existing behavior and which change it. For disputes, follow section 2.

## 4. Characterization tests

Before changing untested behavior, write a characterization test capturing what the code does now, whether correct or not.
Put the test before the code edit in tasks. Tests for preserved behavior must still pass afterward.
Cover only the affected behavior. Refactoring untested code also starts with a characterization test.

## 5. Work in progress and other formats

- Finish an active change under its existing schema. Spydell gates (`check.py acceptance`, `qa`, `trace`)
  check changes using the `spydell` schema.
- Treat branches and PRs in scope as slice predecessors or separate work owned by the project owner. Change them only when assigned.
- The `check.py roadmap` command and dashboard read the `## Slices` table or slice cards
  ([spydell-roadmap](../../spydell-roadmap/SKILL.md), “Slice card”). A roadmap with neither yields `roadmap.empty`.
  Suggest that the owner add a slice table to the project roadmap or maintain initiative slices in the document set's
  `roadmap.md` with a link to the project roadmap.
