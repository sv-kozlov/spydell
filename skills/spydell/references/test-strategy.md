# Test strategy and plan

## Basis

On the full route, the lead and QA write the [strategy in the roadmap](../../spydell-roadmap/SKILL.md#стратегия-тестирования). Revisit it when product boundaries, users, risks or infrastructure change. Link the owner's decision and acceptable residual risk to required methods, environments, thresholds, test order and stop conditions. For each delivery, cite the applicable rules and thresholds with their revision. Return unresolved choices to the owner.

After specification and before design, plan checks by scenario and [profile](profiles.md). In the Spydell schema, use `acceptance/qa-plan.md` and link to the matrix and tasks. Connect cases across profiles to cover the shared outcome. When there is no user journey, explain why only user-facing QA is inapplicable and retain technical checks. On a short route, one line linking to the relevant checks suffices. Without a specification, use an agreed example from the task or the owner's reply. Do not derive the expected result from observed behavior.

## Delivery plan

Record the decision to make, baseline, spec revision, delivery scope, environment and entry and exit criteria. For each scenario, name the component, quality attribute and consequence of failure. Fill in the rows below each scenario or link to existing records. Adapt this working form to the project's format.

| ID | Defect detected | Boundary, data and action | Who runs it | Setup | Repeat | Observable criterion |
| --- | --- | --- | --- | --- | --- | --- |
| Link to check | Violation of a property | Participants, state, step | Person or tool | Resources and time | Cost of another run | What to observe, where and why it is expected |

Before assigning work, identify who provides the test environment and access. Specify how to establish the initial state, observe the effect and clean up data. Estimate environment setup, data preparation, test preparation, machine time, human effort, waiting for resources and reruns separately. Give units and the basis for the estimates. Mark unknown costs explicitly. Account for queues for shared resources and dependencies between tasks.

Choose the narrowest boundary where the defect is observable. Keep all applicable checks. If risk is unknown, clarify the consequences before reducing coverage.

- For a changed rule, choose a fast test and the relevant regression checks. For an internal change that leaves integration points, critical paths and user behavior untouched, this suffices. Skip a new E2E test and an empty card. Always retain mandatory project checks.
- Test each changed integration point with a real participant in an isolated environment. Specify the versions on both sides and how to confirm that the real participant took part. If only a simulation is available, state its limits and leave integration verification open.
- For a critical path or risky integration point, add a separate automated E2E test. Include applicable failure and recovery. Check the final effect at the consumer. After a write, read the data back.
- For every changed user journey, plan a separate direct run through the real interface using the QA card on the integrated build. Give it its own ID and run. Never count the same E2E run twice.
- When a public API changes, plan an executable collection.

## Shared example

For a journey across components or services, place one example in the existing plan. Give its ID, starting data, role, action, responsible component, expected visible result and return path. Link the same revision from each participant. Compare the provider's outputs with the consumer's inputs step by step. A filter that must show three, then two, then one result needs three visible records at the start. Treat a disagreement as an open plan finding. Matching plans still require the assigned run.

## Reassess the actual changes

Before acceptance, the lead compares the actual diff of the integrated build against the plan's baseline. Trace changes through shared dependencies to all consumers and affected paths. If links are incomplete, keep what you found and add the agreed fallback regression suite. If no fallback is known, report the gap.

Compare revisions by ID. Show what stayed, what was added, changed or removed, and why. Extend the plan for the integrated build using the same format. For each exception, record its scope, reason, basis for the decision and condition for reconsideration. When that condition occurs, reconsider the exception and reinstate the necessary checks. An exception neither counts as a pass nor removes an obligation without an agreed revision.

<a id="ревью-плана"></a>

## Plan review

Independently predict the outcome from the original requirement. For each risk, give an example defect and identify the check that would fail on it. If all checks could pass while missing the goal, record the gap and the condition for closing it in the verdict. Verify mandatory methods against their sources. Check the feasibility of setup, data availability, timing and the executor's authority. Distinguish a missing method from an unavailable environment. Reviewing the plan does not verify the build.

After implementation, trace each change to checks in the new revision. Validate the basis for every exception against the current build. If the plan omits a consumer of a shared dependency, show the path to that consumer and the unverified outcome.
