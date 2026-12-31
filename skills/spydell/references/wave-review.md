# Mandatory wave completion

Use this procedure when assigned to implement waves on the full route or check their completion. In verification mode, assess every step without fixes, writes, publication, Git cleanup or calls to external services. Flag missing items as gaps. All corrective actions below apply to a worker under a separate assignment. For the short route, see the [main skill](../SKILL.md). For documentation-only tasks, describe the checks without running anything. The lead
coordinates the implementation, review and QA specialists. Keep those roles separate. A component without its own OpenSpec change (SDK, CLI)
follows the same cycle. The lead initiates independent review at the end of the work block. For wave sessions,
see [orchestration.md](orchestration.md).

## Version under review

Record the included changes, base and merge base, commit or build under review and document revisions. For uncommitted work,
capture a reproducible diff snapshot with the base SHA. Check both individual changes and the integrated result.
For multiple repositories, follow [multi-repo.md](multi-repo.md).

<a id="пункты-приёмки-в-плане"></a>

## Acceptance items in the plan

Place the acceptance group in the change that closes the wave. For a wave with multiple changes, use one coordinating change and link the common report to all the others. For a single change with one capability that does not close a wave, keep integration checks with independent code review. Determine QA scope from the [plan](test-strategy.md) and add a repeat code review with QA results. Add independent spec review if the proposal identifies significant risk. Remove other items without marking them complete. Completing a single change in isolation leaves the wave open.

## Cycle

1. Run standard tests and mandatory project checks. Isolate flaky tests and investigate the cause. A passing rerun
   does not count. Record the instability under “Not completed” with an owner.
2. Conduct an independent [engineering review](engineering.md#review). Give the reviewer the exact diff, original task scope, requirements, context, the map's “Review requirements” section,
   AGENTS.md rules and project review skills. Report code quality (one reviewer per stack for multiple stacks) separately from spec compliance
   using a requirement → scenario → implementation → test → status matrix. If `CONSTRAINTS.md` exists, check the diff for lowered standards
   in thresholds, suppressed checks, skipped or deleted tests, removed assertions and stubs.
   The reviewer reads through `git diff`/`git show`, leaves the shared working copy untouched (no checkout, reset or stash),
   and runs tests in a separate worktree. Divide broad acceptance work among reviewers by review dimension and file. Resume an interrupted
   review with the same reviewer. After a material edit, review the entire current diff.
3. Run QA on the shared build following [spydell-qa](../../spydell-qa/SKILL.md). Explain why each excluded part is inapplicable.
4. Repeat code review with the QA plan and report, even if all cases passed. Fixes restart the cycle of tests,
   review and QA retesting. If two fixes sharing an assumption fail the same check, record the assumption
   and test it by observation before the next fix.
5. Run an independent `spydell-spec-review` on documents for this wave and the next (you may reuse
   the compliance report from step 2). Fix defects in code. Apply agreed changes to the source and dependent documents.
   Route new choices to spydell-grilling. Refresh outdated text without changing scope.
6. Resolve document findings and recheck them. Never rewrite specs to legitimize a defect.
7. Compare `shortcut:` in code (use `ponytail-debt` if installed) with the “Accepted simplifications” register. Flag a marker without a condition
   for reconsideration or a register entry. A condition now met becomes work for the next wave.
8. Revisit next-wave specs against the verified implementation, QA and decisions. They remain provisional until then.
9. Process lessons with [spydell-retro](../../spydell-retro/SKILL.md).
10. Only with explicit permission to rewrite history, clean up Git as described below.

If there is no next wave, reconcile the initiative documents one final time.

## External assessment

After integration and QA, before closing the wave, check the [grounds and procedure for external review](verification.md#external-assessment). For a single wave, check final obligations. If there is a next wave, check its prerequisites.

## Git cleanup

In each wave repository, work after all fixes and before the acceptance document. Aim for a history a person
can review commit by commit.

1. Before rewriting, create a backup branch with `git branch backup/<wave> HEAD`.
2. Reorganize wave branch commits that have yet to reach the shared branch.
   - Make each commit one independently verifiable logical change that could stand alone as a PR.
   - Order commits to show the progression. Remove before restructuring, put a failing test before the fix, a contract before
     its consumers and a skeleton before the feature.
   - Aim for about 100 changed lines, up to 300 for one logical change. Split anything over 1,000.
     Commit renames, formatting and generated files separately and exclude them from the size count.
   - Avoid excessive fragmentation. Fold typo and review fixes into the commit they belong to.
     Keep tests and documents with their corresponding code.
   - Separate refactoring from behavior changes. Follow project conventions for messages.
   Make clean commits step by step as you work. Regroup them during cleanup and keep the wave split into logical commits.
   Agents cannot use interactive Git modes. Use fixup commits with autosquash or rebuild from the base
   (`git reset --soft <base>` followed by commits grouped by path).
3. If the final tree matches the backup (`git diff backup/<wave> HEAD` is empty), review and QA verdicts remain
   valid. Record the reviewed revision and the revision after reorganization in the acceptance document. If the tree changed,
   repeat affected checks. Run quick checks on each commit when possible and always on the final result.
4. Rewrite only unpublished commits or your own slice branch. For a published branch of your own, use
   `git push --force-with-lease` with permission from the owner or run contract ([autonomy.md](autonomy.md)). Never rewrite
   shared branches or other people's slice branches. Only the owner of a slice branch may rewrite it.
5. Remove worktrees of merged, completed tasks only if this wave created them and recorded them in the run log or
   the map's “Sessions” section (`git worktree remove`, then `git worktree prune`). Leave other worktrees alone,
   including those the environment created for a related session. Show worktrees
   with uncommitted edits to the owner and await a decision. Delete merged task branches and remove the backup branch after
   the wave merges. Remove temporary files and session artifacts outside `.gitignore`.
6. List wave branch commits in the acceptance document with hash, message and size.

## Gate policy

Code review and `spydell-spec-review` share the severity scale blocker, major, minor and cosmetic. By default, resolve
all confirmed findings before passing the gate. The owner may set a different policy through a dated decision linked
from the roadmap. For example, fix blocker and major findings and everything affecting correctness, security, compatibility
or data, and log minor and cosmetic findings with locations. The policy may allow dependent implementation for the next
wave to begin before the previous wave's manual gate. Such work is provisional and stops on a failed or blocked case.
Without this decision, dependent implementation waits for the gate.

**Review round convergence** applies to all review gates, including wave acceptance, `spydell-spec-review` before apply and code review.
Allow up to three rounds per gate. Add a round for a new source only when you name the source and give a reason. If the review
has not converged after three rounds, stop and present the remaining findings to the owner. Recommend whether to keep them
on record or continue. Date the decision. Neither round count nor moving items to the backlog closes a gate on its own.

## Closure

Follow “Review round convergence” above for the round count. Fix and retest confirmed findings or record them if policy permits.
Close refuted findings with verifiable grounds. Keep disputed and unverified findings open.
If CI exists, readiness requires passing CI on the final revision. The owner merges the wave into the shared branch. After
the merge, run tests on the result, repeat affected checks if there was a conflict, and record the post-merge revision
in the acceptance document. Moving an item to the backlog
leaves it unfixed. Report external blockers with the next step. Never claim a blocked gate passed.

Use the headings `Revisions`, `Tests`, `Review`, `QA`, `Recurring finding classes` and `Not completed` in the wave summary. Give verified revisions by repository, reviews by dimension and task marks. Under `Not completed`, list every open QA case by ID with `Owner: …` and `Next step: …`.

- For a v2 package, prepare [v2 acceptance](../../spydell-verify/SKILL.md#v2-acceptance). Return protocol additions to the lead in your reply.
- For a legacy package, retain the [legacy format](../../spydell-qa/SKILL.md#legacy-format). In Markdown, use `acceptance.md` for the wave summary and `acceptance/` for details. Check the relevant files with [check.py](../scripts/check.py) using `acceptance`, `qa` and `trace`.
- Without a package, follow the [wave document layout](artifacts.md).

Before closing each package, run `spydell check coverage --change NAME --build BUILD` on the final build and `openspec validate <name> --strict --json` in every OpenSpec root (for a shared store, use `--store <id>`). Validation errors block closure. Add a link to the result in `roadmap.md` and the state in `map.md`.

Dependent implementation for the next wave must wait while findings block under the policy, mandatory cases fail or remain
blocked, or prerequisites lack agreement. Independent research and preliminary documents may proceed.
Closing a wave grants no permission for production rollout or publication.
