# Specification language

Within a domain, use one term for each concept from the first interview through acceptance. Give the owner, implementer and reviewer the same example and counterexample. Check that they agree on whether the result occurred. Read `glossary.terms` in the task context (file path → rows of `[line, term, definition]`). For a new concept, a disputed synonym or a change in scope, use [glossary development](../../spydell-glossary/SKILL.md). Preserve API names, quotes, identifiers and names in external contracts.

## Requirements and scenarios

Write short sentences. Use the same phrasing for identical conditions. For a new OpenSpec delta, use EARS with the schema's normative keyword.

- Ubiquitous rule — “The system MUST store the order number.”
- State — “While the order is open, the system MUST display the remaining balance.”
- Event — “When an item is canceled, the system MUST recalculate the order total.”
- Failure — “If payment is declined, the system MUST keep the order open.”

Distinguish a command (“Cancel order”), an event (“Order canceled”) and a state (“Order closed”). For an invariant, name the object and the condition that holds after each action. For example, “Total refunds MUST stay within the amount paid.” Test repeated and concurrent actions at the boundary. Keep each rule in one requirement with a stable identifier.

Preserve existing SHALL and MUST clauses. Distinguish permission, capability and obligation. In each scenario, put the event in `WHEN` and the observable outcome in `THEN`. State prohibitions, exceptions, boundaries, units and deadlines explicitly. Keep MODIFIED blocks complete. Shorten repeated explanations only when the definition is accessible and the meanings match. Recheck the original counterexample after shortening. Preserve every testable condition.

<a id="словарь-проекта"></a>

## Project vocabulary

The format follows [Matt Pocock's domain-modeling](https://github.com/mattpocock/skills/tree/main/skills/engineering/domain-modeling). Resolve all project paths from the planning root.

- The utility reads a legacy `CONTEXT.md` with a `## Language` or `## Глоссарий` section and the same entry format when both the map and the root `GLOSSARY.md` are absent. Check free-form sources manually even when `complete=true`.
- For one domain use `GLOSSARY.md`. For several domains use `GLOSSARY-MAP.md` with links to glossaries and descriptions of their relationships. Put `Glossary: Orders` on a separate line in the change's `proposal.md`. Clarify the domain if its boundaries are unclear.
- Put concepts specific to a change in `openspec/changes/NAME/GLOSSARY.md`. Before merging requirements into the main spec, ensure the definitions will remain available after archiving. Keep one source.
- Define each concept in one or two sentences. Put related concepts in bold. Refer to the same level or a more general one. Optionally list accepted word forms in `_Forms_` and variants to review in `_Avoid_`. Separate values with commas. A blank line ends an entry.

```md
# Glossary Map
## Contexts
- [Orders](./orders/GLOSSARY.md)
```

```md
# Orders

## Language

**Order**:
A set of items a customer selects for one purchase.
_Forms_: orders

**Order item**:
One product and its quantity in an **order**.
_Forms_: order items
_Avoid_: purchase line
```

<a id="проверка"></a>

## Validation

Run `spydell check glossary` for the vocabulary. If a map exists, add `--domain Orders`. To find candidates before creating a change, pass the source document with `--path docs/requirements.md`. Check requirements and tasks with `spydell check glossary --change NAME`. In MCP use `execute` with `operation=glossary` and the filters in `arguments`. Inspect each warning at the source line. Correct only confirmed discrepancies within scope. Resolve inconsistent definitions with the owner before making a decision that depends on them. In a review, cite a case where the expected outcome changes. A style preference alone is no defect.

## Shared Spydell concepts

**Acceptance criterion**:
An observable condition for accepting a result.
_Forms_: acceptance criteria, критерий приёмки, критерии приёмки, критерия приёмки, критериям приёмки, критерий приемки, критерии приемки

**Direct dependency**:
A link from a task to a result it needs directly from another task.
_Forms_: direct dependencies, прямая зависимость, прямой зависимости, прямые зависимости, прямых зависимостей

**End-to-end outcome**:
The verifiable result of a single scenario across all affected layers.
_Forms_: end-to-end outcomes, сквозной результат, сквозного результата, сквозному результату, сквозные результаты, сквозных результатов
