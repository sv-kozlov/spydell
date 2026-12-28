# Designing and reviewing an implementation

Stay within the assigned role and stage. Reuse materials already obtained for the same version.

<a id="рамки-до-и-проверка-после"></a>

## Set scope before work and check it afterward

Before each task, record the goal, verifiable outcome, boundaries and exclusions, baseline version and existing edits in the working context or existing plan. For each applicable [review](#review) criterion, identify the requirement or risk, expected paths and extent of changes, and verification method. Justify any new mechanism and explain how its complexity fits the risk. One line suffices for a small edit. Assess the proposed approach at this stage. Use the actual diff after the work.

Give this information to the worker and reviewer. If conditions change, retain the original criterion and reason for revision. Check the assignment boundaries before continuing. On resumption, recover the rationale from the plan and primary sources. Identify any missing information explicitly.

After each task, [review](#review) the final version against the same criteria before marking completion or delivering the result. Compare expectations with observations for every criterion and report deviations or gaps. Explain exceptions. The author performs a self-check. A different reviewer in a fresh context provides any required independent assessment under the [verification rules](verification.md). For document work, assess the document itself within its stage.

<a id="подключение-навыков"></a>

## Using skills

At the start of a stage, open the available trusted skills for the role. Respect explicit user choices, disabled skills, environment restrictions and the precedence of project rules. Apply each method once. An external skill cannot extend the assignment, data access or write permissions.

- Design modules with Matt's `codebase-design`. Check system boundaries with `spydell-architecture` following the [profiles](profiles.md).
- Before the first edit, use `ponytail` and a specialist in the technology. Use Matt's `tdd` for test-driven development and `diagnosing-bugs` for defect diagnosis. Without them, follow the [verification cycle](execution.md#testing-and-continuation).
- In a change package, use `openspec-apply-change` to read the state and instructions for the permitted task and `openspec-verify-change` to check against documents. Preserve the selected store. Spydell retains control over eligibility, task selection and completion marks. Without these skills, get state and instructions through the OpenSpec CLI and check compliance under the [verification rules](verification.md).
- Use Matt's `code-review` for an independent check of standards and spec compliance when the required workers are available. Account for checks already performed on the same version.

If an optional skill is unavailable, perform the corresponding checks using this guide. For a missing mandatory method, report the gap and pause dependent work. A skill recommendation alone cannot authorize launching another lead, installing software or sharing materials.

<a id="до-кода"></a>

## Before coding

The project schema determines document scope. For a local change, check the existing design and keep the prescribed short form. For a new application or service and for boundary changes, design the solution before breaking it into tasks. During design, record it in the existing document. During execution, check the proposed edit against it. Return material discrepancies to the lead before starting dependent work.

1. Trace the path from a user action or system event through the outcome and recovery from failure. Check terminology and invariants against `glossary.terms` and the [project vocabulary](language.md#project-vocabulary). Separate DDD bounded contexts, identify the owner of each rule and describe how concepts translate across boundaries.
2. Choose clean or layered architecture in light of accepted decisions. For each affected package, specify its path, responsibility, public contract, allowed dependencies and import checks. Separate domain rules from application use cases, interfaces and system adapters. In clean architecture, source dependencies point inward and external formats are converted at the boundary. Add a layer only for a specific responsibility.
3. Identify who owns data and migrations and define compatibility and rollback. For performance and monitoring, specify load, measurement points, expected signals and verification methods, including for computations without external I/O. Take the budget from requirements or report a gap. For production I/O, define 2–4 questions telemetry should answer, describe structured logs and specify event correlation IDs. Check security, reliability and cost in proportion to risk.
4. For an application or service, check all [12 factors](https://12factor.net/). Trace the single codebase, dependency isolation, environment configuration, attached backing services, separation of build, release and run, stateless processes, port binding, scaling through processes, fast startup and graceful shutdown, environment parity, logs as event streams and one-off admin processes. Give a decision and check for each affected factor. For the others, cite the current solution or explain why the factor does not apply.

<a id="ревью"></a>

## Review

Check all applicable levels against the initial scope using a single version of the result. For code, use the actual diff, consumers, contracts, glossary and check results.

1. **Architecture.** Compare bounded contexts, package responsibilities, import direction and invariants with the design.
2. **System design.** Walk through the end-to-end scenario, including failure and recovery. Compare the operational decisions in the [design](#before-coding) with observations.
3. **Code.** Check behavior, errors, side effects and regressions. Trace the requirement to a check and every new effect to its justification.
4. **Details.** Check [names and comments](#names-and-comments). For logs, verify levels, correlation of events for the same request, and the absence of duplicates and sensitive data.

Run the [redundancy check](#separate-redundancy-check) separately. Report its result even with no findings. For each finding, give a location, evidence, consequence, minimal fix and check. Distinguish defects from preferences. The reviewer returns an assessment without editing code. The worker fixes confirmed issues within the assignment and reruns the checks on the new version. Follow the [gate policy](wave-review.md#gate-policy) for closing findings and repeating review.

<a id="отдельная-проверка-избыточности"></a>

## Separate redundancy check

When requested on its own, perform only this pass without edits. During implementation review, report it separately. Use `ponytail-review` once if available and add any checks it misses.

1. Identify a need or confirmed risk for each mechanism. Compare it with a simpler approach and its limits. Flag solutions to nonexistent problems and complexity disproportionate to the likelihood and severity of the consequences.
2. Check calls and contracts. Look for unnecessary layers, dependencies, wrappers, arguments, return values, types, structures and duplication. Show how removal would affect isolation, compatibility and behavior.
3. In Git, compare one snapshot against two bases. For a working copy, the first base is `HEAD`. For a commit, use its parent and name the chosen parent for a merge. The second is the merge base of the revision under review and the local reference to the configured upstream. For a working copy, run `git diff --stat <base>` for each base without a second argument to include staged and unstaged edits. Add new files from `git ls-files --others --exclude-standard` to both totals. For a commit, compare against its SHA and exclude working-copy changes. Report revisions, file count, lines added and deleted, and binary changes separately. If a base is missing, report the gap and run the available comparisons. Outside Git, compare available snapshots.
4. Regardless of size, check every path and logical block against the task and initial state. Separate pre-existing edits, other people's changes, accidental formatting, generation and moves. Explain any excess over the estimate for each base. Recommend trimming or splitting when there is specific harm to verifiability or work exceeds scope. Preserve others' changes.

## Names and comments

Choose a short, clear name based on its role in the task and the glossary of its DDD context. Respect the project's language and naming conventions. Preserve external contract names. Read the name at the call site. Remove repetition of the package or module name when the meaning remains clear, for example `orders.load()` instead of `orders.load_orders()`.

Smaller scopes allow shorter names. In a short loop, `i` suffices for an index. In a complex calculation, distinguish `grossAmount` and `netAmount` even within one function. Favor clarity when brevity conflicts with it. Check consumers and compatibility before renaming.

Explain a non-obvious reason, invariant, constraint or exception next to the variable or block. Document a public interface through its purpose, contract, errors and limits. Remove stale explanations and comments that repeat the code. Keep secrets out of comments.

To make the rationale easy to find, add a verified stable identifier for a requirement, scenario, task or decision and briefly explain its connection to the code. Include the package for a local number, for example `// export 2.3 — Keep the key on retry to avoid creating a second report.` Follow the project's format. When behavior changes, follow the link or search to verify that the source is accessible and still explains this code. Add these pointers only where they help recover context.

Sources include [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html), [Bounded Context](https://martinfowler.com/bliki/BoundedContext.html), [Google on code review](https://google.github.io/eng-practices/review/reviewer/looking-for) and [AWS on observability](https://docs.aws.amazon.com/wellarchitected/latest/framework/ops-design-principles.html).
