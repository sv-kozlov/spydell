# Incidents and technical debt

[Choosing a method](index.md)

<a id="разбор-инцидента"></a>

## Incident analysis

After a failure, reconstruct the timeline from evidence and include the time zone. Distinguish onset of impact, detection, containment and actual recovery. Estimate the extent of the impact and mark unknown intervals. Analyze the initial failure, propagation and missed signal without blaming individuals.

For each material factor, identify a safeguard that would have changed the outcome. For each agreed action, name an owner, an agreed deadline or condition for revisiting it, and a reproducible check. Close the action once evidence shows that a similar failure is prevented, detected earlier or limited in scope.

<a id="цена-технического-долга"></a>

## Cost of technical debt

When someone proposes deferring a fix, distinguish the current defect, future risk and recurring cost of the workaround. Compare frequency × cost per occurrence over a given period with the one-time cost of a fix. For uncertain losses, give a range and explain its basis.

Compare eliminating the debt, limiting its impact and deliberately retaining it. Name the trigger for reconsideration, the owner and an observable condition for closure. For example, for manual reconciliation after a release, check whether the next release eliminates that work while keeping the original error detectable.
