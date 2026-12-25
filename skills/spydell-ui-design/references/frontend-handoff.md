# Handing off the tree to frontend developers

Place the tree in the screen's UI specification or the slice description. Give the scenario, a link to the source
view, and the version if known. The index records library capabilities. Describe which ones the screen uses here.

## Tree and node entries

1. Give each meaningful node a name within the screen. Indent to show the visual parent.
   On each line, state the role or library component, the item source for repeated nodes, and the condition
   for conditional display. Identify who owns the shared panel, scrolling, and switchable content.
2. For an instance, link to the original through the index and give actual property values and slot contents.
   For an ordinary container, the name and layout rule suffice. Support any claimed match to a frontend
   component with a link to the symbol. Mark proposed components explicitly.
3. For a node with multiple configurations, list the values **allowed on this screen** for each applicable
   axis below. Give the initial value or selection rule. State combination constraints. Link to a view
   if it shows a change in layout, content, or available actions. When the screen uses the source component's
   full set of variants, a link to that set suffices.

| Axis | What to hand off |
| --- | --- |
| Component variant | Setting (such as size), selected value, and who sets it. |
| State | Entry and exit conditions, visible content, and available actions. |
| View | Supported views (list, grid), how to switch, and what data survives the switch. |
| Theme | Supported themes, where they are inherited from, semantic tokens, and local exceptions. |
| Responsive behavior | Condition for a change in tree structure, order, or view. Take the threshold from requirements or a token. |

Describe shared themes and views once at the owning node. Record differences in descendants. List only applicable
axes. When only one view is shown, mark others as unconfirmed only if implementation depends on them.
Defaults, automatic view switching, and dark theme support each require their own evidence.

## Sample handoff excerpt

The following example uses a hypothetical search results screen. Component and token names illustrate the format.

```text
SearchResults
├─ Toolbar
│  └─ ViewSwitch → Controls/SegmentedControl [if both views are available]
└─ ResultsBody [owns data state and results scrolling]
   ├─ LoadingIndicator [initialLoading]
   ├─ ResultsCollection [ready] → ResultItem × result count
   ├─ EmptyMessage [empty]
   └─ ErrorNotice [error] → RetryButton
```

- **SearchResults.** Inherit light and dark themes from the app. Background and text use the design system
  roles surface and text.primary. The tree and actions are identical in both themes.
- **Toolbar / ViewSwitch.** A wide window supports list and grid, starting in list.
  Below the project's compact threshold, only list is available and the switch is hidden. Switching keeps the query.
- **ResultsBody.** Opening the screen starts the first request. Show initialLoading until a response arrives.
  A nonempty response yields ready, an empty response yields empty, and a failure yields error. On retry from error,
  the message stays visible and RetryButton remains disabled until the request finishes. Apply the same rules to
  the result to determine the next state. The rules are identical for list and grid.
- **ResultsCollection / ResultItem.** Use the row variant in list and tile in grid.
  Fill the title slot with the result name. Exclude the combinations list + tile and compact + grid.

The developer receives component boundaries, allowed properties, and transitions. For acceptance, select cases that
distinguish the rules. Cover switching views while retaining the query, narrowing the window with the grid active,
first opening, retry after error, and message readability in both themes. Link each case to the relevant nodes.
