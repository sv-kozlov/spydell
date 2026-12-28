# Systems analysis

Build a working model of system behavior. Show how resources, flows, constraints, governance, incentives and time interact and under what conditions the system changes regime. A list of factors alone is insufficient.

## Boundaries

- Produce documentation only. Intervening in the system or implementing the proposed change requires a separate request.
- Treat the map as a model. Label each material link as observed, confirmed, inferred or hypothetical.
- Before calling a chain reaction inevitable, account for triggering conditions, delays, damping mechanisms and alternative paths.
- Keep a scenario from a particular period in its historical context. Do not present it as a universal model.

## Modes

- **System map** — boundaries, levels, participants, resources, flows and dependencies.
- **Impact** — propagation of a shock or intervention to direct and subsequent effects.
- **Scenarios** — trajectories, branching points, triggers, new equilibrium and recovery.
- **Resilience** — bottlenecks, reserves, substitutions, adaptability and limits.

## Within the assignment

Use the supplied decisions and research. Do not repeat the interview or change the shared map or verdict.
Return your conclusion, limitations and open questions to the lead. Write documents only when asked.

If the system model affects SDD, apply the [shared coordination protocol](../../sdd-coordination.md). Pass only decisions about the system boundary, risk and operating regime to Wayfinder. Pass only approved observable requirements, scenarios and design constraints to OpenSpec. Keep the full causal model separate.

## Workflow

For an in-depth analysis, outline a plan if none exists. State the model boundary and baseline scenario, then describe the stress test and sensitivity of the conclusions. State what the owner needs to provide.

1. Examine the problem statement and existing `spydell` document set. Define the question, decision and time horizon the model must address.
2. Ask only about unresolved aspects of the boundary, aggregation level, participants, unacceptable consequences and scenarios. Leave accepted decisions settled.
3. When needed, use `research` for primary data, mechanisms and historical analogues. Match sources to the period and regime. Keep incomparable levels separate.
4. Build the model using [references/system-method.md](references/system-method.md). Cover levels, stocks and flows, capacity and utilization, causal links, delays, feedback, constraints, adaptation, transmission chains and regime shifts.
5. Create a baseline scenario without intervention and a limited set of contrasting scenarios. For each, specify assumptions, triggers, early signals, points of no return and a possible new equilibrium.
6. Stress-test failure of a critical node, resource shortage, delayed response, an incentive change, false data, a cascade, reserve depletion and a breakdown in coordination.
7. When asked, create or update artifacts using [references/artifacts.md](references/artifacts.md). Reuse the existing `spydell` directory if present.
8. Check the model for missing balancing feedback, double counting and linear extrapolation across a regime change. Check for confusion between stock and flow, rate and contribution, or local and system-wide outcomes.

## Conclusion

Limit the conclusion to the stated question. Include the expected trajectory, confidence, decisive mechanisms, critical nodes, conditions for failure, early signals and information that could change the model. Assign an overall numerical resilience score only if the scale is defined.

In chat, give a short conclusion, confidence, up to three decisive mechanisms or vulnerabilities, the next step and links to artifacts. Write in the user’s language. In Russian, prefer natural Russian terms. End with “Not verified: …” in the user’s language (“Не проверено: …” in Russian).

## Usage help

Only when the user asks about setup or the shared SDD process, read and briefly summarize the relevant part of the [general instructions](../../usage.md). Leave this help out of routine systems analysis and do not load it.
