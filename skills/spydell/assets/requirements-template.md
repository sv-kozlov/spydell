# <Initiative name> — requirements

<!-- Follow the requirements profile in references/profiles-documents.md and the section on requirements
     and rules in references/planning-methods.md. Mark each item as a fact, assumption, conflict or decision. -->

## Sources and decisions
<!-- Link the concept, decision IDs in the map and project documents. -->

## Requirements

<!-- Weak example. “The system must export reports quickly and conveniently” combines several demands.
     “Quickly” and “conveniently” cannot be tested as written. The actor and timing are unclear.
     Testable example.
     REQ-3 (decision R2_Q4). A manager exports the report for the selected period as a PDF
     with one command on the report card.
     Expected result. The file downloads with the same rows and totals as on screen.
     If there is no data for that period, show a clear message and create no empty file.
     Repeating the command while the export is running does not start a second export.
     Threshold. Up to 10,000 rows in at most 5 seconds in a test environment with a copy of production data
     (assumption to verify in QA). -->

## Change contract
<!-- For commands that change state, describe actor + input → target → actions → observable result.
     Specify forbidden actions. Cover a missing target, a goal already reached, retries,
     concurrent runs and failure between steps (references/method.md). -->

## Rules and decision table
## Quality requirements
<!-- Specify the metric and test environment for each threshold.
     Record an unsupported threshold as an open risk. Do not invent an SLA. -->

## Conflicts
<!-- Conflict | parties | decision owner | deadline. An open conflict blocks handoff of the affected slice. -->

## Traceability
<!-- For significant requirements, trace need → requirement → decision → check → evidence. -->
