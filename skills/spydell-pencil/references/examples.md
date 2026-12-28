# Pencil layout examples

These cases draw on work with a notification feed and sticker moderation. Component names are illustrative.

| Situation | Pitfall | Recommended approach |
| --- | --- | --- |
| Several journeys start on the same screen | Drawing a separate copy for each path. | Reference one entry frame and branch at the first differing action. Reuse the header and action panel around a content slot. |
| Moving a form from a dialog to a tab | Nesting the dialog frame in the workspace and keeping its Cancel button. | Follow the pattern of adjacent tabs. Place base fields in the workspace and the primary action in the shared panel. |
| Dialog with tabs, search results, and shared buttons | Placing results alongside the window on the canvas. Copying the shared panel into every tab. | Keep results inside the active tab's content and shared buttons at dialog level. Show this structure in the tree. |
| List states inside a dialog | Duplicating the entire dialog for loading, empty results, and list errors. | Show three labeled states of `SearchResults` in one `SettingsDialog` frame under a shared wrapper. |
| Multiple selection | Recreating the look of a chip selector while losing selection confirmation or the list of added items. | Use the standard selector and preserve transitions. After addition, the selection appears in a separate list and the input can be cleared. |
| Comparing catalog items | Rebuilding the grid and creating several nearly identical cards with manually assigned colors. | Reuse the grid and base card. Place the indicator in a slot, use a supported variant, and bind styling to tokens. Show comparison details for one item on request. |
| Demonstrating a state and positioning it on the canvas | Redrawing every state. Using the adjacent frame's name to position a new frame and overlapping the two. | Use instances of the same components. Name the frame `Catalog / Changes only`, align it with the row, and check bounds and spacing. |
| Demonstrating the design system | Placing token and variant samples inside a product screen. | Assemble a separate `Design System` frame from library component instances and show their variables and variants. |

The tree below illustrates the second case. For React, check names against the code and mark new names as proposals.

```text
SettingsDialog
├─ SettingsTabs
│  └─ ActiveTabContent [slot]
│     └─ SearchResults
└─ DialogActions
```
