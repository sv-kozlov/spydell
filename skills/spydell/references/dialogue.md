# Dialogue and decisions

For terminology and wording, follow the [specification language guide](language.md).

Use [spydell-grilling](../../spydell-grilling/SKILL.md) to conduct interviews. [spydell-interviewer](../../spydell-interviewer/SKILL.md)
manages the conversation and interprets answers. Both share the same rounds and history.

## Choosing what to ask

Before a costly change, test the [meaning of the owner's words](../../spydell-grilling/SKILL.md#choose-a-clarification) against one concrete outcome. Preserve decisions already clear from the sources.

Check the rules, glossary, code, examples and accepted decisions. Verify facts yourself and label hypotheses. When you need someone's experience, ask about the most recent specific case without suggesting an answer. For a decision, give options that make sense without the chat history, their consequences and a reasoned recommendation. If an experiment is necessary, propose the smallest check with a criterion. Run it only when assigned.

Handle formatting and delegated reversible decisions yourself. At handoff, distinguish owner instructions, agent decisions within delegated authority and hypotheses. Attribute agent choices correctly and seek renewed approval only for a reason. A request to move faster never implies consent to data loss. When there is no material choice, proceed without an interview. Explore unclear wording with [spydell-grilling](../../spydell-grilling/SKILL.md).

## Goal and outcome

When setting a new goal, check its meaning, expected outcome and material constraints with the owner. First examine the assignment, accepted decisions and available sources. Within the assignment, establish the facts and current design yourself and make reversible technical decisions. State your understanding. Ask only about significant unknowns that these sources cannot resolve. Use the [interview](../../spydell-grilling/SKILL.md) for open choices. Skip questions already answered and avoid requiring every field as a formality. Neither tool output nor silence counts as confirmation. Record the answer and source in the active document within the assignment. After sending a question, continue independent work already assigned without waiting for the answer or renewed approval.

Treat the owner's stated goal, outcome, boundaries and scope as givens. Keep those choices settled. When assigned implementation, proceed without asking whether to stop at a plan or start coding. Remove options that conflict with the assignment or current constraints. Add mandatory fields or approvals only for a confirmed need. Ask about a past case only when available evidence cannot reconstruct it and the answer changes the decision. Otherwise check the evidence yourself. If a source is unavailable, mark the state unknown. Avoid claiming work is complete or absent. Pause only conclusions and actions that depend on the missing evidence. Continue independent work.

For constraints across levels, you must follow the [conflict rules](#conflicts).

<a id="понять-проект"></a>

## Understanding the project

When clarifying a goal or material choice, collect only information that affects the next outcome.
Study the assignment, documents and examples first. Use this sequence as a guide and avoid turning it into a questionnaire.

1. **Goal and motivation.** What needs to change, why now and what happens without the change?
   For an idea, establish the desired outcome and keep the current approach for comparison.
2. **Participants and benefits.** Who is the outcome for? Who uses it, commissions it, decides and feels its effects?
   Identify each relevant group's tasks, gains and losses. An owner's statements about others establish the owner's
   view only. If their experience affects the choice, propose checking with them directly.
3. **Conditions.** For each material constraint, identify its source, scope and consequences of violation.
   Distinguish obligations, preferences and assumptions. Account for people's time, budget, expertise, data,
   tools and access available when needed.
4. **Effects and findings.** Compare options against the goal and conditions. For each material side effect,
   identify the affected participant, benefit or harm, magnitude and supporting evidence or uncertainty.
   Handle unexpected observations, overlooked problems, ideas and hypotheses under the
   [interviewer rules](../../spydell-interviewer/SKILL.md#new-goals-and-ideas).
5. **Handoff and follow-up.** In an authorized, current source, link each material decision to its goal,
   participants, conditions and source. Keep unknowns separate. Revisit dependent decisions when conditions change.
   Once results are available, compare expected effects with observations.

Resolve known points from sources. People own their experience and material choices. The agent checks facts directly.
Group independent questions and wait for answers before asking dependent ones. Leave omissions unknown
if they have no bearing on the next decision. A new idea alone does not authorize implementation.

<a id="размер-и-номера"></a>

## Size and numbering

Group ready, independent questions on one topic. Assess how hard it is for the person to answer, even with a single letter. Use `simple` for a straightforward preference, `medium` for comparing consequences or recalling an event, and `complex` for conflicting goals and risk. Wait for the prerequisite decision before entering a dependent branch. For interview presentation, follow the [interviewer rules](../../spydell-interviewer/SKILL.md#how-many-questions-to-present).

Have the tool record the prepared question and links. Call MCP `execute` with `operation=questions`. In `arguments`, put one map in `paths` and the text in `question`. Batch only questions for the current display in `questions`, each as an object with `text` and optional `references`. In `references`, supply `label`, `target` and `type` for typed links. Use the returned `id` and `number`. Never assign a number manually. A “prepared” record confirms neither display nor an answer. Repeating the same command creates no duplicate. Use full codes to distinguish duplicate legacy numbers. If MCP is unavailable, writing is denied or history is incomplete, leave the number unknown and continue independent work.

Accept partial answers in any order. “Yes to the rest” covers only recommendations explicitly shown in the current block. Keep hidden options, unopened tabs, future questions, skipped items and deferred items open. Mark an obsolete question withdrawn with a reason and never reuse its number. Rebuild dependent questions and revisit omissions before dependent work. Preserve the last number, original wording and options or a precise link, gist, answer or reason for deferral, author and affected decisions in the active map or a short handoff. A code in a partial source cannot establish the end of the history. If the last number is unknown, locate the map. If unavailable, request only the missing fragment. Never guess numbers. Independent work and its recording may continue.

<a id="расчёт-блока"></a>

### Calculating blocks

For two or more ready decisions on one topic or a request for a breakdown plan, call MCP `execute`
with `operation=question_plan` and a plan in `arguments.plan`. This calculation makes no writes. Send only decision
attributes and omit interview text. For a breakdown, supply just `groups` and known constraints.

1. Process decisions in order. In `groups`, combine adjacent decisions with identical conditions.
   Specify the number of independent answers `count` and the `difficulty` of each group.
   Check the sum against the decision count, including corrections at the end of the message.
2. Use the first applicable method based on how the person receives the question and what they do.
   Set `presentation` once in `plan` when it applies to the whole series. If it varies, set it
   within each group. For `shared`, use a common `visual_id` for one visual across the series
   and group-level keys for different visuals.
   - Use `voice` when the question is available only as audio. How the person responds does not affect presentation.
   - Use `prototype` to try an action, `animation` to control motion and `comparison` to choose
     among visual alternatives. The number of samples and screens does not affect the choice.
   - Use `shared` for several decisions based on one visual. Reuse its key when returning to it.
     Use `diagram` when each question has its own diagram.
     Use `text` for text without a visual aid.
3. Distinguish a change in conditions from a mandatory message break. Groups with different difficulties
   may share a message. The tool separates different `shared` keys automatically.
   When the person asks for part of the series separately, start the next part with a new
   group with `break_before=true`. Isolating a middle part requires breaks on both sides.
4. Carry over known limits. Use `plan.visible_limit` for screen capacity, `plan.limit` for the preferred
   limit across the series and `limit` within a group for a limit on part of it. Keep both limits,
   even when one is stricter. Never infer screen capacity from the number of decisions.
5. Check the result against the original request. `joined_before` lists groups whose start shares
   a message with the end of the previous group. `ignored_visual_id` lists groups whose key
   has no effect for the chosen presentation. Indexes start at one and empty lists are omitted.
   Allow groups to join only if all conditions hold. On mismatch, correct the input and rerun
   the calculation. Read the sizes of all messages from `sizes` without assigning numbers.
6. For a reply about sizes alone, use the ready-made `answer` string from the verified calculation.
   If the client can show it directly, pass the string without involving a model. In chat,
   reproduce `answer` verbatim. Keep every repetition. Honor requests for another format.
   Keep internal fields and error text within the check.

- If MCP is unavailable, run `spydell check question_plan --plan '<JSON>'` or pass the `plan` object
  to the [local script](../scripts/questions.py) on standard input. Both accept `--answer` to print
  the ready-made string for previously checked parameters. If all calculation methods are unavailable,
  ask one self-contained question. For an exact plan request, state the limitation.
  Never present a guess as a calculation.

For a preview with history, the same script accepts `last`, `history`, `pending` and, as needed,
`delegated`, `replies` and `visible_limit`. Each question includes `key`, `topic`, `text`, `difficulty`
and presentation parameters. Add `number` in history. To resume, pass the original key with `resume=true`.
Supply replies by number with `status` (answered, deferred, withdrawn) and `text`. Read `sizes`
and the current `block`. Numbers are provisional. A separate `questions` operation records them.

### Checking presentation

`question_plan` supports independent calculations. Omit fields for which you lack source data.

- In `checks`, pass pairs of lists. Extract `expected` from the source and `actual` separately from the draft.
  Use the same keys for the same events. A nested list represents one step with equal-ranking elements.
  With `matches=false`, check the first discrepancy, omissions and additions.
- In `colors`, pass known pairs of opaque sRGB colors in `#RRGGBB` format and read `contrast`
  in the same order. Each measurement applies to the specified pair.

<a id="сигналы-в-черновике"></a>

### Draft signals

For a material conclusion or recommendation, if the client does not check the final response itself, call
local MCP `execute` with `operation=question_plan` and `arguments={"plan":{"review":{"draft":"..."}}}`.
Send only the draft and omit history. For each signal, check attribution, degree of certainty and consequences
against the original words. Correct unsupported claims.
Detection covers a limited set of Russian expressions. An empty list cannot establish correctness,
and a match alone cannot establish an error. Check the meaning of all other material claims yourself.
With `truncated=true`, review the rest of the draft separately.
If MCP is unavailable, use `spydell check question_plan --plan` or the local script. If neither is available,
check meaning yourself. The tool does not store the draft.

## Conflicts

A mandatory constraint applies within its scope and to nested work. Lower-level text or links alone cannot cancel or weaken it. On conflict, show the sources and preserve the active conditions until the authorized owner decides.

Distinguish a current rule, a proposal and an observation. Meaning comes from a document, block or decision. MCP and other interfaces provide access to that source. Identically named blocks in different documents may have different sources. Preserve locations and restrictions even when titles, meaning or normalized text look alike. Determine precedence by explicit rules and scope. Level alone is insufficient. Check version, scope, explicit supersession and the applicable source. If “saved” means different things to the client and service, examine the offline case. For an unresolved shared conflict, present both positions with links, consequences and a recommendation. Ask one question covering all affected profiles. After the answer, check all related conclusions and criteria, including those of consumers.

When authorized to record a confirmed revision, add “Supersedes” to the new decision with a precise link to the previous one and the scope of replacement. For example, No. 18 supersedes No. 7 for client v2 only. Preserve the text and code of No. 7, its effect for v1 and other open questions. Keep unconfirmed proposals as hypotheses. When working without write permission, include the decision only in the handoff.
