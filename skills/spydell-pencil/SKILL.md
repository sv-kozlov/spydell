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
2. Use [design.audit](../../docs/design-audit.md) before recomposition and after edits. Pass the page snapshot, relevant index and changed components. Check external library links and variables at the source.
3. Compare bounds and trees. Pick the smallest parent owning the region or group matching siblings. Exclude adjacent controls and notes. Sketch one shared layout with slots. Use variants for action changes. Split different resizing, scrolling or behavior. Migrate one instance first, preserving order, sizing, overrides and links.
4. Label screen states in separate frames and align them with a consistent gap. Keep notes outside the viewport. Nested variants can share a wrapper. Resolve reported issues and inspect screenshots of affected screens at supported sizes before removing originals.
5. For edits, verify the saved URI via Pencil MCP. For reviews leave the document unchanged.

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
