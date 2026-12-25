# Method for analyzing a complex system

See [detailed/system-method-checklist.md](detailed/system-method-checklist.md) for step-by-step checklists.

## 1. Question, boundary and levels

Define the decision, time horizon and level of detail along the sequence `local task → module → process → project → subsystem → integrated system`. Local efficiency alone cannot establish a system-wide outcome. Check boundary coverage using the system operator (see the [TRIZ](../../triz/references/triz-method.md#system-operator) table). An empty cell marks an unchecked area and provides no evidence of absence.

## 2. Participants and capacity to act

For each significant participant, identify goals, resources, authority, incentives, loss tolerance, ability to learn and coordinate, and dependencies. Look beyond any single resource. Logistics, management, skills or trust can limit capacity.

## 3. Stocks, flows, capacity and bottlenecks

Find the required component in short supply (the bottleneck). Distinguish nominal capacity from actual output. Account for reserves, substitutability and recovery time.

## 4. Composition of an aggregate

Break the aggregate metric into components. Distinguish high percentage growth in a small category from a large contribution, a change in stock from a flow, seasonality from a sustained driver, and nominal availability from actual availability. Check units, denominators, periods and double counting.

## 5. Causal map

For each material link, specify direction and sign, mechanism, strength or range, delay, conditions under which it holds, source and confidence, a competing explanation and an observation that would disprove it. Putting a correlation on a diagram cannot establish causation.

## 6. Feedback and adaptation

Identify reinforcing and balancing loops. Check how participants will change their behavior after intervention and whether feedback could change sign after a delay or threshold.

## 7. Impact transmission chain

Trace the sequence `initial event → change in availability or cost → operational bottleneck → participant response → impact on output and demand → financial and institutional consequences → feedback`. For each transition, specify delay, channel, safety margin, amplification or damping, alternative path and early signal. Count each effect only once.

## 8. Phase transition

Specify the parameter or conditions bringing the system toward a threshold, observable precursors, mechanism of regime change, what stops working, reversibility and hysteresis, and a plausible new equilibrium. An accelerating trend alone cannot establish a transition.

## 9. Scenarios

Build a baseline without intervention and two or three contrasting scenarios. For each, specify assumptions, decisive links, participant behavior, thresholds and points of no return, early signals and final equilibrium. Give the scenarios genuinely different mechanisms.

## 10. Intervention and resilience

Stress-test critical node failure, simultaneous shortages, delayed response, a false signal, conflict between participants, buffer depletion and a cascade. Describe each risk as a conditional scenario with a trigger. Avoid claims of inevitability.

## 11. Synthesis

Identify the links and constraints that determine the conclusion. Show unknowns, weak links and information that could change the model. If the map does not help the decision, simplify it.

## Passing constraints to the roadmap

Pass the sequence `evidence → risk mechanism → affected workstream → required outcome → wave exit criterion` to `spydell-roadmap`. Risk alone does not make work a blocker. A measurable constraint needs a load or failure context, observable outcome, source for the threshold and a verification method. Defer the choice of technical mechanism at the concept stage. After defining requirements, compare trade-offs and reversibility.

This adapts transition architecture, NFR and risk methods from
[the authors’ sources](../../../sources.md). A roadmap need not include a system model in every case.
