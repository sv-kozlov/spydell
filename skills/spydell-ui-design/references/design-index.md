# Design system index

`DESIGN.md` holds the accepted token roles and composition rules. The index locates their definitions
in the design library or code. In the screen tree, link to the entry and specify instance differences.
The technical `design.md` in an OpenSpec change can reference these artifacts as needed.

## Path and name

Keep one `design-index.md` file per project in the shared `.spydell` artifact root. For an existing set,
use the parent of the initiative directory. For example, `docs/.spydell/checkout/map.md` uses
`docs/.spydell/design-index.md`. A neighboring initiative uses the same index.

First check all three allowed locations for an existing index. If the root is undecided, follow the
[placement rules](../../spydell/references/artifacts.md). Use `docs/.spydell/design-index.md` if `docs/` exists,
otherwise `doc/.spydell/design-index.md` if `doc/` exists, otherwise `.spydell/design-index.md`.
If several active indexes exist, show them to the owner to select the canonical one.
If a catalog already exists in `DESIGN.md` or elsewhere in the project, cite it as the source for the
relevant sections. Keep detailed entries in that catalog and give its link and coverage in the index.

## File format

Use Markdown with the heading `# Design systems index`. Give each system a level-two section under its project
name, even for a single system. Keep identically named components from different systems in their own sections.
The example shows the required headings and columns. Include `Gaps and workarounds` only when there are findings.

```markdown
# Design systems index

## Web UI

### Sources
| Source | Coverage | Last verified |
| --- | --- | --- |
| ui/DESIGN.md | Token naming rules | v2.1 |
| ui/library | Colors | v2.1 |
| ui/library | Button component | v2.2 |

### Tokens
| Name | Role | Definition | Modes |
| --- | --- | --- | --- |
| action.fill | Action background | ui/tokens.json → blue.600 | light (base), dark |

### Components and icons
| Name | Purpose | Original | Properties and constraints |
| --- | --- | --- | --- |
| Button | Submit a form | ui/library → Actions/Button | size=S,M; state=ready,busy; label[text]; end[slot] |

### Gaps and workarounds
| Entry | Condition and consequence | Workaround or question |
| --- | --- | --- |
| Button | A long label overlaps the icon | Open question for the owner |
```

In “Sources”, give the path or link and the verified revision or date in `YYYY-MM-DD` format.
For an external catalog, link to it under the relevant section heading without duplicating its table.
Identify unverified sections explicitly. An empty selection cannot establish that no components exist.

## Entry contents

- **Tokens.** Preserve source collections and the relationships “role → base token → value”. If a value
  depends on theme or width, name the base mode and list the others. Verify the value for another mode when
  using it. Preserve the exact spelling and case of keys and font styles. For obsolete or parallel collections,
  indicate the project's accepted status and any known replacement.
- **Components and icons.** For each definition, give its purpose, original location, and a compact property matrix.
  Separate values on an axis with commas. Record combination constraints in the index and instance choices in the tree.

**Before the first assembly**, review token collections and component definitions in a single pass.
Omit internal layers of individual instances and vector geometry from the shared index. Immediately check coverage
by category against a reference screen. If a category looks incomplete, expand its nested groups, add missing definitions,
and record why they were missed. For subsequent screens, select components from the index. Return to the source
for missing properties, to check changes, and when assembling the layout itself.

**During assembly**, use the original component in the layout or prototype, fill its slots, and inspect the result visually.
The index identifies available navigation. Check its screen placement against the team's reference. Record any confirmed
rule in the existing UX section or `DESIGN.md`.

**Maintenance.** Check the relevant subset when the library changes, before a series of screens, and before development
handoff. Compare definitions, variant axes, modes, and token bindings. Update and show only additions, changes,
and confirmed removals. A stable ID, when available, helps distinguish a rename from a replacement. If a location
changes, identify affected links. If only part of a “Sources” row was checked, split its coverage into disjoint parts.
Update the verification mark only for the checked part. Preserve the previous revision or date on other entries.

**Discrepancies.** Correct index errors against the source. For library issues, use this format in the existing
question list or beside the entry. Record location → condition → consequence → agreed workaround or question for the owner.
This lets you preserve an exact font name when case differs, flag a missing state, or document text overlapping an icon
when stretched. Support conflicts with `DESIGN.md` by linking to the rule and the original.
If another team maintains the library, send them a reproducible example. Verify the fix against it and remove the workaround.
