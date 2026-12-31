# Using Spydell in a collaborative SDD workflow

Provide this guide only when the user asks how to use, install, configure or collaborate with Spydell. Keep it out of routine analysis, maps, requirements, RFCs and final replies unless requested.

## What to install

Spydell produces analysis documents on its own. The full collaborative process requires additional capabilities. Check the list of available skills before starting each relevant stage.

The Spydell family includes the following skills.

- `spydell-plan` manages the [project task queue](../../spydell-plan/SKILL.md).
- `spydell-spec`, `spydell-implement` and `spydell-verify` provide [stage entry points](../SKILL.md).
- `spydell` provides a single entry point from concept through requirements and coordinates the assigned process.
- `spydell-glossary` [builds the glossary](../../spydell-glossary/SKILL.md).
- `spydell-grilling` interviews the owner in rounds along a decision tree, covering decisions and experience, question codes and recording in the map.
- `spydell-interviewer` [manages the conversation and interprets answers](../../spydell-interviewer/SKILL.md).
- `spydell-roadmap` handles epics, slices, dependencies, waves and revisions based on implementation results.
- `spydell-spec-review` independently reviews documents and readiness of upcoming specs.
- `spydell-qa` handles [cards, API collections, direct execution and reporting](../../spydell-qa/SKILL.md).
- `spydell-retro` draws lessons from a session or wave, covering project mechanisms, candidates and occasional issues for the Spydell repository, and proposals for new project skills.

A change package requires the OpenSpec CLI and the Spydell utility. The table shows how to perform each stage. Spydell skills refer to capabilities
because skill names vary by toolkit and environment. These mappings were tested with Matt 1.2.3, ponytail 5.3.3 and OpenSpec 1.16.0.
Recheck names and boundaries after upgrades.

| Capability | Claude Code | Codex | Fallback if the skill is missing |
| --- | --- | --- | --- |
| Verify facts against primary sources | `research` (Matt) | `$research` | Brief a subagent with a question and criterion. List sources in `research.md` |
| Prototype when a decision cannot be made on paper | `prototype` (Matt) | `$prototype` | Create a minimal script or draft mockup and record the conclusion in the map |
| Tests during apply | `mattpocock-skills:tdd` | `$tdd` | Write a failing test at the seam in the design, then code for the task in `tasks.md` |
| Debug a defect in a wave | `diagnosing-bugs` (Matt) | `$diagnosing-bugs` | Reproduce → hypothesize → test by running. Log the process |
| Review code for quality and requirements compliance | `spydell-verify` and [review skill selection](../../../docs/reader.md#review-skill-selection) | `$spydell-verify` and [review skill selection](../../../docs/reader.md#review-skill-selection) | Brief a reviewer subagent under [wave-review.md](wave-review.md) to cover both dimensions |

In other environments, including Gemini, use names from the environment's available skills list. These environments have not been tested.

Use optional dependencies when installed. Otherwise take the fallback without requiring installation.

- `wayfinder` (Matt) keeps a decision log across sessions only under the conditions in
  [sdd-coordination.md](sdd-coordination.md). Without it, keep decisions in `map.md`.
- `constraint-driven-development` (Osmani) conducts a one-time interview about project engineering standards in `CONSTRAINTS.md`
  before the first apply. Without it, write a brief set of standards in the same `CONSTRAINTS.md` yourself,
  including mandatory checks, thresholds and prohibitions.
- For browser use and failure handling, follow [scenario verification](../../spydell-qa/SKILL.md#verify-a-scenario).
- For development and review skills, follow the [engineering guide](engineering.md#using-skills). At the end of a wave, `ponytail-debt` collects `shortcut:` markers.

Spydell describes techniques from other toolkits in its own words without copying their skills.
For a given role, project skills (from repository skill directories and those required by AGENTS.md) take precedence over the list here.
Use one skill per role. Avoid running equivalent skills from other toolkits in parallel
(`test-driven-development`, `systematic-debugging` and similar). Under Spydell, skip the superpowers pipeline
(`brainstorming`, `writing-plans`), even if its description calls for invocation before any work.
Spydell handles the concept, requirements and plan.

`spydell-grilling` and `spydell-interviewer` run the interview together. Matt's `grilling` and `grill-me` are unnecessary in Spydell work.

`wayfinder` (like `grill-me`, `to-spec` and `handoff`) is marked `disable-model-invocation`. The agent cannot invoke it autonomously.
When Wayfinder is needed, prepare a handoff following [sdd-coordination.md](sdd-coordination.md) (“Wayfinder” section)
and ask the user to run `/wayfinder` (Claude Code) or `$wayfinder` (Codex). Never reproduce its procedure inside Spydell.
The agent invokes `spydell-grilling`, `spydell-interviewer`, `research`, `spydell-glossary`, `prototype`, `tdd`, `diagnosing-bugs` and `spydell-verify` directly.

Working with a package requires the OpenSpec CLI with the selected schema and the Spydell utility. For implementation, bring in expertise in the technology and project rules. Generated OpenSpec skills are optional. Honor a direct request for a specific built-in skill. If unavailable, identify the gap and disclose any proposed substitution.

Bring in the critic on explicit request. For analysis and editing, choose the relevant section of the [library](methods/index.md).

If a mandatory capability is missing, use an available `skill-installer`, plugin manager or the environment's official installation method. Keep the missing skill's behavior out of Spydell. Before a dependent phase, tell the user what is missing and why it matters. Continue only the parts that can proceed without that dependency.

The installed CLI generates OpenSpec skills in the project (`openspec init --tools …`) or once at user level (INSTALL.md, section 4). If the skills are already visible globally and the project has no local copies, create the root with `openspec init --tools none`. Project copies would override the shared versions and diverge from them. The `spydell` schema likewise lives at project or user level. `openspec schema which spydell` shows the source. After initialization, check that the CLI sees the planning root and available change schemas. Follow local OpenSpec instructions even if you remember a different procedure from another version.

When the user explicitly requests built-in OpenSpec mode, distinguish these actions.

- `openspec-new-change` creates a change and stops before adding content.
- `openspec-propose` or `openspec-ff-change` produces the complete apply-ready package after passing decision gates.
- `openspec-continue-change` creates the next allowed schema artifact.
- `openspec-update-change` updates existing planning artifacts consistently without editing code.
- `openspec-apply-change` implements tasks with the relevant implementation skill.
- `openspec-verify-change` checks the implementation against change artifacts.
- `openspec-sync-specs` and `openspec-archive-change` synchronize normative specs and complete the lifecycle after verification.

## Process at a glance

[Choose an action](../SKILL.md) → [check boundaries and eligibility](entry.md) → [profiles](profiles.md). Stop at the requested outcome.

## Example requests

- “Spydell, turn the idea into a concept without a technical design. Then we'll discuss open points.”
- “Spydell roadmap, break the agreed requirements down into epics, waves and dependencies.”
- “Spydell spec review, check readiness for the next wave against implementation, review and QA from the previous one.”
- “Spydell, work autonomously through the end of wave 2. Cover specs and design only, commit to the branch and report after each wave.”

## Where artifacts are created

For the location of the `.spydell` artifact set, see [artifacts.md](artifacts.md), “Location”.

## Model classes by environment

For classes, effort and model discovery, see [orchestration.md](orchestration.md). The project's `models.md` determines the models to use.
The table gives examples for two environments as of November 2026. Use discovery for other environments and models.

| Environment | Strong | Medium | Light | Setting the class | Setting effort |
| --- | --- | --- | --- | --- | --- |
| Claude Code | Opus | Sonnet | Haiku | Subagent model or `claude -p --model`, separate worktree for isolation | `claude -p --effort <low…max>` or the session effort setting. For a linked Desktop session, set it at startup |
| Codex | Top model in the configuration | Same model at lower effort or a smaller model | Smaller model | `-m <model>`. For subagents, use the `multi_agent` feature (`codex features list`) | `-c model_reasoning_effort=<level>` |

When the environment lacks subagents, use dependent sessions for parallel work. Set class and effort when launching them.

## Starting sessions

For session types and selection, see [orchestration.md](orchestration.md). The following table lists options for each environment
in order of preference from left to right.

| Environment | Subagent | Dependent session | Fallback |
| --- | --- | --- | --- |
| Claude Desktop | Claude Code subagent | An app session linked to the current session returns its result to the lead | Background `claude -p` |
| Claude Code in a terminal | Claude Code subagent | Background `claude -p` | — |
| Codex | `multi_agent` feature | `codex exec` | — |

For the client and model, follow [worker selection](orchestration.md#choosing-workers). For review rules, see [external assessment](verification.md#external-assessment). The examples below cover specific clients.
For code review from Claude, use `codex exec -s read-only -C <repository> -o <report file> "<review assignment>"`.
`codex exec review` lacks `-s` and `-o`, and `--uncommitted` cannot be combined with a custom assignment. Use it only for reviews
without instructions.

- `CLAUDE_CODE_TMPDIR=<private directory> claude -p "<brief>" --model <model> --output-format json
  --permission-mode acceptEdits --allowedTools "<commands>" --disallowedTools "Bash(git push:*)" --max-budget-usd 0.01`.
  Use a separate `CLAUDE_CODE_TMPDIR` to keep a nested launch away from the parent session's temporary files. Read the result from
  `is_error` in JSON. Exit code 0 is possible even on error. Check `permission_denials` for permission denials and
  `total_cost_usd` for cost. Compare the [initial limit](../../../docs/review.md#initial-limit) with owner permission.
  If the limit cannot cover even startup, stop and give the reason. Pass each of `--allowedTools` and `--disallowedTools` as one
  quoted string.
- `codex exec -m <model> -s workspace-write -C <worktree> -o <reply file> "<brief>" < /dev/null`. Define the response format with
  `--output-schema <JSON Schema file>`. Without `< /dev/null`, a background launch hangs because `codex exec`
  reads open stdin as an extension of the brief.
- Write the launch command without substitutions `$(...)` or shell operators (`;`, `&`, `|`, `>`, `<`). `check.py run` rejects
  such commands. Keep flags in contract order. Repeated flags such as Codex `-c` apply in sequence.
  In the contract and `models.md`, represent the brief as `<brief>` and put it immediately after the brief or model option (`-p`, `--model`,
  or `-o` for Codex) or before all flags. After another flag, it will be parsed as part of that flag's values and `check.py run`
  will reject the command. For CLIs other than `claude` and `codex`, `check.py run` uses the “environment and launch” column
  of `models.md` for discovery. Only `--model`/`-m`, `--effort` and the brief may vary. For package runners (`npx`, `uvx`,
  `pipx`), the package counts as the tool. Substituting it violates the contract.
  In `codex exec`, `-p` selects a settings profile and is checked against the contract. In `claude`, `-p` supplies the brief.
- A linked Claude Desktop session receives a permission mode at startup no higher than the lead's. Log its launch
  as code using `start_session permission_mode=<mode>`.
- Headless session permissions come from the run contract ([autonomy.md](autonomy.md)). Bypass checks
  (`bypassPermissions`, `--dangerously-skip-permissions`, `--dangerously-bypass-approvals-and-sandbox`) only
  in an external sandbox.
- When a turn starts with the result of another session, Claude Desktop opens a session only for steps the owner explicitly
  asked to run in separate sessions. After many consecutive turns of this kind, results wait for an owner turn. A trial on 2026-11-01
  completed three such turns in a row. The limit is unknown. The run contract therefore names waves as separate sessions.
  If the app refuses or results await the owner, use the fallback for the same wave with the same brief.

## Special routing cases

- An agreed change contract already exists. Skip discovery, check readiness and proceed directly to OpenSpec.
- Implementation reveals a new choice. Pause apply → obtain a human decision (spydell-grilling or active Wayfinder) → update through Spydell/OpenSpec → resume apply.

## Avoiding duplication

- Keep decisions already in Wayfinder there without parallel Spydell decision files.
- Keep research and full rationale out of OpenSpec scenarios.
- Keep OpenSpec tasks distinct from Wayfinder decision tickets.
- OpenSpec validation cannot replace critique, code review, tests or assessment of real usefulness.
- Keep specialist implementation and QA skills responsible for their work. The Spydell lead coordinates them within the assignment.
- Keep the decision in the map. Use an ADR only for the rationale with a link to the decision code.
- List `research` skill files in the artifact set's `research.md`. Keep no separate research register.
- Treat Matt's `to-spec` and `to-tickets` output for a Spydell slice only as a linked source. The slice specification consists of the OpenSpec proposal
  and specs. Keep tasks in `tasks.md`.
