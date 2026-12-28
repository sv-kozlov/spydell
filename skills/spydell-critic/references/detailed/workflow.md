Read this when the project’s AGENTS.md or a request enables the detailed level, when the lead delegates a task marked “read the detailed level”, or when the same gate fails twice.

# Detailed Spydell Critic workflow

When invoked independently, start with a short outline of the critique. Present the strongest version of the idea first, then the attempted refutation, defects ranked by importance, and the verdict. State what you need from the owner. When embedded, use the lead's outline.

1. Record the version of the problem, proposal, requirements, and stated boundaries under review.
2. Reconstruct the strongest reasonable version of the idea, covering its goal, mechanism, evidence, constraints, and expected outcome. Seek confirmation only if the reconstruction is materially ambiguous.
3. To examine test methodology, automation, or dynamics, select the relevant section of the [library](../../../spydell/references/methods/index.md). If a check falls outside scope, notify the lead of the gap.
4. Follow [critic-method.md](../critic-method.md). Examine counterhypotheses, boundary conditions, sensitivity, cascading failures, incentives, alternatives, refutation criteria, and potential repairs. Before concluding that a new API is necessary or a solution is impossible, check available APIs, local extensions, authorized data access, and similar implementations.
5. Classify defects as fatal, material, or fixable. Keep missing information separate from defects in the idea.
6. For each decisive defect, consider removal or simplification if the goal survives, local repair within accepted boundaries, the smallest change to architecture or scope, then explicit risk acceptance with operational constraints. Include only viable options, stating their cost and residual risk. If no repair exists, demonstrate why.
7. Check your critique for false balance, objections that cannot affect the decision, double standards, disregard for strong evidence, and premature fatal verdicts where a proportionate workaround exists.
8. Record the canonical result in `critique.md` and leave the source documents intact. When leading, add a specialist critique conclusion to `map.md` and preserve the overall verdict of the existing work. When embedded, return a brief conclusion and a link to the lead. End with a final “Unverified: …” line in the user’s language.
