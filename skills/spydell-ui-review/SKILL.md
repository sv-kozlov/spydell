---
name: spydell-ui-review
description: >-
  Review existing screens and mockups before handoff or after changes. Compare a build with the approved
  design or journey. Check visual hierarchy, transitions, states, components and component tokens.
---

# Review a user interface

For a design, find the basis in requirements, a reference screen or `DESIGN.md`. To compare an implementation, open the approved view in the same state, size and role. Check component composition and layout first. Assess styling fidelity against design system rules and agreed criteria. For screenshots, follow the [test output rules](../spydell-qa/SKILL.md#test-output). When comparing screenshots, assess what is visible. Report a missing reference as a limitation.

**Using the index.** To check a token, reuse or a variant, open `design-index.md` in the project's shared `.spydell` root and choose the relevant system section. See [path and format](../spydell-ui-design/references/design-index.md).
Verify source coverage and revision, then follow the entry to the original. Check the library directly for omissions.
The index is a reference during review. If missing, continue with available sources. Creation and updates belong to the [design skill](../spydell-ui-design/SKILL.md).
Check component tokens using the [token guide](../spydell-ui-design/references/component-tokens.md).

- **Nesting.** Check visible boundaries of the window, tabs, scrolling regions and shared actions. Compare the image with the tree if available. Layers alone cannot verify visual nesting.
- **Reuse and naming.** Verify the source when the conclusion depends on it. For duplication, name both locations and their common purpose. Trace an instance to its original in the design or its use in code. Check the variant, slot contents and overrides against what the screen allows. Cite the rule a defect violates.
  Across a series, compare repeated regions and check the rationale for deviations from the common pattern. From one screenshot describe only the visible difference. Direct stale entries to the index. Support a conflict between the library and `DESIGN.md` with links to the original and the rule.
- **Behavior.** If requested, test the relevant transition. A form screenshot shows error text. Interact with the form to determine when the error appears and clears.
- **Views and themes.** During handoff review, compare the [node description](../spydell-ui-design/references/frontend-handoff.md) with supported library variants. Check that the initial view, excluded combinations and changes at width breakpoints are clear. Base theme findings on its tokens or the corresponding screen view.
- **Reference currency.** For a missing element, check the latest decision for that role and state.
- **Journey.** In a design review, trace the [shared example](../spydell/references/test-strategy.md#shared-example) across the proposed frames. Identify who renders each surface and distinguish demo alternatives. During screen acceptance on a build, follow the initiating control to the actual destination and back. A screenshot cannot confirm a redirect or return.
- **Filled slots and dimensions.** Inspect the actual label and icon at the required width in a screenshot of the finished instance. If the original shows the same defect with the same data, direct the finding to the design system team.
  [Check the layout with content](../spydell/references/ux-methods.md#checking-a-mockup-with-content).

**Usability.** For an expert assessment, walk through the task in the selected role. Can the user tell the system accepted the action, identify the next step, correct mistakes and keep completed work?
Describe the specific obstacle in each finding. Treat predicted reactions as hypotheses until observed with a participant. For heuristic evaluation, visual critique or a web code audit, choose a [method suited to the review question](../spydell/references/ux-methods.md#design-and-review).

**Result.** For each finding, give the location, basis, discrepancy, consequence and observable sign of a fix.
Link to the element or provide the token path. For a flow issue, specify screen, state and step.
Separate suggestions and unverified states from findings.
Send the report to the developer and include it in the existing acceptance process. After a fix, repeat the same case. For a shared component, check affected variants. [spydell-qa](../spydell-qa/SKILL.md) handles user runs and regression checks.
Leave source files unchanged during review. The designer or UX expert approves the design.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
