# Spydell

**English** · [Русский](README.ru.md)

<img src="assets/spydell.svg" width="80" height="80" align="right" alt="">

**Spydell combines agent skills with a local CLI for teams building software with AI.**

Spydell links requirements to tasks, code and test results. Open a new chat a month later and you can still find out why a feature exists, what the team decided and how they tested it.

[How it works](#how-it-works) · [Example](#what-happens-when-you-retry-a-save) · [Quick start](#quick-start) · [Skills](#specialists) · [Documentation](#project-guide)

## How it works

Start with an idea, a finished spec or a bug in an existing project.
An agent using [`spydell`](skills/spydell/SKILL.md) checks the code and project documents first.
When the team needs to make a choice, the agent explains the trade-offs and asks which option fits.

```mermaid
flowchart LR
    B([Goal and criteria])
    B --> C[Code and tests]
    C --> D{Verify}
    D -->|Pass| E([Acceptance])
    D -->|Bug| C
    D -->|Needs clarification| B
    style B fill:#5140c8,color:#fff,stroke:#9589ff
    style E fill:#87efe0,color:#102f3c,stroke:#26b8ab
```

| Team question | What Spydell does | What the team gets |
| --- | --- | --- |
| What did we agree on? | Checks [interview notes](skills/spydell/references/dialogue.md#draft-signals) against what people said. Separates decisions from assumptions | A map of decisions and open questions |
| How can we tell if it works? | Walks through normal use, failures and recovery. Checks requirements against the architecture | A spec with examples and a test plan |
| What can we do in parallel? | Checks dependencies and flags tasks that share files or resources | A work queue with completion criteria |
| What's ready in this build? | Compares code changes, review findings and test results with the requirements | An acceptance report listing defects and gaps in coverage |

## What happens when you retry a save?

> Someone clicks **Save**. The server stores the text, but the reply never arrives.
> What happens when they click **Retry**?

The team agrees on one observable outcome. **The list must contain exactly one entry with the original text.**

1. The developer writes a test that reproduces the bug, then fixes the code (TDD). An integration test counts the stored records.
2. An end-to-end test (E2E) simulates the missing reply and retries the save.
3. A QA engineer follows the [test case](tests/fixtures/testing/case.yaml) in a browser on the integrated build. After retrying, they open the list, count the entries and check the text.

What if the E2E test passed, but the browser check stopped at the “Saved” message?
The [sample project](tests/fixtures/testing) requires two independent checks. Here's how `spydell test status` reports the difference.

| Result on the integrated build | Checks passed | Scenario verified? |
| --- | :---: | --- |
| E2E passed. The browser check skipped reopening the entry | 1 of 2 | No, a step in `Q01` is still open |
| E2E passed. The browser check confirmed both the count and the text | 2 of 2 | Yes |

Spydell generates a [QA checklist and an agent assignment](docs/testing-render.md) from the same YAML file.
Each step says what to do and what to look for. Try the [sample app](tests/direct/README.md) by hand or run the scenario with Playwright.

## Quick start

You'll need access to `sv-kozlov/spydell`. Choose your client below.
The linked setup guides and most project references are in Russian.

<details>
<summary><strong>Codex</strong></summary>

```sh
codex plugin marketplace add sv-kozlov/spydell
codex plugin add spydell@spydell
codex plugin add spydell-plan-hook@spydell
```

For the planning hint, approve `spydell-plan-hook@spydell` once in `/hooks`. The hook shares the Spydell icon and has its own version, so updating the main plugin leaves that approval in place.

The plugin connects the MCP server. Make sure `python3` and `uv` are on your PATH. [Codex setup](INSTALL.md#codex)

</details>

<details>
<summary><strong>Claude Code</strong></summary>

```sh
claude plugin marketplace add sv-kozlov/spydell
claude plugin install spydell@spydell
```

[Claude Code setup](INSTALL.md#claude-code)

</details>

For [other agents](INSTALL.md#other-agents), install the skills separately.
To work with specs, install the [OpenSpec CLI](INSTALL.md#3-openspec-cli) and [configure the Spydell schemas](INSTALL.md#connect-spydell-to-a-project).
Give the agent access to Spydell through MCP or the [command line](INSTALL.md#spydell-cli).
The [PATH launcher](INSTALL.md#spydell-in-path) keeps the command line in sync with the installed Codex plugin.

Open a new session in your project and try one of these prompts.

> **Starting with an idea?** Spydell, we want drafts to survive a lost connection. What do we need to decide before we start coding?

> **Already have code?** Spydell, where do we store drafts today? What happens on retry? Just investigate for now.

> **Ready to test?** Spydell, which scenarios have we verified on this build? What still needs a browser check?

## Working as a team

### How do we pick up where we left off?

The [project map](docs/reader.md#project-initialization) records the goal. The initiative map (`map.md`) tracks decisions, open questions and the next step.
Each change has its own specs and tasks in `openspec/changes/`.
In an [existing project](skills/spydell/references/existing-project.md), the agent links to documents where they already live.

Spydell [prepares an assignment](docs/reader.md#task-assignment) with the task criteria, relevant code excerpts and instructions.
A new agent can start without reading the whole conversation.

For [worker selection](docs/reader.md#selecting-executors), `spydell init` offers the current model first for review and task execution. Run `spydell init --inspect` to see detected agents, models, providers and permissions without changing the project. To check one account without running a model, add `--check-provider openrouter` or `--check-provider opencode-go`.

The lead follows the [stopping rules](skills/spydell/SKILL.md#when-to-stop-and-what-to-return) and treats a [process review](skills/spydell-retro/SKILL.md#when-to-run) as a separate assignment.

The [interview progress update](skills/spydell-grilling/SKILL.md#progress-by-goal) tracks what remains to reach the goal. The team uses a [shared example](skills/spydell/references/test-strategy.md#shared-example) across components and [checks the deployed build](skills/spydell-qa/SKILL.md#shared-environment) during acceptance. Of the [test output](skills/spydell-qa/SKILL.md#test-output), only the report goes into Git. `spydell init` configures Git to ignore `docs/qa/evidence/`.

The [CLI and MCP workflow operations](docs/workflow.md) compare changes, audit layouts and journey recovery, preview related edits, and record a verified task with its evidence.

### How much can we delegate?

Ask for a plan alone or for implementation with tests and an [independent review](skills/spydell/references/wave-review.md).
The author and reviewer use the same [implementation checks](skills/spydell/references/engineering.md#implementation-checks) from design through acceptance.
Spydell tracks [approval of a plan revision](skills/spydell-spec-review/SKILL.md#bind-the-verdict-to-the-revision) separately from acceptance of a specific build.
If the plan adds a new QA case, an earlier report leaves that case open.
For [autonomous work](skills/spydell/references/autonomy.md), agree on scope and stopping conditions first.
External or irreversible actions require explicit permission in the session that performs them.

### What runs without a model?

The local CLI reads project documents, checks dependencies, runs [approved test suites](docs/testing-permission.md) and imports CI results.
The 17 skills guide the agent through the work. [Four MCP tools](docs/reader.md#mcp) cover the workflow. Use `ask` to search or find commands for a step, `execute` for one operation, `show_interview` for visual questions and `test_run` for approved test suites. The [interviewer](skills/spydell-interviewer/references/card.md) uses the client's native questions by default. The Spydell card displays one question at a time. Questions and options can include PNG or JPEG images, line charts, bar charts or diagrams. Click an option or its visual, press the corresponding number key, or type your own answer. Review the answers before sending. Each project starts read-only. The owner can approve [full access](docs/mcp-access.md) once in chat or via the CLI. It applies to all sessions of that project until revoked. Use `spydell mcp-access mode full` in the project directory to grant access and `spydell mcp-access mode read_only` to revoke it. The `summary` operation checks the same build and verification skill as `verify` before reporting readiness. When dependencies block a task, `readiness` names the first prerequisite. The project uses Codex for MCP acceptance checks.

The [MCP catalog](docs/reader.md#mcp) accepts a goal in Russian or English. Pass the OpenSpec change name in `change` to see it in the example. For [creating related records together](docs/reader.md#bundle-preflight), see `bundle.create`.

| Command from the project root | Result |
| --- | --- |
| `spydell check next` | The [next task](docs/reader.md#project-queue) or a draft queue if priorities are still open |
| `spydell migrate` | [Preview English field names](docs/reader.md#service-field-migration) in active plans and maps. Use `--apply` to write the changes. Recheck earlier reviews for any updated plans |
| `spydell dashboard` or MCP `dashboard.open` | Open the [live dashboard](docs/reader.md#live-dashboard) in a browser. MCP requires [local permission](docs/mcp-access.md) |
| `spydell diff --base origin/main` | [Review changes and affected checks](docs/reader.md#semantic-diff) from the merge base to the working tree |
| `spydell knowledge --change retry-save --markdown` | Derive a report from Git documents without launching OpenSpec |
| `spydell history list --change retry-save` | [Review significant events](docs/reader.md#history). Add `--navigate` for optional commit links. Saving an event through MCP requires permission for `history.record` |
| `spydell history merge --right feature` | Check two committed histories for competing replacements and ID conflicts |
| `spydell check matrix --change retry-save --decision R1_Q2` | [Find affected tasks and checks](docs/reader.md#matrix-impact) |
| `spydell check action --change retry-save --action update --include-matrix` | Read change status and matrix issues together |
| `spydell experience benchmark --change retry-save --question "What covers task 1.1?"` | Preview a [paired comparison](docs/experience.md#effectiveness-on-your-own-tasks). Preview with `--model MODEL` and repeat with `--expected HASH --run` |
| `spydell check matrix --change retry-save --markdown` | Links scenarios to tasks, tests and QA cases |
| `spydell check matrix --change retry-save --compare-matrix before.json` | [Compare coverage links](docs/reader.md#matrix-comparison) with a previous export |
| `spydell doctor --bundle` | [Check shared history and batch limits](docs/reader.md#bundle-preflight) before preparing linked resources |
| `spydell test plan --change retry-save` | The [test plan](docs/testing.md) without running tests |
| `spydell test status --change retry-save --build build-18` | A [build summary](docs/testing-report.md) with results and outstanding checks |
| `spydell check action --action verify --change retry-save --build build-18` | Checks the plan and reports missing or failed evidence for that build separately |

Replace `retry-save` with your OpenSpec change name and `build-18` with your build ID.

[Q80](docs/.spydell/agent-workflow/compact-mcp-interface/measurement.md#q80-luna) compares token use across two MCP versions on eight tasks. Use `experience benchmark` to compare your own tasks with and without Spydell.

## Specialists

The lead agent selects skills for each task. You can also call any skill directly.

<details>
<summary>All 12 specialists</summary>

| Task | Skill |
| --- | --- |
| Resolve a product decision using real examples | [`spydell-grilling`](skills/spydell-grilling/SKILL.md) |
| Adapt an interview to the participant and confirm what they meant | [`spydell-interviewer`](skills/spydell-interviewer/SKILL.md) |
| Define domain terms for the product and code. See the [Spydell glossary](GLOSSARY.md) | [`spydell-glossary`](skills/spydell-glossary/SKILL.md) |
| Stress-test a proposal on explicit request | [`spydell-critic`](skills/spydell-critic/SKILL.md) |
| Plan delivery stages and dependencies | [`spydell-roadmap`](skills/spydell-roadmap/SKILL.md) |
| Map the architecture from source and check module dependencies | [`spydell-architecture`](skills/spydell-architecture/SKILL.md) |
| Check that requirements, design decisions and tasks agree | [`spydell-spec-review`](skills/spydell-spec-review/SKILL.md) |
| Design screens and component states | [`spydell-ui-design`](skills/spydell-ui-design/SKILL.md) |
| Create a Pencil mockup and link it to the design system | [`spydell-pencil`](skills/spydell-pencil/SKILL.md) |
| Compare screens and transitions with the approved design and user journey | [`spydell-ui-review`](skills/spydell-ui-review/SKILL.md) |
| Prepare scenarios and an [API collection](skills/spydell-qa/references/api.md), then test the build | [`spydell-qa`](skills/spydell-qa/SKILL.md) |
| Trace corrections and rework across sessions to improvements in skills and process | [`spydell-retro`](skills/spydell-retro/SKILL.md) |

</details>

## Project guide

Use English anchors for section links. Earlier Russian links still resolve.

| Area | Resources |
| --- | --- |
| Core skills | Lead [`spydell`](skills/spydell/SKILL.md) · Specifications [`spydell-spec`](skills/spydell-spec/SKILL.md) · Planning [`spydell-plan`](skills/spydell-plan/SKILL.md) · Implementation [`spydell-implement`](skills/spydell-implement/SKILL.md) · Acceptance [`spydell-verify`](skills/spydell-verify/SKILL.md) |
| OpenSpec schemas and templates | [Project setup](docs/spydell-openspec-setup.md) · [Schemas](openspec/schemas) · [Installer](install.py) |
| CLI and plugins | [CLI and MCP](docs/reader.md) · [Codex](.codex-plugin/plugin.json) · [Claude Code](.claude-plugin/plugin.json) |
| Development and testing | [Engineering guide](skills/spydell/references/engineering.md) · [Test selection](skills/spydell/references/test-strategy.md) · [External review](docs/review.md) · [Learning from past work](docs/experience.md) · [Agent workflow study](docs/.spydell/agent-workflow/agent-ergonomics.md) |
| Retrospectives | [Lessons and proposed improvements](docs/.spydell/spydell-lessons.md) |
| User journeys | [CJM guide](skills/spydell/references/journeys.md) · [Journey template](skills/spydell/assets/journey-template.md) · Ask for “CJM template” in the guide search |
| Methods and credits | [Practical methods](skills/spydell/references/methods/index.md) · [Matt Pocock's skills](https://github.com/mattpocock/skills) · [Credits and licenses](NOTICE.md) |
