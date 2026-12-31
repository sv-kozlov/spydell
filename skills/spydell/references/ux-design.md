# UX/UI design step

Keep the design, especially the user experience, consistent across slices.

<a id="уровень-дизайна"></a>

## Design level

Start at the smallest level by default. Move up when a signal warrants it and report the change in one line.

| Level | When | How |
| --- | --- | --- |
| 0 | A minor adjustment within the existing design system and navigation | Skip the design step and take the code route |
| A | 1–3 screens or one flow, existing navigation and design system, development immediately follows design | Design within the slice before specs, with one combined approval |
| B | Changes to navigation or information architecture, multiple flows, new components or tokens, a redesign, multiple slices depending on the design, design running ahead of development or a separate designer handling it | A separate design change using the `spydell-design` schema, with two checkpoints |

Signals to move up include a new navigation section, a new family of components or a change that affects other screens.
Do not create a single “design first, then code” change. It combines two jobs and disrupts the sequence from mockups to specs.

<a id="каркас-ux"></a>

## UX framework

Keep one authoritative source per product for information architecture and navigation, key flows,
interaction patterns and interface terms. Keep visual design in `DESIGN.md`. Use the project’s UI spec
if it maintains one, otherwise use `ux.md` in the `.spydell` document set. At every level, read the framework first and
extend it upon approval. Link to it from changes and slices without duplicating it.

## Procedure (levels A and B)

1. Read the UX framework and locate the design system (see below).
2. Derive information architecture and flows from the to-be CJM steps in the concept and the slice requirements. Consider showing the IA tree and flows
   in a diagram (see “Diagrams” in [planning-methods.md](planning-methods.md)).
   For each role, trace the journey from entry and prerequisites to the outcome, return and recovery from failure.
   Link steps to screens and requirements and flag gaps. When a flow changes, review the entire affected journey.
   Map [waiting and outcomes](journeys.md#expectations-and-outcome) to visible states. For a perceptible wait, show a loader
   or progress in the affected region. Keep useful content visible and prevent duplicate submission. Show attempt counts
   only when known. Link each applicable state to its journey step, mockup, requirement and QA case.
3. Prepare 2–3 mockup options and describe their trade-offs. Use `spydell-grilling` for decisions.
   For interviews, see [how to present a choice](../../spydell-interviewer/SKILL.md#how-to-present-a-choice).
   Compare options using the same task for the role and data typical of the product. Show which action
   or content users should notice first and what in each option helps them do that.
   See [Checking a mockup with content](ux-methods.md#checking-a-mockup-with-content).
   For visual direction, see [design methods](ux-methods.md#design-and-review).
   Before producing a series of screens, clarify entities, actions, editable data and significant states. Use an editor
   or prototyping environment available in the project. Verify that the result is in the expected location and its assets are accessible.
   See [Trial run for a bulk edit](ux-methods.md#trial-run-for-a-bulk-edit).
4. Before each approval, run the consistency check below.
5. A human designer or UX expert approves the design through a dated decision in the map. The agent cannot approve the design.
   Level A has one combined approval. Level B has two checkpoints, first for flows and wireframes
   and then for visual mockups. Return post-approval edits to the designer.
6. Extend the UX framework and `DESIGN.md`. Link specs to approved mockups. Write the technical design afterward.
   See [Updating documents when the design changes](#updating-documents-when-the-design-changes).

At level B, the design change is a roadmap slice that creates a contract dependency for development slices
([spydell-roadmap](../../spydell-roadmap/SKILL.md)). An agent or designer carries out its tasks. Verify through designer review
and `DESIGN.md lint` if available. User QA does not apply here. Dated designer approval closes the change.
Archive with `--skip-specs` so nothing merges into the main specs. Otherwise, they would assert behavior
that the code does not yet implement.

<a id="обновление-документов-при-изменении-дизайна"></a>

## Updating documents when the design changes

1. Compare the newly approved design with the previous reference and current requirements. Identify what changed on
   each affected screen and in which scenarios. Obtain designer approval for any unapproved edit.
2. Update the reference link in the screen handoff. Pin the approved revision or snapshot for the handoff and specs.
   Record changed flows and interactions in the UX framework, accepted styling rules and tokens in `DESIGN.md`,
   and changed definitions in the design system index. If the user journey changes, update the CJM steps and links
   in the coverage table if one exists.
3. Check observable behavior and acceptance criteria. If only styling or a link changes, update the affected
   documents and links in the active change’s specs. After archiving, maintain the current reference in the handoff. Follow
   the project’s documentation procedure to correct a published link in current specs.
   If actions, accessibility, state transitions or acceptance criteria change, update the requirements source
   and affected scenarios. Agree on any new product choice using the [sources of truth](sdd-coordination.md#sources-of-truth).
4. Change the contract in the delta specs of the affected active implementation change. If the previous change is archived, create
   a new change against the current specs. If the slice has no specs yet, use the current mockup and
   agreed requirements when preparing them. Update the technical design, tasks and QA cases wherever decisions
   or checks have changed.
5. Cross-check transitions, expected outcomes and mockup links in the affected requirements, scenarios and QA plan. If
   inputs to an already verified slice changed, repeat the applicable [package checks](sdd-coordination.md#checking-the-package-before-implementation).

## Consistency check

Answer five questions before any approval. Does the solution fit the navigation? Does it reuse patterns
and components? Do the terms match the glossary? Does it cover states and accessibility? Does it conflict
with adjacent flows? Bring any discrepancy to the designer for a decision. Never make a silent exception.

## Design system

Search in order from `DESIGN.md` → tokens and theme in code → `components.json` → mockup sources → Storybook.

- If a system exists, follow it. Bring deviations to the designer for a decision.
- If a system exists without `DESIGN.md`, propose compiling it from existing tokens and mockups. The designer approves it.
- If there is no system, create a minimal `DESIGN.md` (tokens and the Overview, Colors, Typography and Do's and Don'ts sections) as a prerequisite slice
  or record a deliberate simplification in the “Accepted simplifications” register.

`DESIGN.md` is an open Google Labs specification ([google-labs-code/design.md](https://github.com/google-labs-code/design.md),
Apache-2.0, alpha). Use the exact filename `DESIGN.md`. In the YAML front matter for tokens, only `name` is required.
Use `colors`, `typography`, `rounded`, `spacing`, `components` and `omitted` as needed. Reference a token with `{path.to.token}`.
Order `##` sections as Overview, Colors, Typography, Layout, Elevation & Depth, Shapes, Components, Do's and Don'ts.
Omit unnecessary sections and define the `primary` palette. Use `npx @google/design.md lint` to check the file, including WCAG AA contrast.
This dependency is optional and the CLI is in alpha.

The specification leaves placement and discovery to the project. Spydell requires a pointer to `DESIGN.md` in the project’s AGENTS.md.
In a monorepo, keep one `DESIGN.md` alongside each design system and point to it explicitly from the component’s AGENTS.md.

## Three distinct documents

- `DESIGN.md` describes the visual system according to the standard.
- `design.md` in an OpenSpec change describes the technical design.
- The project’s UI spec, if maintained, describes the product behavior of the interface.

Keep visual decisions out of technical `design.md`. Specs and technical design link to `DESIGN.md`, the UI spec
and approved mockups without copying them. The default macOS file system is case-insensitive.
Keep `DESIGN.md` and `design.md` in separate directories to prevent a name collision.

## Rules for every interface

- Prioritize user experience over implementation convenience. Put the main scenario first and justify every option.
  API consumers and code maintainers are users too.
- Write UX copy in the terms of the [glossary](language.md).
- Make explicit UX decisions about platforms, responsiveness, themes and localization.
- For development handoff, map tokens to code and mockups to library components. Record design debt in “Accepted simplifications”.

## Based on risk

- For prototype usability tests with people, use [Evaluating usefulness](methods/index.md).
- Analyze CJM steps when the effect requires evidence.

## Screen handoff and UI review

For the design system index, component tokens and screen tree for frontend development,
see [spydell-ui-design](../../spydell-ui-design/SKILL.md).
For reviews of mockups and component tokens and comparison of implementation with design, see [spydell-ui-review](../../spydell-ui-review/SKILL.md).
Add UI review findings to the existing acceptance report if one is maintained.

## After implementation

[spydell-qa](../../spydell-qa/SKILL.md) checks user scenarios in the build and tests for regressions. Add new patterns and lessons
to the UX framework and the Do's and Don'ts section of `DESIGN.md`.
