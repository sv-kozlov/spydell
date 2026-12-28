# Document profiles

Select profiles by the purpose of the deliverable, regardless of the input filename. A document set can combine several profiles.

## Initiative concept

First give the reader a concrete picture of the initiative. Cover the problem and context, people affected, future state,
end-to-end stories, expected benefits, principles, boundaries, alternatives, and open issues.
For an initiative with a user interface, add a CJM section with the to-be journey and, for an existing product, the as-is journey.
Detailed step coverage (`cjm-coverage.md`) comes later, during requirements and QA.
For journey content, visualization and maintenance, use the [CJM guide](journeys.md).
For each journey, name the role, entry event, and outcome that tells the person they are done.
Flag channel changes or handoffs to another role when the outcome depends on them. In the as-is journey, cite the source
for each material difficulty or experience. A funnel shows where people stopped. Label explanations of why they stopped
as hypotheses until supported by observations or participant statements. For each to-be change, show which difficulty
it removes and what observation could verify that. If evidence is scarce, identify the gap that could change the decision.
For interviews, observation analysis, and detailed mapping, use the
[UX methods guide](ux-methods.md#research-and-journey-mapping).

For context and user journey diagrams, see “Diagrams” in [planning-methods.md](planning-methods.md).
Do not require a technical action contract, API, storage model, or full acceptance before the first document.
Allow unknowns with an explicit status and question. Keep them separate from accepted decisions.
Check every part of the concept against the first steps for [finding the simplest sufficient solution](method.md).
If the need does not justify a part or an existing solution already covers it, propose removal or replacement and explain why. The owner decides.
Explore alternatives beyond narrowing scope. Before choosing a direction, generate 3–5 distinct options using inversion
(“What if we did the opposite?”), a different audience, tenfold simplification, and an option without a new product.
Narrow them to 2–3 directions with trade-offs.
Before moving to requirements, summarize the concept in 5–6 lines covering who, what problem, what changes, how to recognize success,
and what is out of scope. Obtain an explicit yes. Silence or “continue” does not qualify.

Use [assets/concept-template.md](../assets/concept-template.md) for the document structure.

## Problem statement

State the problem and evidence, who faces it and when, the trajectory without changes, the desired change without committing
to a solution, cost of inaction, scope, success and stop criteria, and unknowns. Distinguish symptoms from root causes.
A feature request alone cannot establish a problem.

## Requirements development

Consider removing requirements without a confirmed need. Link to behavior the existing system already provides instead of
writing a new requirement. For a command or state-changing operation, define a change contract
([method.md](method.md)). Keep customary but unrequested follow-up steps out of the scenario. For material requirements,
maintain the chain `need → requirement → decision → check → evidence`. Raise requirement conflicts in the interview.
Give each conflict a decision owner and deadline. An open conflict blocks handoff of the affected slice.
For a structure and examples of good and bad requirements, see [assets/requirements-template.md](../assets/requirements-template.md).
For requirement categories, see [detailed/requirements-guide.md](detailed/requirements-guide.md).

## Project proposal

Enable a decision. State the decision required from the reader, problem and hypothesis, approach and no-change alternative,
evidence, benefits and total cost, who gets the value, risks and thresholds for changing course, phases and reassessment
points, rules for continuing or stopping, and open decisions.

## RFC

Alongside the problem, goals, and alternatives, cover architecture and contracts, data, failures, security, operations,
compatibility, migration and rollback, and testing. Increase detail with the blast radius and irreversibility.
For the full checklist and the rule for data mutations, see [detailed/requirements-guide.md](detailed/requirements-guide.md).
