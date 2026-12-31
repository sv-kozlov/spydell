# Pencil and DESIGN.md

First establish the source for this particular change. If both documents exist, follow the user's instructions
or project rules. Reconcile discrepancies before transfer. For a material conflict with no confirmed source,
ask the designer to choose. Update the target document in the agreed direction.

## Starting from Pencil

1. Open the approved `.pen` or source `.lib.pen`. Use Pencil MCP to read base component definitions,
   property bindings, variables, and values by theme. Check them against representative frames.
2. Create or update `DESIGN.md` with confirmed tokens, composition rules, and the scope of each component.
   Use library bindings, names, and intended purposes. If a color is visible but its role is unconfirmed,
   leave the role as an open question. Maintain original locations and node IDs in the [index](../../spydell-ui-design/references/design-index.md).
3. Compare the document with the source and verify the format against the [DESIGN.md rules](../../spydell/references/ux-design.md#design-system).
   If the assignment includes presenting the system on the canvas, assemble a separate frame from the same originals.

## Starting from DESIGN.md

1. Read the rules, tokens, and constraints in `DESIGN.md`. Open the target `.pen` and available Pencil library.
   If no layout exists yet, create a document. Map existing components and variables to project rules.
   Check purpose, type, and value across applicable themes.
2. Prepare variables and themes. Use suitable originals from the linked library. If no library exists yet,
   create the required base components in the document from confirmed definitions. Bind their properties
   to variables and verify the bindings on an instance.
3. Assemble or update the design system frame. Then use the same components and tokens in screens and
   state frames. Check appearance and bindings in affected themes. List unconfirmed components and tokens as open questions.

## Design system frame

Create or update a separate top-level `Design System` frame alongside the screens. Show the tokens and
base components in use, including important variants and slots. Demonstrate them with instances of the originals
bound to variables. Keep originals and variables in the project library or, until the library is separate,
in the document. Position the frame according to the [canvas rules](../SKILL.md#work-with-a-layout-in-pencil).

[DESIGN.md specification](https://github.com/google-labs-code/design.md) ·
[Pencil variables and themes](https://docs.pencil.dev/design-systems/variables)
