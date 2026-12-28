---
name: spydell-retro
description: >-
  Review a session, wave or several projects to improve skills and process. Trace owner corrections,
  repeated questions, rework, disproved findings and incorrect instructions to a preventive check.
---

# Spydell Retro

Improve the process using evidence from completed work. Turn a lesson into a change that prevents recurrence. A note alone is insufficient.
Work within the Spydell family using its [routes](../spydell/SKILL.md), [wave acceptance](../spydell/references/wave-review.md) and [map](../spydell/references/artifacts.md).

## When to run

Watch for these signals.

- The owner corrected the agent or reversed its decision.
- A review finding or research conclusion was refuted.
- A command, flag, path or claim given to a person proved wrong.
- Rework occurred through back-and-forth edits, another round for the same class of findings or work on an outdated baseline.
- The owner repeated a question or request because the answer failed to reach them.
- Misunderstood terminology, tone or presentation obscured the meaning or forced repetition.
- The agent overlooked an existing script, standard, skill or decision.
- A task escalated to higher effort or model class, or an autonomous run stopped.

Run a retrospective on request or at the lessons step of wave acceptance. At the end of any other route, the lead must identify a signal from this list and its evidence before invoking the skill. A reviewer returns the event, impact and evidence within the assignment. Handle each event once.

After every code review, spec review, QA review and retrospective, record candidates for Spydell skill improvements when a finding points to an unclear instruction, missing check or unnecessary step in Spydell itself. Add one line to the cumulative file. This alone does not constitute a retrospective. Select candidates and file issues only after the wave as described under “Spydell skills”.

**No signal.** Distinguish an existing defect from an error the agent made. A new request, an intentional scope change or thanks from the owner alone provides no evidence of a process problem. Follow the [lead's stopping rules](../spydell/SKILL.md#when-to-stop-and-what-to-return).

## Reviewer and inputs

For a release retrospective, use the publication time and the requested end time. Filter events inside resumed and archived sessions. Count delegated work separately and discard inherited copies. Distinguish evidence of skill use, a mention, and a matching request. Check the actual handoff and result before inferring a missed route.

When available, a separate agent without the author's context leads the retrospective. Read the conversation or its summary and the results, including the diff, review and QA reports, `map.md` and `run-log.md`. Claude Code conversations live in `~/.claude/projects/<project>/*.jsonl` and Codex sessions in `~/.codex/sessions/`. If no separate agent is available, conduct the retrospective yourself and disclose that in the summary.

The retrospective reads and proposes. Apply changes after owner approval. Without approval, the only permitted writes are entries in the map's review requirements section and candidate rows in `spydell-lessons.md`.

## Lesson

Compare the signal with the owner's decision and previous check. Take a failure example and a similar valid case. If the new fact falls within an agreed constraint, cite the basis and keep the defect closed.

For a missed defect, trace the attempt through the fix, retest and affected regression checks using the [QA report](../spydell-qa/SKILL.md#report-and-defects). Identify where the check missed the error. For an [exploratory finding](../spydell-qa/SKILL.md#exploration), compare the proposed example with existing checks. Show which check detects the failure before the fix and passes afterward. Without confirmation, propose a next step and responsible person to the owner. Keep the card accessible after automation.

For each lesson, record

- the moment it occurred, with a quote, step or file
- what happened and what it cost
- the category (agent pointers, automated checks, code standards, tool efficiency, excess work or information access)
- the recipient from the section below and the proposed change with its location.

Apply presentation corrections in the current conversation. Distinguish process errors from personal preferences. Handle preferences according to the [interviewer rules](../spydell-interviewer/SKILL.md#before-the-next-turn).

Skip trivial one-offs. Make a lesson a rule when it recurs or costs enough even once, such as a wrong command given to a person, lost data or work, a wave rework or a decision on an outdated baseline.

Prefer an enforceable mechanism such as a test, `check.py` check, linter, schema instruction, AGENTS.md rule or `CONSTRAINTS.md`.
Use prose only if no mechanism is available. Replace prior wording rather than appending. Once a mechanism implements the lesson, keep a link to it. If the failure recurs, strengthen the mechanism.

Calibrate model classes using the run log. A model that consistently passes its class gates on the first attempt may cover work one class lower in `models.md`. Downgrade its class if it often needs escalation. Propose changes to `models.md` to the owner like other project lessons.

## Recipients

1. **Project.** Record the finding class in the map's review requirements section under “always check” or “do not raise again”. For a recurring class, add a mechanism in the project repository and link it from the map. Route design lessons to the UX framework and the Do's and Don'ts in `DESIGN.md` ([ux-design.md](../spydell/references/ux-design.md)). Without a map (code and spec routes), use an AGENTS.md rule or test for a recurring lesson. Otherwise include a line in the summary.
2. **Spydell skills.** Include only improvements to the skills' own wording, routes, checks and templates.
   Leave the installed plugin directory untouched. Accumulate lessons for possible GitHub issues in the Spydell repository (`sv-kozlov/spydell`) after a wave, following “Spydell skills” below. Keep tasks, defects and lessons from the working project with the project. Make skill edits later when working on Spydell itself under its AGENTS.md.
3. **Dependencies** (Matt's skills, OpenSpec and other plugins). Leave their files unchanged. Reflect the lesson in Spydell's instructions on invocation and inputs, or prepare a note for the author.
4. **New project skill.** Follow the section below.

## Spydell skills

Submit sparingly. Accumulate material and review it before opening issues.

**Collection.** Use one `spydell-lessons.md` per project in the `.spydell` artifact root ([artifacts.md](../spydell/references/artifacts.md)). Create it with the first candidate.
Each candidate row contains date | generalized incident without project names or data | project location (path or step for local use only) | proposed skill change | recurrence dates | status (candidate, submitted with link, rejected with reason). Add recurrence dates to the existing row.

**Self-review after the wave.** During the lessons step of acceptance, review accumulated entries.

- Merge equivalent candidates.
- Keep recurring cases and costly one-offs.
- Reject isolated, obsolete or already resolved cases, including those covered by the installed version or existing open Spydell issues. Record status and reason.
- Rephrase the remaining lessons so they make sense without project context.

Submit nothing if no candidates qualify. On routes without waves, collect candidates until the next wave or until the owner requests submission.

**Issues.**

- File one issue per lesson. Summarize the failure and proposed change in one sentence in the title. In the body give the generalized incident, cost, recurrence count, category, proposed fix and skill location, and how to verify prevention. Use the `retro` label if available.
- The Spydell repository serves all of the owner's projects. Exclude client names, paths, project data, code and conversations. Keep the project location column local.
- Search first using `gh issue list --repo sv-kozlov/spydell --state all --search "<keywords>"`. For an open match, add the new case as a comment instead of duplicating the issue. For recurrence after closure, reference the closed issue.
- Creating an issue publishes externally. Always tell the owner you intend to submit to `sv-kozlov/spydell`, show each full title and body, and run `gh issue create --repo sv-kozlov/spydell` only after explicit approval of this batch. Apply owner edits and show the revised text again. Approval of earlier issues never carries over.
- If `gh` is unavailable or unauthenticated, keep issue drafts in `spydell-lessons.md` and give the owner the creation command. Include links to created issues in each row's status and in the summary.

## New project skills

Propose a new project skill to the owner when it serves a clear purpose.

- A project procedure recurs or will recur and involves nontrivial steps, such as preparing an environment, releasing, setting up test data, running an emulator or device, migrating or checking an integration.
- Agents repeatedly rediscover locations, commands or constraints that a single AGENTS.md line cannot capture.
- A role such as analyst, designer, developer or QA has project-specific steps missing from shared skills.
- A check can become a tool agents will use.

Skip the proposal if an AGENTS.md line, test or script suffices, an enabled shared skill covers the need or the need was a one-off. Each proposal requires an owner decision with a code on the map if maintained.

Include in the proposal

- a name following project conventions and one sentence describing the purpose and invocation condition
- moments in the session that exposed the need
- the procedure, result check and prohibitions
- one location following project conventions, such as `.agents/skills/` in the component repository. In a multi-repository workspace, place the skill with the component that owns it
- an AGENTS.md line pointing to the skill.

After approval, write the skill using `writing-for-agents`. Reference shared skills instead of copying them. At the next retrospective, propose removing unused or obsolete project skills.

## Summary

Report up to seven lessons grouped by recipient. Include the proposal for each, what has already changed with approval, the number of Spydell candidates added and what awaits the owner. After a wave, add self-review results and links to created issues.
For more than three lessons, save a lasting report in the `.spydell` set (`retro/<date>.md`) or the change directory. Otherwise the turn summary is enough. [Edit](../spydell/references/methods/index.md) the owner-facing text for clarity. End with a final “Unverified: …” line in the user’s language.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
