# User profile

For a local edit using an existing token with no behavior change, check the instance against the reference and stop there.

For a journey change, identify the role, goal, and current scenario. Link affected CJM steps to touchpoints, requirements, and checks. Describe the target journey for a new flow. For an existing flow, compare the target with the current journey and distinguish the observed problem from a hypothesis about its cause. Walk from entry and preconditions through the changed step to a clear outcome. Include adjacent steps, failure, interruption, return, and recovery.

Check journey currency using the [CJM guide](journeys.md).

**Text dialogue.** Use actual exchanges to check how the person understands the outcome, corrects an error, and continues. For a screenless conversation, skip layouts, components, and visual tokens.

**Graphical interface.** Follow the [design step](ux-design.md) for the concept, design system, and approvals. Comparisons must account for constraints and accessibility. Follow [spydell-ui-design](../../spydell-ui-design/SKILL.md) for state handoff. For a new shared element, find every screen that consumes it. Keep it a proposal until approved. If the reference changed, hold dependent handoffs until [links and approvals are reviewed](ux-design.md#updating-documents-when-the-design-changes).

**Screen acceptance.** For a planned visual comparison, include `spydell-ui-review` in the task's `required_skills.verify` when authoring the plan. Compare the implementation with the approved revision using [spydell-ui-review](../../spydell-ui-review/SKILL.md). Repeat the journey in the build. Check transitions, errors, accessibility, supported sizes, and themes. If the reference is unavailable, specify exactly what remains unverified.
