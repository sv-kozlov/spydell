---
name: spydell-pencil
description: >-
  Open, edit, save or inspect a design directly in Pencil (pen.dev), a .pen file or a .lib.pen library.
  Hand off a Pencil frame, check instance links to a library or transfer rules and tokens between Pencil
  and DESIGN.md.
---

<a id="работа-с-макетом-в-pencil"></a>

# Work with a layout in Pencil

1. Confirm the target document and frame through Pencil MCP `get_app_state`. Pass the document URI to operations. If an existing file is unavailable, ask the user to open it in Pencil. For canvas work, load the built-in `read_skill` and the references needed for the task.
2. For a linked instance, identify its source document, original ID and variables in use. If a screen uses a linked `.lib.pen`, preserve the library connection. Apply changes specific to one screen to its instance.
   For recomposition, compare the rendered bounds and child trees across states. Find the smallest parent that owns
   the intended region. Exclude adjacent controls and annotations. If no parent fits, group the matching siblings.
   Sketch the target tree before moving nodes. Extract the stable layout once, with slots for changing regions.
   Keep shared actions at their common parent. Reuse a component variant for a changed label or action. Split structures
   that resize, scroll or behave differently. Preserve order, sizing, constraints, overrides and library links.
   Migrate one instance first. Verify the new parent, slot contents and rendering at supported sizes before applying
   the rest. Check all consumers for clipping, overlap, detached instances and stale copies before removing originals.
3. When the whole screen changes, show significant screen states in separate frames. For changes to a nested component, you can show its labeled states side by side in one frame inside a shared wrapper. Use instances of the same components. Name frames by screen and state. Place notes outside the viewport.
4. Align added, moved and resized top-level frames along the edge of a row or column with a consistent gap. Before saving, use coordinates and dimensions to check for overlap with adjacent frames. Reposition affected frames and repeat the check if they overlap.
5. After editing, reread the changed node, verify connections and inspect a screenshot of the target frame. Save through Pencil MCP and verify the confirmation identifies the intended document. For a review, read the nodes and inspect the screenshot without editing the document.

When the conclusion depends on them, include the `.pen` URI or path, frame or node ID and verified revision or screenshot in the handoff or finding. If a source is missing, connections are unavailable or the save is unconfirmed, identify what remains unverified.
If the previous approved frame stays in the document after replacement, mark it as superseded.

Use [UI design](../spydell-ui-design/SKILL.md) for handoff criteria, the index and tokens.
For [UI review](../spydell-ui-review/SKILL.md), supply the changed frame and any available matching build state. Keep demo alternatives separate from the current journey. A saved frame confirms the edit only.

- [Pencil and DESIGN.md](references/design-md.md) covers transfers in both directions and the separate design system frame.
- [Layout examples and pitfalls](references/examples.md) illustrates composition and state presentation.
- [Update documents when the design changes](../spydell/references/ux-design.md#обновление-документов-при-изменении-дизайна).

[Pencil MCP integration](https://docs.pencil.dev/getting-started/ai-integration) ·
[Pencil libraries](https://docs.pencil.dev/design-systems/design-libraries)

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
