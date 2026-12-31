---
name: spydell-ui-design
description: >-
  Describe a screen design for frontend implementation. Build a component and element tree, name
  components and decide what to reuse. Maintain the design system index and prepare component tokens.
---

# Hand off a screen to frontend developers

For read-only analysis, return discrepancies and suggestions in the reply. Edit the index only within the assignment.
Look for `design-index.md` in the project's shared `.spydell` root alongside the initiative directories.
The [index guide](references/design-index.md) defines root selection, format and verification order.
Prepare component tokens using the [token guide](references/component-tokens.md).
For layouts in interviews, follow the [presentation guide](../spydell-interviewer/SKILL.md#how-to-present-a-choice).

- **Create** the file if missing when an index is requested or before assembling the first screen from a shared library. For a one-off screenshot analysis, a tree in the reply is enough.
- **Update** verified entries when a master component, variant, token or address changes, or when you find a gap. Check the relevant subset before a series of screens and before development handoff. Leave the file unchanged if both content and revision match. For an index-only assignment, return the diff, coverage and affected screens.

Use `DESIGN.md`, the index and scenario requirements to hand off a screen.
During assembly, check index coverage, use the original components and inspect the finished layout or prototype.
[Trial bulk edit](../spydell/references/ux-methods.md#trial-run-for-a-bulk-edit) ·
[Check the layout with content](../spydell/references/ux-methods.md#checking-a-mockup-with-content).

1. Visit affected screens in scenario order. Open the required state of each and compare **visual nesting** with the available layer or component tree.
   A note outside the viewport may describe the behavior of a node inside it. If nesting is unclear, check what switches with the tab, scrolls with the list or stays common to the window. If the image is unavailable, mark the tree provisional. A screenshot alone can suggest structure but cannot confirm library links. If layers disagree with visible grouping, identify the disputed branch.
2. Build a tree from screen → region → composite component → meaningful element. Look for repeated patterns from the top down by shared purpose and structure. Start with an existing project pattern or component and preserve the interactions needed for the scenario.
   Assemble new layouts only from approved design system primitives. If a component is missing, record the gap and agree on adding it. Show a repeated node once with its repetition rule.
3. Use one pattern for the same task. Pass variable content through a slot and configuration differences through a supported variant. Select styling tokens by purpose.
   Keep differences required by role, state or platform. Document agreed overrides on the instance.
4. Name elements by domain concept and role. A status indicator and a button that changes status may look alike.
   Keep the design name. For an existing React component, provide the verified symbol and code link. For a proposed React component, follow project conventions, default to `PascalCase` and mark it as new.
   Link to the library definition or give its catalog path.

## What to hand off

For accessibility, localization and client states, use the [interface checks](../spydell/references/methods/client.md). Record visible behavior and open questions in the design.

- **During analysis**, tie observations and open questions to the screen and state. Link an agreed owner decision to the existing decision map if maintained.
- **For reuse**, record shared components or tokens in the index. Take the rule from `DESIGN.md`, the original's location from the index and local differences from the tree.
- **For frontend developers**, provide a link to the approved revision and a tree linked to the originals. At each node, specify variants, states and transitions allowed on this screen. Describe views, themes and responsive behavior at the level where they change the presentation.
  See the [handoff format and example](references/frontend-handoff.md). For a focused task, the changed branch is enough.
  [Update documents when the design changes](../spydell/references/ux-design.md#updating-documents-when-the-design-changes).

## Mistakes that affect the outcome

- If the index search misses a selector, check nested library groups before building an equivalent from a field and an icon. Record an unavailable source as a gap.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
