# Spydell artifacts

## Location

An initiative spanning multiple repositories has one home. Follow [multi-repo.md](multi-repo.md). “Project root” below means the root of that repository.

Identify the project root and look for existing sets of artifacts in `docs/.spydell/`, `doc/.spydell/` and `.spydell/`. For a new project, follow the [MCP initialization instructions](entry.md#action-boundaries). The utility creates `docs/.spydell/<project-slug>/` and the minimum links according to the [initialization rules](../../../docs/reader.md#project-initialization). If an existing set lives elsewhere, preserve it and resolve the location before creating another. Keep subdirectories within the root. Check the [Git storage rules for documents](../../../docs/reader.md#documents-and-local-files) at initialization, when switching branches or working copies, and before committing.

For work without a project, treat the environment's designated output directory as the root. Store the artifacts in `<output-root>/.spydell/<project-slug>/`.

Check all three supported locations before creating files. Reuse an existing hidden directory for this work. If you find a legacy `spydell/` directory without the dot, report the conflict and agree on moving the entire set to the canonical path you determined. Do not create a parallel `.spydell` directory. Obtain the user's permission before moving existing documents. Leave only one canonical set after migration.

Update existing canonical files in place. Avoid unnecessary dated copies and preserve unrelated user changes.

If the project's own documentation already contains the initiative's roadmap, QA runbook, review reports or handoff, link to them from the “Artifacts” section of `map.md`. Keep the map as the starting point for resuming work. Do not duplicate those documents.

## Contents

When the main `spydell` skill leads the full process, create both of the following.

- `map.md` — the canonical index.
- At least one document for the requested outcome, such as `concept.md`, `analysis.md`, `requirements.md`, `proposal.md` or `rfc.md`.

Create these only as needed.

- `artifacts/<run>/` — [measurement files](../../../docs/experience.md#measurement-files). Keep the result and a `spydell:evid` link to the relevant file in the map.
- `concept.md` — a coherent view of the idea before formal requirements.
- `roadmap.md` — epics, slices, dependencies, waves and links to verification results.
- `spec-review.md` — independent review verdict before implementation.
- `waves/<wave>/qa-plan.md` and `waves/<wave>/qa-report.md` — required for an implemented wave with a user interface. In an OpenSpec change, draft the schema artifact `acceptance/qa-plan.md` immediately after the specs. Use `acceptance/results.json` or `acceptance/qa-report.md` according to the [report format](../../spydell-qa/SKILL.md#report-and-defects). Follow the [test output rules](../../spydell-qa/SKILL.md#test-output).
- `waves/<wave>/review.md` — code and spec reviews, findings, rechecks and the wave's final outcome. For an OpenSpec change, store these in its directory (`acceptance.md` and `acceptance/`) and link to them from the initiative artifacts.
- Wave traceability matrix — `acceptance/spec-matrix.md` in an OpenSpec change or `waves/<wave>/spec-matrix.md` otherwise. Use Requirement | Scenario | Implementation | Test | Status. Copy Requirement and Scenario names verbatim from the specs to avoid false positives from `check.py trace`. Distinguish tested, implemented without a test, checked only in QA and unimplemented.
- `cjm-coverage.md` — for initiatives with a UI, map user journey step → screen → requirement → scenario. Use this as input to the QA plan. See the [CJM guide](journeys.md).
- `ux.md` — the product's UX framework if the project has no UI spec of its own. Include information architecture, navigation, key flows, interaction patterns and interface terminology ([ux-design.md](ux-design.md)). Keep one per product. Link to it from slices and changes and update it when approving designs.
- `ux/<slice>.md` — layout options for the slice with links and trade-offs, only when there are multiple options. Record approval in the map with a code and date.
- `<dependency>-contract.md` — observable behavior of an existing external service or device needed before writing specs.
- `research.md` — research results and sources.
- `run-log.md` — autonomous run log ([autonomy.md](autonomy.md)).
- `dashboard.html` and `dashboard.json` — optional snapshot (see “Dashboard”).
- `retro/<date>.md` — [spydell-retro](../../spydell-retro/SKILL.md) report when its rules call for one.
- `design-index.md` — shared design system index at the `.spydell` root alongside initiative directories. See [index format and maintenance](../../spydell-ui-design/references/design-index.md).
- `models.md` — one per project at the `.spydell` root alongside initiative directories. Record available models and their classes after [model discovery](orchestration.md). Use a table with model | environment and launch | class | effort (how to set it or “none”) | context | startup cost | verified (date). Below it, link to the owner's provider, budget and restriction decisions by map code.
- `spydell-lessons.md` — one per project at the `.spydell` root alongside initiative directories. Collect possible lessons for Spydell skills ([spydell-retro](../../spydell-retro/SKILL.md)).
- Specialist documents (`critique.md`, `evaluation-*.md`, `agent-*.md`, `system-model.md`, `triz.md` and others) — follow the relevant skill's `references/artifacts.md`.
- `decisions/NN-<decision>.md` — a significant individual decision when there are many decisions or the work spans several sessions.

Skip empty placeholders. A standalone roadmap or review needs only its own document, without `map.md` or a concept. An embedded specialist does not create `map.md`. For a wave without a UI, explain why UI QA does not apply in `review.md` and omit the empty QA report. Link to the project's canonical report. Review and QA reports identify revisions and retain the history of reruns.

## Map

Keep `map.md` a concise index.

```markdown
# <Name of work>

## Purpose
<What the completed outcome looks like.>

## State
<Mode, profile, current stage and date last verified.>

## Scope
<Included work and accepted constraints.>

## Artifacts
- [<Canonical document>](relative/path) — <role of this file>

## Accepted decisions
- [<Decision name>](relative/path) — <one sentence on the outcome>
<Mark a reversible decision made by the agent as “decided by agent (reversible)”.>
<Without Wayfinder, a “Code | Decision” table is enough. Use a spydell-grilling code such as `R<round>_Q<n>` (`R2_Q16`, clarification `R2_Q16_a`) or `R0_Q<n>`.>

## Accepted simplifications
<Use a table with Simplification | Limit | When to reconsider | Decision code. Omit this section until needed.>

## Open frontier
<Questions you can formulate but cannot yet close. Give each a type — decision, fact, prototype or action.>

## Still undefined
<Uncertainties that cannot yet be framed as precise questions.>

## Out of scope
<Deliberate exclusions and reasons.>

## Next step
<Action on resumption, its input and completion criterion, and what the owner needs to supply.>

## Overall verdict
<Lead skill's verdict, confidence and link to the detailed reasoning.>

## Run contract
<For an autonomous run only, include a dated decision following [autonomy.md](autonomy.md). Omit until there is a run.>

## Sessions
<Only for dependent sessions. Use Session | Role | Slice | Repository and branch | Lead | State.>

## Review requirements
<“Always check” lists confirmed classes of findings from previous rounds, AGENTS.md rules and project review skills.
“Do not raise again” lists disproved findings and the grounds for dismissal. When a mechanism covers a class, link to it.>

## Specialist assessments
- <Skill> — <local assessment and confidence> — [basis](relative/path)
```

Keep one line and a link in the map. Maintain the details in one canonical place.

## Dashboard

Call MCP `execute` with `{"operation":"dashboard.open","arguments":{}}`. For the built-in browser pass `{"no_open":true}` in `arguments` and open the returned `url` in the original conversation. If the system browser could not open, share the URL. Without MCP, run `spydell dashboard` from the project root, adding `--no-open` for the built-in browser. Verify the project and branch. See [options, links and sources](../../../docs/reader.md#live-dashboard).

When asked for a portable snapshot of one initiative, run `spydell dashboard --snapshot docs/.spydell/<name>`. Check the returned HTML and JSON paths. See [multiple repositories and export options](../../../docs/dashboard-data.md) and [storage and automatic cleanup](../../../docs/reader.md#dashboard-cleanup).

## Ownership and collaboration

- The lead owns `map.md`, the overall verdict, the frontier and `research.md`.
- An embedded specialist writes only their subject document and returns one line for “Specialist assessments”.
- A specialist working independently leads their own work and may create a minimal map if there is no existing set of artifacts.
- Assign only one writer to each file.

## Decision file

Give a decision its own file only when this improves navigation.

```markdown
# <Question to decide>

Status: proposed | accepted | deferred | reconsider
Date: <date>
Owner: <if known>

## Context
## Options considered
## Decision and rationale
## Consequences and trade-offs
## When to reconsider
## Related evidence and artifacts
```

## Lifecycle

- When resuming, check the map against the live state (Git, `openspec status`) before relying on it.
- Immediately save anything that must survive the session in repository files, including decisions, review and QA reports, and lessons. Chat history may disappear.
- Create the map and draft concept as soon as the purpose is clear, even with open questions.
- Update the map with the frontier, unknowns and decisions. Keep transcripts out of it.
- Record the owner's process rules (gate policy, prohibitions, deferred actions) as dated decisions. Have new decisions explicitly supersede earlier ones. Link to the decision from documents and prompts.

## Handoff to a new session

Before handoff, update “State” and “Next step” in `map.md`. See [orchestration.md](orchestration.md) for when to start a new session. Link to documents in the opening prompt. Keep their contents in the originals.

```text
Goal and current level or wave in one line
Read first: map.md and up to five canonical documents (paths)
Repositories, branches, base revisions and working directories
Current owner rules as decision links, plus the run contract if any
Class, effort and role for the next session
Review requirements as a link to the map section
What to skip on rereading
State of completed, ongoing and verified work (with revisions)
Open decisions and blockers
Inputs used and remaining assumptions
Next action and its completion criterion
Actions that require the owner's permission
```

## Chat reply

Keep the documents as the source of detail. Report the verdict, confidence, up to three main findings or blockers and the next step. Link to the map and the target artifacts.
