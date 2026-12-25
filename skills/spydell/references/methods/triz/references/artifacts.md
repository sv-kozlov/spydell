# Spydell TRIZ artifacts

Unless asked to write files, return the result in chat. The sections below describe the requested documents. Do not create or change `map.md` or a separate `research.md`. Send the lead your conclusion and links to existing materials.

## When a Spydell document set exists

- Read `map.md` and only those target files relevant to the task.
- Create or update `triz.md` alongside them. For several independent problems, use `triz-<slug>.md`.
- Rewriting `concept.md`, `requirements.md`, `proposal.md` or other documents requires a separate request.
- Send the lead one line with a link and a statement of the contradiction.

## When no document set exists

Place the requested `triz.md` according to the [shared rule](../../../artifacts.md#location).

If the user requests only a chat answer or there is no project, you may skip the document and give the same sections in the answer.

## Structure of `triz.md`

```markdown
# TRIZ: <problem>

## Problem and constraints
## Causal chain and key drawback
<!-- only if the problem is stated as a symptom -->
## Resources
<!-- including the system operator -->
## IFR
## Contradictions
<!-- TC1, TC2, physical contradiction -->
## Transfer from other fields
## Concepts
<!-- for each: contradiction resolved and resource, mechanism, what to change, main risk, experiment and threshold -->
## Domain fact check
## What to do first
## Open questions requiring a decision
```

Replace any section that would be empty with one line explaining why. Avoid empty sections added for symmetry.

## Chat message

In a direct answer, give the physical contradiction (or sharply defined technical contradiction), up to three top concepts with the main risk of each, a recommendation on what to do first and a link to `triz.md` if available.

At handoff, send the lead the statement of the contradiction, ranked concepts, open questions requiring a decision and a link to `triz.md` if available.
