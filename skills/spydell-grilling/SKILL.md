---
name: spydell-grilling
description: >-
  Clarify requirements with the owner and decide product behavior. Explore real experiences and decision
  branches, keep question numbers consistent across rounds and record answers in the Spydell map.
---

# Spydell Grilling

In every interview, use [spydell-interviewer](../spydell-interviewer/SKILL.md) to interpret answers.
Before recording questions, give it the available questions, their difficulty and dependencies to [prepare the presentation](../spydell-interviewer/SKILL.md#before-the-next-turn).
Manage the decision tree and records yourself. Both skills work in the same conversation.

Start with the owner's latest message. Use the topic, role and goal already known. Keep the tree of dependent decisions private. Show the owner only the current round's questions and the context needed to answer them.

The lead (usually [spydell](../spydell/SKILL.md)) provides the level, question, accepted decisions (`R0_Q<n>` and earlier codes) and deferred items. The lead sets the level boundary. Defer lower-level questions, such as mechanisms during concept development.
When invoked directly, conduct only the interview under the [shared rules](../spydell/references/dialogue.md).

<a id="фронтир"></a>

## Frontier

The frontier consists of questions whose prerequisites are all settled. You can ask them now without guessing future answers. If a question depends on an open question in this round, move it to the next round.

The question type determines who resolves it.

- **Decision** — the owner. Present options, consequences and a recommendation.
- **Experience** — the owner. Ask about what only they know, such as how a process works, what happened or what it cost. Keep the question open-ended. Options and recommendations would lead the answer.
- **Fact** — the agent. Use a subagent or `research` in the background. Only dependent questions wait. Continue the rest of the round.
- **Prototype** — use `prototype` when only a trial will answer the question.
- **Action** — identify what must happen before a decision and who will do it.

Ask the owner only for decisions, experience and actions unique to them. Establish whether a feature is needed before exploring its details.
Keep accepted decisions and delegated authority settled.

### Progress by goal

When the owner asks what remains, reconcile the goal and its exclusions with the map, requirements and deferred choices. Report what is settled, what blocks the next outcome, what can wait and what surfaced since the previous answer. Include an unnumbered gap even if every issued question has an answer. Keep excluded topics outside the blockers. At later topic boundaries, show only material changes. Skip an unchanged recap. Keep the decision tree private.

## Where questions come from

For needs, hypotheses and launch decisions, follow the [product research methods](../spydell/references/methods/product.md).
For goals, participants, conditions and effects, use the [project analysis guide](../spydell/references/dialogue.md#understanding-the-project).

### Choose a clarification

Take the owner's exact words. Check them against [project terminology](../spydell/references/language.md) and decisions.
Exclude settled matters. Compare two plausible meanings of an ambiguous phrase.
Skip the question if interpretation cannot affect a decision or criterion. Otherwise find a case that exposes the difference.
Choose one clarification that distinguishes the alternatives. Use the owner's current case as the source of facts.

| Cue in the wording | How to clarify |
| --- | --- |
| Missing actor or action hidden in a noun | Establish who does what to which object and what outcome is observable. |
| Unbounded generalization | Check the scope of the rule and the nearest exception. |
| Comparison without a baseline | Establish the baseline, the attribute and a sufficient threshold. |
| Obligation or prohibition | Establish the source of the constraint and the consequences of violating it. |
| Assumption about a cause or someone else's intent | Separate observation from explanation. Test an alternative. |
| Hidden premise | Check whether the underlying decision has been made. |
| Two states described by one word | Find a case where only one occurred. Check the [state change contract](../spydell/references/method.md). |
| A list that might restrict valid input | Test an item outside the list. Distinguish examples, initial content and an exhaustive set. Show the resulting amount of work before expanding a list across every item. |
| “Separate” components | Follow the [boundary check](../spydell/references/multi-repo.md#repository-map). |

<a id="как-восстановить-ход-решения"></a>

### Reconstruct the decision process

For experience, examine the last real case in the owner's words. Look for a missing link in the sequence from what they noticed, through the cue that guided their choice and what they did, to how they knew they could stop.
Ask only about the missing link. For an implicit criterion, compare a similar case with a different choice.
Avoid inferring a thinking style from someone's words. Separate their explanation from your hypothesis.

Treat a cue as an observation until a rule is agreed. Test it against an example where the cue is present but no action is required. Record the established meaning under the [glossary rules](../spydell/references/language.md).

Close the branch once the condition for choosing and the observable outcome are known. Record material gaps as unknowns in the concept or open questions in requirements. For an existing process, establish what the workaround achieves and what matters to preserve. An answer about future use remains an opinion.

For high risk, begin review of a completed draft with a premortem. Imagine the initiative failed a year later and identify three plausible causes. Turn each into a frontier question or a risk on the map.

## Test the rule

When clarifying a material rule, before recording the decision, take the role, goal and observable outcome from a primary source. Cite it. Fill out two rows in your working analysis using the format below.
Change one condition for the nearest counterexample. Find a flawed solution that passes one example and defeats the goal in the other. Refine the criterion until it excludes the unacceptable effect.

Teaching example. The owner decided that an author can recover a save without duplication and separately create an identical note. The first save succeeded but its response was lost.
The text is identical. Count saved records after reopening.

| Case | Author's action | Outcome agreed by the owner | Unacceptable effect | Flawed solution |
| --- | --- | --- | --- | --- |
| Retry | Repeats the previous operation | 1 record | 2 records, a duplicate | Always create |
| New intent | Starts a new operation | 2 records | 1 record, the second is lost | Merge by text |

Test the boundary. Change one condition only in a copy of the rule and compare outcomes on the same examples. If they match, add a distinguishing case or justify why the boundary is unreachable.
For example, “at most ten” and “fewer than ten” agree at 9 and 11. With 10 items, the accepted rule allows the action and the copy forbids it. Keep this example with the original rule.

For an independent prediction, give the reviewer only the rule and inputs without the author's answer.
Compare predictions with the owner's confirmed example. If the source excludes one outcome, fix the error and repeat both cases. Record a gap if no independent check is available.

If the rule allows both outcomes, record both predictions and pause only the disputed branch.
Ask the owner what difference they should see. Leave the outcome and error code open until they answer. Continue independent scenarios. After the answer, link the decision to the example, repeat the comparison and revisit dependent scenarios.

## Round

Address the owner directly. Omit explanations of the method, interview plan and expected answer. Choose the form by [question type](#frontier). If the answer is already available, cite its basis and close the branch without reconfirmation.

Before presenting a question, identify the missing answer and the decision it changes. Check the gap against all answers and corrections. Skip questions already answered. If the implications for the decision are unclear, move to a material question. For experience, keep both the lead-in and question open, free of suggestions and possible answers. For a decision, exclude options that contradict the conditions. Follow the [interviewer rules](../spydell-interviewer/SKILL.md#before-the-next-turn) for prerequisite checks and stopping.
Justify the consequences of each option. Describe unverified effects as possible. Never promise freedom from risk or harm without evidence, including for privacy and data security.

Follow the [interview and decision recording process](../spydell/references/dialogue.md). Return unresolved items, dependencies and the [outcome of assessing new ideas](../spydell-interviewer/SKILL.md#new-goals-and-ideas) to the lead.
When invoked directly, include accepted decisions and deferred items. Silence does not imply approval.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
