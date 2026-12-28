# Autonomous run

Extended work without owner intervention requires a run contract. Without one, use normal mode and refer material
choices to the owner immediately. Autonomy leaves every check in force. Gates, automated checks and independent
reviewers work as usual.

## Contract

The owner requests autonomous work, for example “Work autonomously through the end of wave 3.” Start the run only when
its critical path has no open `spydell-grilling` questions on the frontier. Otherwise conduct an interview round first.
Fill in the contract defaults, show it to the owner once and, after confirmation, record it as a dated decision in the
map's “Run contract” section ([artifacts.md](artifacts.md)). Each contract change requires a new dated decision.

| Field | Default |
| --- | --- |
| Scope | Analysis through implementation-ready changes, including specs, technical design and spec review. Implement waves only when the contract covers implementation |
| Trial unit | The project's first run and its first run with implementation stop after the first wave with a report. Then follow the trust levels below |
| Delegated decisions | UI copy within the glossary, internal names, test structure, refactoring within a module, choosing between equivalent options in libraries already in use, task breakdown |
| Provisional implementation behind a flag | Prohibited |
| Git | Commit to the working branch and reorganize commits before publication. Before each commit, run the project's secret scanner if available. Otherwise inspect staged changes for keys, tokens and passwords. Stop before committing if anything is found. Push the branch, draft a PR or use `--force-with-lease` on your own branch after cleanup only if the contract allows it |
| Permissions | Run sessions are headless and cannot ask the owner. Limit file edits and listed commands (Git without push, tests, `openspec`, `check.py`) to the worktree. Bypass checks only inside an external sandbox. Copy each environment's launch command verbatim from the project's `models.md` into this contract, including all permission and prohibition flags. Vary only the brief, model, effort and directory at launch. For environment flags, see [usage.md](usage.md), “Starting sessions” |
| Budget | Scope from the first row, at most three rounds per gate, deadline and funds for the run. Follow [orchestration.md](orchestration.md) for the parallel agent limit. Where session cost is hidden, limit the number of sessions |
| Stall timeout | 45 minutes without observable activity such as a log entry, commit or worktree change |
| Reporting | Run log, report after each wave and final digest |

Never delegate decisions on user-visible behavior, external contracts, data and migrations, security
and availability, or paid and external services. Never autonomously merge, deploy, publish, send external
messages or act on live services and devices.

## Trust levels

- Step down. Stop after every wave in the next run if the owner overturned an agent decision in the previous run,
  a gate failed twice after raising the model class or a launch command deviated from the contract.
- Step up. Continue past the first wave without stopping in the next run if the previous run was accepted
  and no condition for stepping down applied.
- Record the level in the contract. The owner may set it directly through a dated decision.

## Running the work

- The session that confirmed the contract leads the run. Give each wave its own lead in a new session
  with a brief following [orchestration.md](orchestration.md). After each wave, reconcile the log with live state and start the next.
  For launch methods and the fallback, see [usage.md](usage.md), “Starting sessions”.
- The watcher tracks activity. The lead interprets it. Run
  `python3 <spydell>/scripts/watch.py <set> --worktree <path> --stuck-after <timeout>` in the background with one `--worktree`
  per active wave session. The watcher exits on an event and wakes the lead. On `log`, compare new log lines
  with live state. On `stuck`, the named worktrees have shown no activity beyond the timeout. Stop their sessions
  and restart according to the failure cause ([orchestration.md](orchestration.md)). On `restart`, a scheduled restart after an hour,
  check the run. After each event, restart the watcher with the worktrees of currently active sessions. During a long read-only check
  (e2e, build), update the heartbeat every few minutes with `touch "$(git rev-parse --absolute-git-dir)/spydell-pulse"`
  in that worktree. Otherwise the watcher will classify the session as stalled.
- The lead starts each session with the command in the contract. On permission denial, park the item or stop. Only the owner
  may change the launch command by amending the contract.
- Make delegated decisions yourself and record them in the map with a code and the label “decided by agent”.
- Park decisions outside the list. Add the question to the frontier with options and a recommendation, set dependent slices to `needs-decision`
  and continue independent work. Use a provisional implementation behind a flag only when the contract permits it.
- Park design approval, human QA cases and actions outside the permitted set in the same way.
- At each wave boundary, run `python3 <spydell>/scripts/check.py run <set>` to compare logged launch commands
  with the contract. It checks all flags except brief, model, effort, directory, output and budget.

## Stopping

Stop the run and write a digest if any of the following occurs.

- A gate fails twice after raising the model class.
- Parked decisions block most remaining slices.
- The budget runs out, including funds.
- The next step requires an action outside the permitted set.
- A launch command deviates from the contract.
- A blocker-level finding about security or data is confirmed.

## Log, reports and digest

- Keep `run-log.md` in the artifact set. Use one row per decision, session launch or gate with these columns — Time | Wave and slice | What |
  Why | Evidence | Result | Model, class and effort. For a launch, start the “What” cell with “launch”
  and include the actual launch command as code in the evidence cell, along with session cost if visible. For a gate, record
  the revision assessed, total findings and number accepted.
- After each wave, give the owner a short report on completed and verified work, agent decisions, parked items and next steps.
  For progress tracking, see the [guide](artifacts.md#dashboard).
- In the final digest, list completed and verified work with revisions, agent decisions with codes (the owner may overturn them),
  parked questions with recommendations, money spent or session count, and “Unverified” items. Distinguish gates
  with no findings, gates with no accepted findings and verdicts on earlier revisions. For retrospective signals, follow
  [spydell-retro](../../spydell-retro/SKILL.md).
