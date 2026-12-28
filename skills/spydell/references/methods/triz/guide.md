# TRIZ

Turn a trade-off into a resolved contradiction. Follow the steps in order to move beyond the technical contradiction. Step 8 keeps plausible physical explanations separate from established facts. For the techniques and tables, see [references/triz-method.md](references/triz-method.md).

## Boundaries

- Produce documentation only. Treat ideas as hypotheses. Add a new requirement only after the user decides.
- If choosing an option or collecting data suffices and there is no contradiction, say so and skip TRIZ.
- Changing the system, code or source documents requires a separate request.
- Respect the stated constraints, including their meaning if renamed. If the best idea requires relaxing them, propose the smallest necessary extension separately.
- Use Altshuller’s matrix to explore possibilities. It cannot establish truth and requires interpretation for software.

## Within the assignment

Use the supplied decisions and research. Do not repeat the interview or change the shared map or verdict.
Return your conclusion, limitations and open questions to the lead. Write documents only when asked.

For effects on SDD, see [sdd-coordination.md](../../sdd-coordination.md).

## Workflow

For an in-depth analysis, outline a plan if none exists. Identify the key drawback, resources and ideal final result (IFR). Show the contradiction, ways to resolve it and the fact checks. State what the owner needs to provide.

1. **Problem and key drawback.** Identify the system, goal, constraints and current trade-off. Trace symptom → causal chain → key drawback (the changeable cause that affects the largest part of the chain). Frame the mini-problem as “achieve the result with minimal change to the system”.
2. **Resources before ideas.** Apply the system operator (subsystem/system/supersystem × before/during/after). An empty cell means nobody looked there for resources.
3. **IFR.** “X **itself** delivers Y without degrading Z or complicating the system.” Where possible, choose an existing resource for X.
4. **Contradictions.** In technical contradiction TC1, improving A degrades B. TC2 reverses the trade-off. Sharpen this into a physical contradiction. “Element E in the operating zone at the operating time must be both P and non-P.” In software, the operating zone is the component, call or buffer where the conflict arises. The operating time is a cycle, request or phase. If the contradiction expresses wishes alone, first identify the mechanism. If no real property emerges, stop at a sharply defined technical contradiction involving a specific component.
5. **Resolution.** Try separation in sequence — in time → in space → by condition → between levels. Then use the inventive principles (triz-method.md §7) to explore directions you missed.
6. **Transfer from other fields.** State the function in general terms without industry jargon. Find 2–3 fields with long experience performing it. Identify the mechanism and conditions for transfer. Without confirmation from `research` or documents, treat it as a hypothesis. Apply this to problems involving products, meaning and communication too.
7. **Concepts.** For each, identify the contradiction it resolves and the resource or transferred mechanism it uses. Include a minimal concept using current resources and an ambitious one closer to the IFR. Discard concepts that leave TC1 and TC2 unchanged. They merely restate the trade-off.
8. **Domain fact check.** Verify every claim about physics, physiology, statistics, protocols, APIs or regulations against project documents or `research`. Rely on model memory only for widely known mathematical and engineering facts. Verify code claims solely against the current revision’s code. Record discrepancies between documentation and code as findings. Turn unverified claims into hypotheses with verification plans.
9. **Reality check.** For each concept, specify the mechanism, exact change, main risk and cheapest experiment using real data. Set the metric and threshold before the experiment.
10. **Self-check.** The contradiction is resolved if both sides of the physical contradiction hold without a new sacrifice. If one side improves at the expense of the other, name the new trade-off and what it sacrifices. Are all constraints intact? Does the concept require anything unavailable? Say what to do first and why.

## Result

Return the contradiction, ranked concepts and questions requiring a decision. When asked, prepare `triz.md` using [references/artifacts.md](references/artifacts.md). Write in the user’s language. End with “Not verified: …” in the user’s language (“Не проверено: …” in Russian).

## Usage help

Only when the user asks about setup or the shared SDD process, read and briefly summarize the relevant part of the [general instructions](../../usage.md).
