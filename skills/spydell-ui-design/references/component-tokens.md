# Component tokens

Use this procedure to prepare, rebind, or review component tokens. Follow the project's format, layers,
and rules. Keep definitions in the project token catalog. Record references to definitions according to
the [index guide](design-index.md).

## Draft

1. Open the approved component, current rules, token catalog, and an accepted example of a related component.
   Use structured layout data to analyze properties when available. Preserve actual property combinations,
   available original IDs, and links to styles and variables. If the export is incomplete, check properties
   against the original and its settings panel. Record what remains unknown.
2. Build branches for properties controlled by the design system. Add an axis if its values change these properties.
   Keep independent axes separate. Nest a state under a variant when the state's styling depends on the variant.
   Move shared values into a common branch if the consumer supports inheritance. For responsive sizing, record
   the layout rule and confirmed constraints. Keep a single fixed size in shared properties if the project format
   allows it. If `loading=true` defines a state, use the project's state convention. Describe slot visibility and
   contents in the component contract. Include controlled slot properties such as size and spacing in tokens.
3. For a nested shared component, use its definition and references to its tokens. In the parent, describe
   its own properties and only agreed overrides of the nested component.
4. Select an existing alias by property purpose, type, value, and mode. Record the reference in the project
   format. For typography, check the font family, style, weight, size, line height, and letter spacing
   wherever specified.
   Include only confirmed references in the draft. If no suitable alias exists and the project permits
   a literal, record the confirmed source value, its type, and the reason for using it.
   If several aliases fit or no valid value exists, list the component, property, mode, and candidates
   in open questions. When rebinding, retain the current reference or value until the designer decides.

## Verification and handoff

1. Check axes, states, nested components, and overrides against the original and project rules. When migrating
   existing styling, verify values in the affected variants and themes.
2. For JSON, verify that the entire file parses without duplicate keys. Check types and path uniqueness.
   Verify that references resolve against the current catalog in the required mode. Use the standard token
   validator or loader if available. State which checks passed.
3. Provide links to the verified token file and the source component. List open questions separately and
   identify where the designer needs to choose an alias or approve a new token.

For a sample of axes and alias references, open the [button token example](component-tokens-example.md).
