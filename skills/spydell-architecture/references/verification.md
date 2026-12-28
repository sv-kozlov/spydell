# Boundary checks

Before implementing a new constraint, state the consequences of a violation, observable failure, allowed example, and enforcement method. For specification-only work, stop at the plan without running the generator or tests.

## Choosing a check

Preserve mandatory project rules. Reuse an existing test if it covers the required boundary and version. For gaps, estimate the costs of creating, running, and maintaining checks. Then choose a method for each uncovered constraint.

- A constraint critical because of requirements or consequences needs an automated test even without a generator. For example, test whether permission checks can be bypassed at the actual boundary.
- If an existing tool can cheaply derive an executable rule from the accepted model, generate and test the rule even for an ordinary constraint.
- Otherwise, a reproducible manual check is acceptable. State the rationale, preconditions, steps, and expected and observed results.

## Testing

Save the original rules and a clean baseline result before the experiment. Prepare an isolated copy with only the required source files and dependencies. Exclude secrets, Git history, and production data. Change exactly one factor per constraint. Check the rule, file, target, line, or handler response. Make a similar safe change in a separate copy. Count a check as successful only if it detects the violation for the expected reason and passes the allowed example. Distinguish missed violations, false positives, tool failures, insufficient permissions, and coverage gaps. For any of these outcomes, keep dependent acceptance open until correction and retesting. Tie observations to the rule and version. Repeat both experiments whenever the rule changes.

| Subject | Tool and test case |
|---|---|
| Model | Build, --check, Arch validate, and LikeC4 validate. Stale output must cause --check to fail |
| Imports | Run Easement for each root. Test a forbidden package and a reverse dependency |
| Service calls | Compare actual addresses with allowed CALL relationships. Try bypassing the gateway and making an allowed call through it |
| Behavior | Test the handler with controlled synchronization. Vary route, concurrency, or failure code one at a time |

Assess the freshness of derived files, imports, service relationships, and behavior separately. A clean result proves nothing for an unresolved dependency. List mapped modules, indexed files, separate adapters, unchecked relationships, detected violations, and false positives.

For the [order model](../assets/model.arch), show both results side by side.

| Check | Forbidden Domain → Entry | Allowed Entry → Domain | Conclusion |
|---|---|---|---|
| Working enforcement | Rejected by `domain-no-entry` | Passed | This pair is verified |
| Missed violation | Passed | Passed | Check whether the source file and prohibition were included |
| False positive | Rejected | Rejected | Check the relationship direction and permission in the rules |

A prohibition and permission in the generated file establish only that the rules were transferred.
Assessing import enforcement requires results from both copies of the source.

## Easement

Place the corresponding generated/easement/<ROOT>/easement.yml at each project root in the test copy. First compare the file selection in pyrightconfig.json with the project's selection. Keep additional local rules in a separate check. Run easement explain on representative files and easement check --no-cache --no-baseline --format json. Examine violations, stats.uncovered, unmapped_files, and evidence_gaps. An entry in coverage.json indicates a group mapping. Verify actual coverage using the index and a deliberate violation.

## Optional Compose and browser adapter

In the client scope, set SERVICES to the web service name and PATH to the source directory. Give the backend and gateway their own SERVICES. Specify CALL relationships from client to gateway and from gateway to backend. Add a manifest scope and a prohibition to the model. In this example the queue service is queue, the client scope is ui, and the backend scope is backend.

```text
CONT: infra
  PROJECT_REF: -
  SERVICES: queue
  PATH: deploy
  LABEL: Queue
  KIND: store
  DESC: Job transport
  MOD: Queue
    FILE: compose.yaml
    LABEL: Queue
    BND: Accepts messages
    CHECK: compose

RULE: web-no-backend
  TYPE: no_dependency
  FROM: ui
  TO: backend
  BROWSER_HOSTS: localhost:9000; 127.0.0.1:9000
  WHY: The client calls through the gateway.
```

List every Compose service exactly once. After generation, run the following command from the skill directory. It requires PyYAML, Node.js, TypeScript in the client, Easement, and scip-python with a working pip. Set PROJECT to a trusted project copy.

```sh
python3 scripts/deployment.py --model "$MODEL" "$PROJECT"
```

The script extracts depends_on, service addresses in environment, and statically identifiable destinations of browser network calls. It passes each pair of scopes to Easement as an import in a temporary graph. Inspect sources for each violation. String contents and comments outside calls do not constitute violations on their own. Check dynamic addresses from dynamic_calls, custom wrappers, proxies, and actual routes separately. Grouping hides relationships within a scope. For Compose files with overlays and substitutions, verify the resolved configuration separately.

When comparing versions and accepting a boundary, apply the [architecture debt assessment rules](../../spydell/references/verification.md#architectural-debt).
