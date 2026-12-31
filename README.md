# Spydell

**English** · [Русский](README.ru.md)

<img src="assets/spydell.svg" width="80" height="80" align="right" alt="">

**Spydell helps teams and AI agents agree on how a product should work and verify that behavior on a specific build.**

> An **initiative** brings together the work needed to reach one project goal. The team defines the outcome it wants and how to verify it.

Spydell links the team's decisions to requirements, mockups, tasks and checks. When a requirement changes, you can find the affected screens and tests. Before release, you can see what the team verified on this build and where gaps remain.

[Waves](#planning-a-wave) · [Architecture](#architecture) · [OpenSpec](#how-openspec-fits-in) · [Journeys and design](#user-journeys-and-design) · [Development](#development) · [Multiple repositories](#parallel-development-across-repositories) · [Wave acceptance](#wave-acceptance) · [Quick start](#quick-start) · [Project guide](#project-guide) · [Glossary](GLOSSARY.md)

## How it works

Suppose you're building a notes app. An author clicks "Save", loses their connection and has no way to tell whether the app kept their text. Sometimes a second save creates a duplicate.

The lead agent uses the [`spydell` skill](skills/spydell/SKILL.md) to read the code and project documents. It shows you what it found and asks you to confirm the expected outcome. Here, the author should be able to open the draft offline, retry the save and see one entry with the original text.

```mermaid
flowchart TB
    I["Idea · Prevent draft loss"] --> G["Initiative · Agree on the goal and acceptance criteria"]
    G --> A["Epic A · Offline access"]
    G --> B["Epic B · Sync"]
    subgraph W["Wave 1"]
        L["Slice A1 · Open a local copy"]
        R["Slice B1 · Retry a save without duplicates"]
    end
    A --> L
    B --> R
    L --> E["Editor repository<br/>Specs and tasks"]
    R --> E
    R --> S["Server repository<br/>Specs and tasks"]
    E -->|Implementation| C["Integrated build"]
    S -->|Implementation| C
    C --> V["Wave acceptance · Verify the entire journey"]
    style I fill:#5140c8,color:#fff,stroke:#9589ff
    style V fill:#d1f6ef,color:#102f3c,stroke:#26b8ab
```

### Planning a wave

On the [roadmap](skills/spydell-roadmap/SKILL.md), an **epic** describes what users will be able to do. A **slice** is a part of that epic the team can verify end to end.

For example, the team can introduce sync in stages. At first, the author clicks "Retry". Later, the editor will send the draft automatically when the connection returns. These are two slices of the same epic.

> A **wave** defines which slices the team accepts and closes together. Work on those slices can proceed in parallel across repositories.

For the first wave, the team takes one slice from each epic. Authors can open a local copy (`A1`) and retry a save without creating duplicates (`B1`). The team leaves automatic sync for the second wave. That way, the first wave can close while work on the sync epic continues.

### Parallel development across repositories

Follow slice `B1` in the diagram. Two arrows leave it because the outcome depends on both the editor and the server.

The team creates an OpenSpec change package in each repository. The packages share a slice ID. Each spec describes how its component should behave. The team then assigns **tasks**, pieces of work that someone can complete and verify separately.

| Repository | Task for slice `B1` |
| --- | --- |
| Editor | Let authors retry a save without losing the text they entered |
| Server | Recognize a retry and return the existing entry |

Even after both tasks pass their checks, the team still needs to verify the slice. Did the author get exactly one entry with the original text? For [wave acceptance](#wave-acceptance), the team combines changes from both repositories and follows the entire journey, starting with opening the local copy.

### Picking up where you left off

The lead agent records decisions, open questions and the next step in the [initiative map](skills/spydell/references/artifacts.md) (`map.md`). The project map links to each initiative. In this example, the lead agent keeps both maps and the roadmap in one repository. The other repository links to them. In a new chat, you can pick up from the last decision.

You set the [scope of the assignment](skills/spydell/references/entry.md). If you already have a spec, start there. You can ask the agent to focus on exploring an idea, preparing mockups or verifying an existing build.

[Working across repositories](skills/spydell/references/multi-repo.md)

## Architecture

Spydell includes 17 skills (5 core and 12 specialized), two OpenSpec schemas and a local utility.

> A **skill** is a set of instructions for an agent. One agent can use several skills, for example to design a screen and prepare checks for it.

```mermaid
flowchart TB
    H["Team"] -->|CLI| U["Local Spydell utility"]
    A["Agent with Spydell skills"] -->|MCP| U
    A -->|"Code and tests"| G["Git repositories"]
    U -->|"Maps and reports"| G
    U -->|"Status and instructions"| O["OpenSpec"]
    O -->|"Change packages"| G
    style U fill:#5140c8,color:#fff,stroke:#9589ff
```

- **People** set the goal, make product decisions and choose what to delegate.
- **The lead agent** selects [specialized skills](#specialized-skills) for the task. An independent review requires a separate reviewer.
- **CLI and MCP** provide access to the same utility. You can run commands in a terminal. An agent can use the local server via the Model Context Protocol (MCP).
- **Git** keeps document revisions alongside the code. In an [existing project](skills/spydell/references/existing-project.md), the agent leaves documents in place and links to them from the initiative map.

[How Spydell prepares assignments and writes documents](docs/architecture/spydell/README.md)

## How OpenSpec fits in

OpenSpec helps teams manage specifications in Git. The current product specs live in `openspec/specs/`. The team describes proposed changes separately under `openspec/changes/<name>/`.

> An OpenSpec **change package** collects the documents for one proposed change. An initiative can span several packages.

An OpenSpec schema defines which documents belong in a package and how they depend on each other. OpenSpec shows which documents exist and what the team can prepare next. Spydell checks the links between them. For example, it can flag a scenario with no matching check in the plan.

| Goal | Schema | Outcome |
| --- | --- | --- |
| Agree on the interface before implementation | [`spydell-design`](openspec/schemas/spydell-design/schema.yaml) | A designer approves the mockups. Developers receive a link to the approved revision |
| Change product behavior | [`spydell`](openspec/schemas/spydell/schema.yaml) | The team tests the implementation on a specific build and reports its findings to the owner |

Several development packages can share one approved design. The team can also use an existing interface or approve the design once within a development package.

[Choosing the scope of design work](skills/spydell/references/ux-design.md#design-level) · [OpenSpec setup](docs/spydell-openspec-setup.md) · [Short path for local fixes](skills/spydell/SKILL.md)

## User journeys and design

A customer journey map (CJM) describes how someone reaches a goal. An author's journey continues after they click "Save". What do they see if the connection drops? How do they find their draft when they return?

The team maps the [current and intended journeys](skills/spydell/references/journeys.md). For each significant step, it records what people do, what they see and how they recover from errors.

The `cjm-coverage.md` table links journey steps to screens, requirements, scenarios and checks. The "Find my draft" step covers both the list and the editor. To verify that step, the author needs to open the entry and see the original text.

In a design package based on the `spydell-design` schema, the team defines the goal and scope (`proposal.md`) and lists the tasks (`tasks.md`). A designer or UX specialist first approves the flows and wireframes. Then they approve the visual mockups built with the product's design system.

```mermaid
flowchart LR
    J["Journey steps"] --> F["Flows and wireframes"]
    F -->|"Approve flows"| V["Visual mockups"]
    V -->|"Approve mockups"| S["Developer handoff"]
    style S fill:#d1f6ef,color:#102f3c,stroke:#26b8ab
```

Both approvals come from a person. The agent records the dates, updates the interface documentation and links to the approved revisions. The [developer handoff](skills/spydell-ui-design/references/frontend-handoff.md) describes components, states and transitions. For Pencil files, use the [Pencil skill](skills/spydell-pencil/SKILL.md).

Approval of the mockups closes the design work. The package contains no behavior specs or technical design. Archiving it with `--skip-specs` leaves the current product specs intact. The team specifies screen behavior in a development package and tests it in the running product.

## Development

In a development package based on the `spydell` schema, the team defines the goal and scope in `proposal.md`. The specs in `specs/` show which requirements to add, change or remove.

> A **requirement** states a rule for how the product should behave. A **scenario** shows how that rule applies under specific conditions.

For example, retrying a save must never create a duplicate draft. In one scenario, the server saves the text but the reply never reaches the author. The author clicks "Retry", sees a single entry in the list and opens it to find the original text.

```mermaid
flowchart LR
    P["Goal and scope"] --> S["Scenarios"]
    S --> D["Technical design and tasks"]
    S --> Q["QA plan"]
    D --> B["Code, tests and integrated build"]
    B --> V["Acceptance"]
    Q --> V
    style V fill:#d1f6ef,color:#102f3c,stroke:#26b8ab
```

1. **Agree on behavior.** The spec author writes requirements and scenarios and links UI requirements to approved mockups. The developer records technical decisions and contracts between components in `design.md`. Quality assurance (QA) engineers can draft the QA plan in parallel.
2. **Plan the work.** In `tasks.md`, the lead agent records direct dependencies, model class and reasoning effort for each plan item. The agent identifies tasks that can run in parallel and reassesses these choices before work starts. A reviewer checks the documents and [ties the verdict to the plan revision](skills/spydell-spec-review/SKILL.md#bind-the-verdict-to-the-revision).
3. **Implement and test.** The [assignment](docs/reader.md#task-assignment) includes acceptance criteria and relevant project excerpts. The assignee writes tests and code, verifies the result and records evidence for the task.

The [QA plan](skills/spydell/references/test-strategy.md) (`acceptance/qa-plan.md`) describes user actions and expected results. OpenSpec allows implementation to start while the team is still writing it. Before acceptance, the team compares the QA plan with the code changes and adds regression checks.

<a id="acceptance"></a>

## Wave acceptance

> During **wave acceptance**, the team checks each slice and the combined outcome on the same build. The owner reviews the evidence and decides whether to accept the work.

Tests in both repositories can pass even if the editor generates a new key on every retry. The server would then create a second entry. On the integrated build, an integration test checks the API contract. A QA engineer follows the journey from opening the local draft to reading the saved entry back from the server.

The team selects one change package to coordinate wave acceptance. The other packages link to the shared report. The report identifies the commit in each repository, the combination of versions tested and the document revisions. A [coverage matrix](docs/reader.md#matrix-impact) links requirements and scenarios to tasks, tests and QA cases.

The [test plan](docs/testing.md) specifies which checks to run and under what conditions. In v2, the plan lives in `acceptance/testing.yaml`. The utility compares results from the selected build against this plan.

| Stage | What the team checks |
| --- | --- |
| Tests and independent review | The developer runs tests. A separate reviewer assesses code quality and checks the changes against requirements and [architectural decisions](skills/spydell/references/engineering.md#implementation-checks) |
| QA on the [integrated build](skills/spydell-qa/SKILL.md#shared-environment) | A QA engineer follows each scenario to completion, including recovery from errors. The team [compares screens and transitions](skills/spydell-ui-review/SKILL.md) with the mockups, records gaps and explains exclusions |
| Follow-up review | Even if QA passed, the reviewer compares the code with the QA plan and report. After fixes, the team repeats tests, review and affected QA checks. An independent reviewer checks documents for the current and next waves |
| Findings | The lead agent compares the outcome with the wave criteria and records an owner and next step for every open QA case |

### Why a missing step matters

In the [draft example](tests/fixtures/testing), the [test plan](tests/fixtures/testing/plan.yaml) requires two independent checks for the lost reply scenario. Build `build-18` combines editor `w18` with server `a9`. The end-to-end test `test_retry_e2e` passes. The second check, `Q01`, follows [QA case `records.retry`](tests/fixtures/testing/case.yaml).

The [run log](tests/fixtures/testing/run.json) reports `passed` for `Q01`. The log stops at the save confirmation. The final step, `reopen`, has no record of how many entries appeared in the list or what text the author saw.

The evidence supports **one of two checks**. The [summary](docs/testing-status.md) shows that the scenario remains unverified. The wave stays open because this scenario is mandatory. Run the entire QA case again in a single attempt. Spydell keeps observations from different attempts separate.

To see the summary for your project, run `spydell test status`. Replace the sample change name and build ID with your own.

```sh
spydell test status --change retry-save --build build-18
```

### When the wave can close

The [report](docs/testing-report.md#verdict) records review and QA findings separately. The [v2 format](skills/spydell-verify/SKILL.md#v2-acceptance) stores the result in `acceptance/results.json`. Blocking findings and outstanding mandatory checks keep the wave open.

After the owner merges the changes in each repository, the team tests the result again and records the final revisions. Once the combined result passes acceptance, the team closes both slices and the first wave. Work on automatic saving can now begin. The lead agent links the report from `roadmap.md`, updates the wave status in `map.md` and revises the plan for the second wave.

The owner makes a separate decision about release and authorizes [updates to the main specs and archiving](skills/spydell/references/finish.md) separately. Updating the specs alone leaves the change open.

[Full wave acceptance procedure](skills/spydell/references/wave-review.md) · [Verification guide](skills/spydell-verify/SKILL.md) · [Try the example](tests/direct/README.md)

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

The plugin starts the MCP server. The server requires Python 3.12 or later. Make sure `python3` and `uv` are on your `PATH`. [Codex setup](INSTALL.md#codex)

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

If you installed the CLI, run `spydell init --inspect` in the project root. It lists agents, models, providers and permissions without changing the project.

Run `spydell init` to [set up the project](docs/reader.md#project-initialization). It creates missing project and initiative maps and preserves existing ones. When you [choose who does the work](docs/reader.md#selecting-executors), the current model is the first option for both tasks and review.

Open a new chat in the project directory. Try one of these prompts. Substitute your own change name and build ID.

| Goal | What to ask the agent |
| --- | --- |
| Understand an existing product | "Spydell, trace what the code does when the save response never arrives. What do we know and what needs clarification? Leave the files untouched." |
| Design a journey | "Map how authors check that the app saved their draft. Suggest screen states for a lost connection. Stop before drawing mockups." |
| Plan a wave | "The editor and server live in separate repositories. Which slices can we work on in parallel? Show dependencies and suggest acceptance criteria for the first wave." |
| Prepare for development | "Turn the agreed journey into an OpenSpec change. Link scenarios to tasks and checks. Leave the code unchanged for now." |
| Assess a build | "Review the results for the `retry-save` change on `build-18`. Which results can we confirm? Which steps did we miss?" |

## Working as a team

The [interviewer](skills/spydell-interviewer/references/card.md) helps frame questions and checks [conclusions](skills/spydell/references/dialogue.md#draft-signals) against the participants' answers. A [progress update](skills/spydell-grilling/SKILL.md#progress-by-goal) lists the remaining decisions. The team agrees on a [shared example](skills/spydell/references/test-strategy.md#shared-example) across components.

For [autonomous work](skills/spydell/references/autonomy.md), agree on scope and stopping conditions first. External or irreversible actions require explicit permission in the session that performs them. [Stopping rules](skills/spydell/SKILL.md#when-to-stop-and-what-to-return) · [Retrospectives](skills/spydell-retro/SKILL.md#when-to-run)

<details>
<summary>Project access, MCP tools and test output</summary>

MCP access starts in read-only mode. The owner can grant [full access](docs/mcp-access.md) in chat or run `spydell mcp-access mode full` in the project root. Access applies to all sessions for this project on this computer until revoked. Explicit denials still apply. Run `spydell mcp-access mode read_only` to revoke it. [Running tests](docs/testing-permission.md) requires separate permission.

| [MCP tool](docs/reader.md#mcp) | What it does |
| --- | --- |
| `ask` | Finds material and commands for a question in English or Russian. Pass `change` to use your change name in the example |
| `execute` | Runs one [operation](docs/workflow.md). For example, `bundle.create` creates [related records](docs/reader.md#bundle-preflight) together |
| `show_interview` | Displays a question and answer options on a card |
| `test_run` | Runs an approved test suite |

The interviewer uses the client's question controls by default. An interview card displays one question at a time. Questions and options can include PNG or JPEG images, line charts, bar charts or diagrams. Click an option or its visual, or press its number key. You can type your own answer and review your answers before sending.

To check an account without running a model, add `--check-provider openrouter` or `--check-provider opencode-go` to `spydell init --inspect`. The Spydell team uses Codex for MCP acceptance checks.

The utility [prepares QA assignments](docs/testing-render.md) and imports results from CI. The team commits the report and keeps the remaining [test output](skills/spydell-qa/SKILL.md#test-output) local. The `spydell init` command adds `docs/qa/evidence/` to `.gitignore`.

Both `summary` and `verify` check build and verification skill compatibility. If dependencies block a task, `readiness` identifies the first prerequisite.

</details>

<details>
<summary>Project and build commands</summary>

| Command from the project root | Result |
| --- | --- |
| `spydell check next` | The [next step](docs/reader.md#project-queue) or a draft queue if priorities are still open |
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

</details>

## Specialized skills

You can ask the agent to use any of these skills by name.

<details>
<summary>All 12 specialized skills</summary>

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
| Core skills | Initiative management [`spydell`](skills/spydell/SKILL.md) · Specifications [`spydell-spec`](skills/spydell-spec/SKILL.md) · Planning [`spydell-plan`](skills/spydell-plan/SKILL.md) · Implementation [`spydell-implement`](skills/spydell-implement/SKILL.md) · Acceptance [`spydell-verify`](skills/spydell-verify/SKILL.md) |
| OpenSpec schemas and templates | [Project setup](docs/spydell-openspec-setup.md) · [Schemas](openspec/schemas) · [Installer](install.py) |
| CLI and plugins | [CLI and MCP](docs/reader.md) · [Codex](.codex-plugin/plugin.json) · [Claude Code](.claude-plugin/plugin.json) |
| Specialized skills | [Interviews](skills/spydell-interviewer/SKILL.md) · [Interface design](skills/spydell-ui-design/SKILL.md) · [UI review](skills/spydell-ui-review/SKILL.md) · [All 12 skills](#specialized-skills) |
| Development and testing | [Engineering guide](skills/spydell/references/engineering.md) · [Test selection](skills/spydell/references/test-strategy.md) · [External review](docs/review.md) · [Learning from past work](docs/experience.md) · [Agent workflow study](docs/.spydell/agent-workflow/agent-ergonomics.md) |
| Retrospectives | [Lessons and proposed improvements](docs/.spydell/spydell-lessons.md) |
| User journeys | [CJM guide](skills/spydell/references/journeys.md) · [Journey template](skills/spydell/assets/journey-template.md) · Ask for “CJM template” in the guide search |
| Methods and credits | [Practical methods](skills/spydell/references/methods/index.md) · [Matt Pocock's skills](https://github.com/mattpocock/skills) · [Credits and licenses](NOTICE.md) |
