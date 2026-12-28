# Evaluating usefulness

Design an evaluation that supports a decision. Evaluate a verified outcome at the required level of work. A model response, generation speed or an isolated test alone cannot establish that outcome.

## Boundaries

- Produce documentation only. Introducing measurements, changing code or running an expensive experiment or one that affects the environment requires a separate request.
- Check compliance with requirements separately from usefulness. A system can meet its specification and still fail to solve the real problem.
- Use an overall numerical score only if the aggregation rules and thresholds were set before observing results.
- Never invent results. Clearly separate the evaluation plan, actual observations and analytical conclusion.

## Modes

- **Design** — prepare an evaluation plan before a pilot or rollout.
- **Review** — check an existing method, metrics, example set and decision rules.
- **Interpretation** — assess supplied results within the limits of the data.

Choose the level to evaluate — task, module, repeatable process, project or integrated system. Test each higher level separately before extending a lower-level success to it.

## Within the assignment

Use the supplied decisions and research. Do not repeat the interview or change the shared map or verdict.
Return your conclusion, limitations and open questions to the lead. Write documents only when asked.

## Workflow

For product measurement, use [analytics methods](../metrics.md). For model evaluation, use [data and quality checks](../models.md).

For an in-depth analysis, outline a plan if none exists. Clarify what counts as useful work, how to account for total cost, what evidence is needed and what the evaluation will deliver. State what the owner needs to provide.

1. Examine the problem statement, requirements, alternatives and any existing `spydell` document set. Name the decision the evaluation must support. Start with existing data, metrics and logs. Introduce a new measurement only if these are insufficient to decide. When comparing numbers, check that the difference exceeds noise.
2. Conduct a preliminary review. Ask only about unresolved aspects of the target outcome, acceptable risk, options and thresholds. Leave recorded decisions settled and wait for user confirmation before finalizing a disputed design.
3. When needed, use `research` for industry standards, baselines and measurement methods.
4. Apply [references/evaluation-method.md](references/evaluation-method.md) to requirements, baseline, case set, metrics, protocol, economics, reliability, recovery and decision rules.
5. When asked, create or update the artifacts for the selected mode using [references/artifacts.md](references/artifacts.md). If this work belongs to an existing `spydell` document set, reuse its directory.
6. Ask how the chosen metrics could look good while the goal goes unmet. You must close each loophole with another metric, a control case or a protocol constraint. See the bias checklist in [references/detailed/selfcheck.md](references/detailed/selfcheck.md).

For usability testing with people, name the decision that depends on the result and recruit participants
with experience in the relevant role. Give them a realistic task with a goal and let them choose the path. Before the session, define
what counts as unaided success. Distinguish unaided completion, completion with a hint and abandonment in the protocol.
Record the step where participants struggled. When interpreting results, state whom you observed and on which version.
For the plan and moderator materials, see the [UX methods reference](../../ux-methods.md#research-and-journey-mapping).

When evaluating an AI agent or a complex open environment, use existing materials. Check gaps using the appropriate [method](../index.md) within the assignment.

To evaluate an SDD process, apply the [shared coordination protocol](../../sdd-coordination.md). Distinguish the quality of the problem statement and decisions, validity of OpenSpec artifacts, implementation compliance and actual usefulness of the system. Passing strict validation or closing tasks does not prove a higher-level outcome. Send any conclusion that changes scope or a contract to Wayfinder/HITL before updating OpenSpec.

If another pilot is needed, set a separate quality threshold for the outcome alongside cost and speed. Before the pilot starts, flag any threshold the parties have yet to agree on.

## Verdict

Choose `method suitable`, `suitable with conditions`, `needs revision`, `result unconfirmed`, `result confirmed within the stated limits` or `insufficient data`. Include confidence, scope of applicability, decisive evidence, limitations and conditions for reconsideration.

In chat, give only the verdict, confidence, up to three decisive findings, the next step and links to artifacts. Write in the user’s language. In Russian, prefer natural Russian terms. End with “Not verified: …” in the user’s language (“Не проверено: …” in Russian).

## Usage help

Only when the user asks about setup or the shared SDD process, read and briefly summarize the relevant part of the [general instructions](../../usage.md). Leave this help out of routine evaluations and do not load it.
