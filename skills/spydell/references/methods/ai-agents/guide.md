# AI agent design

Decide whether the task needs an agent at all. First check whether a rule, a script or existing automation would suffice ([simplest sufficient solution](../../method.md)). Then design the minimum autonomy needed, with external verification, limited permissions, stopping and recovery. Do not assume greater autonomy improves the outcome.

## Boundaries

- Produce documentation only. Creating an agent, granting permissions, connecting services or changing the system requires a separate request.
- Model capabilities, prices and rankings change. Recheck them when they affect the decision.
- Treat personal experience and categorical predictions in source materials as hypotheses to test.
- A model’s self-check cannot replace an independent criterion for the result.

## Modes

- **Feasibility assessment** — choose an agent, conventional automation, a human working with an assistant or the current process.
- **Design** — define boundaries, components, controls, data, tools and operations.
- **Review** — assess an existing design proposal or RFC.

## Within the assignment

Use the supplied decisions and research. Do not repeat the interview or change the shared map or verdict.
Return your conclusion, limitations and open questions to the lead. Write documents only when asked.

If the project moves to SDD, use the [shared protocol](../../sdd-coordination.md). Keep the choice of autonomy, authority and accepted risk in Wayfinder. Pass only approved boundaries, scenarios, controls and tasks to OpenSpec. A complete package alone neither proves the agent’s usefulness nor authorizes implementation.

## Workflow

For an in-depth analysis, outline a plan if none exists. Compare with a non-AI solution and check task suitability, control mechanisms, economics and verifiability. State what the owner needs to provide.

1. Examine the problem and the non-AI alternative. First identify the level of work — task, module, process, project or systems integration.
2. Classify the proposed agent and its environment using [references/assessment.md](references/assessment.md). Ask only about unresolved goals, tolerable harm, human authority and autonomy trade-offs. Use available facts and accepted decisions without asking again.
3. Check task suitability. If the agent fails the suitability gates, recommend a simpler assistant, deterministic automation, a process change or no automation, as appropriate.
4. If an agent is justified, design its controls using [references/architecture.md](references/architecture.md).
5. Assess useful work and agent-specific economics using [references/economics-and-evaluation.md](references/economics-and-evaluation.md). For a full test plan, use Evaluating usefulness from the [index](../index.md).
6. If the agent operates in an open, dynamic system and the conclusion depends on boundaries, drift, delays, feedback or cascades, apply Systems analysis from the [index](../index.md).
7. When asked, create or update documents using [references/artifacts.md](references/artifacts.md). For an existing `spydell` effort, reuse its directory. The lead updates the map.
8. Finish by checking scenarios involving changes to data and formats, tool failure, context loss, a wrong action choice, accumulated errors, silent failure and an unavailable operator.

Use `research` when needed, prioritizing primary sources. Skip research into time-sensitive model characteristics if requirements for a class of systems suffice to decide.

For consequential actions, identify who independently checks whether the specific action is permitted and what blocks it without confirmation.

## Verdict

Choose `agent justified`, `justified within a limited scope`, `pilot first`, `an assistant or conventional automation suffices`, `agent inadvisable` or `insufficient data`. Include confidence, permitted autonomy, the decisive constraint, conditions for increasing autonomy and conditions for reconsideration.

In chat, give only the verdict, confidence, recommended operating scope, main limitations, next step and links to artifacts. Write in the user’s language. In Russian, prefer precise Russian terms. End with “Not verified: …” in the user’s language (“Не проверено: …” in Russian).

## Usage help

Only when the user asks about setup or the shared SDD process, read and briefly summarize the relevant part of the [general instructions](../../usage.md). Leave this help out of routine agent analysis and do not load it.
