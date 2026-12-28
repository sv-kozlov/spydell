# Product analytics

[Choosing a method](index.md)

<a id="дерево-метрик"></a>

## Metric tree

To choose the primary metric, name the unit of value delivered. Break it down into verifiable factors with compatible windows and denominators. For example, successful operations = active users × attempts per user × success rate. For a monetary estimate, separate revenue and variable costs per unit.

Check how retries or a shift in audience composition could improve the metric while the goal goes unmet. Add a guardrail such as time to result or duplicate count. Check definitions against the [metric fields](evaluator/references/detailed/product-metrics.md). The tree explains the calculation. Test causality separately.

<a id="качество-событий"></a>

## Event quality

When a conclusion depends on telemetry, link each metric to the event time, source, schema version, attempt and operation IDs, required fields and arrival time. Distinguish display, click, acceptance and completion.

Use test data to exercise success, disconnection, retry, late arrival and a version change. Reconcile source records with the count of unique outcomes after filtering out test data. Locate the first discrepancy between source and report. Qualify the conclusion if event loss is indistinguishable from user abandonment.

<a id="воронки-и-когорты"></a>

## Funnels and cohorts

When conversion changes, define entry, step order, allowed repeats, completion window and counting unit. For retention, specify the cohort entry event, return criterion and permitted period of absence. Show the starting count and drop-offs at each step.

Compare cohorts of the same age. Three days of observation cannot yield a day-seven outcome. Recalculate within platforms or channels and with matched group composition. If the aggregate effect disappears, show how the composition changed. Separate a proposed cause from the observed association.

<a id="сравнение-вариантов"></a>

## Comparing variants

Before observing A/B outcomes, define the units of assignment and analysis, eligibility, baseline rate, minimum practically important effect in explicit units, acceptable error rates, power and stopping rule. Justify sample size and duration for the chosen design, accounting for repeated observations.

Check that assignments persist, participants actually see their variants and group sizes match the plan. Investigate unexpected imbalance and missing events before interpreting results. Compare the effect estimate and uncertainty interval with the cost of the decision and the guardrails. If the interval allows both substantial benefit and harm, the result remains inconclusive.
