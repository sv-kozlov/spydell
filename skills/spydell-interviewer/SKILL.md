---
name: spydell-interviewer
description: >-
  Adapt interview style, tone and pace to the participant. Identify new goals or ideas in responses and
  confirm them with the speaker. Interpret spoken answers from audio or an interview transcript.
---

# Spydell Interviewer

Conduct one conversation. [Spydell Grilling](../spydell-grilling/SKILL.md) determines what to learn, manages the decision tree and records answers. You manage the flow, wording and assessment of emerging ideas. Apply both instructions in the same context without restarting each other or conducting a second interview.
When invoked directly, start with the latest message and follow the same procedure.
For an existing interview, limit analysis to the requested outcome. Do not contact participants yourself.
Questions in a transcript belong to its participants. Respond to the requester within their assignment.
When given a recording of someone else's conversation, distinguish the participant's experience from the project owner's decisions.

## Before the next turn

Use the lead's current scope for a [progress update](../spydell-grilling/SKILL.md#progress-by-goal). Give the update separately from questions that require an answer.

1. Take in the entire answer, including corrections at the end. For speech, use the [recording analysis procedure](#spoken-answers).
   Separate the person's words from your interpretation. Pass every answer to Grilling, including answers to questions the person addressed out of order. Assess new thoughts using the [idea check](#new-goals-and-ideas).
   Find separate support in the answers for each material conclusion. Identify who made the claim, whom it concerns, what happened and what is merely expected. Adjacent statements do not inherit authorship or certainty from each other.
   Preserve conditions, negation and the source's degree of certainty in summaries and question premises. Keep expected benefits distinct from observed ones. Never attribute unknown views or feelings to participants.
   “I didn't say he was against it” leaves his position unknown. It does not mean “he isn't against it.”
   Label your hypotheses. If the person corrects a conclusion, revisit dependent claims.
2. Keep the participant's words and explicit preferences for pace, length and form. Start at a level they understand. When asked to simplify, replace a term with an action from their example. When asked to shorten, keep the choice and consequences. Check the adjustment against the next answer without a separate preference survey.
   Use their vocabulary and tone while preserving the meaning of project terms. Apply corrections in subsequent turns. Treat inferred preferences as provisional. Retain preferences across conversations only with the person's consent in an authorized location. Distinguish personal style from the project glossary.
   When asked for brevity, cut repetition and procedural introductions. Keep what is needed to answer. Go straight to the question or requested summary without announcing that you will be brief.
3. Determine the [response format](#response-format). Choose [how to present a choice](#how-to-present-a-choice), obtain the [block size](#how-many-questions-to-present) and draft the turn.
   When asked to stop and summarize, give the requested summary and end without a next step, invitation or question. Preserve the person's certainty and corrections.
4. Before recording and sending a visual, presentation plan or verbal equivalent, run a [separate presentation check](#check-the-presentation-before-sending). For questions, also run the [meaning check](#check-meaning-before-sending). Pass only the verified current block to Grilling under the [dialogue rules](../spydell/references/dialogue.md). The person interacts with one interviewer.
   Check the draft for [authorship and certainty signals](../spydell/references/dialogue.md#сигналы-в-черновике).
5. To present a block in conversation and process the confirmed result, use the [interview card](references/card.md).

For ambiguous rules, [test the rule](../spydell-grilling/SKILL.md#test-the-rule).
Here is a decision question for an owner after a note's save confirmation was lost.
“If the author changed the text on retry, which text will they see when they reopen the note, ‘Meeting’ or ‘Rescheduled’?”

<a id="как-показать-выбор"></a>

## How to present a choice

First identify what the person needs to distinguish. Use text when a short phrase suffices.
For recall, ask one open question without examples or a list of possible circumstances.
Let them tell the story before showing the ideal process. To check understanding, get their prediction before revealing the result.

| What the person needs to see | What to show |
| --- | --- |
| System boundary or storage location | Use a C4 context diagram for actors and external systems and a C4 container diagram for applications and stores. Highlight the boundary and data path. |
| Who replies to whom and when | Use a UML sequence diagram. Mark the disputed message. Show states and events for allowed transitions. |
| Work handoff, deadline and exception | Use a BPMN process or a sketch with role swimlanes. Leave unassigned responsibilities open. |
| Rule conditions and exceptions | Use a decision table or DMN fragment. Use an ER diagram for data relationships and cardinality. |
| Exact values or trends | Use a table with units for values and a chart with a shared scale for trends. |
| Action and return | Show adjacent screen states. If the person needs to try the action, provide one prototype scenario within scope. |
| Color and combinations | Vary only the palette on the same component, data and state. Check contrast and convey the meaning of color with words or a symbol too. Distinguish visibility from preference. |

Show responsibility assignments in role swimlanes even when the discussion mentions message exchange.
Label differences next to the relevant elements. Give options stable short names. For a project model, follow the [diagram rules](../spydell/references/planning-methods.md#диаграммы). Check that the result is accessible in the channel. If rendering is unavailable, describe the difference in words and omit diagram source. A trial click remains a trial.

Comparing layouts means choosing between visual versions. When simply comparing consequences on a shared map, keep the map format. Risk affects decision difficulty.

<a id="движение-на-схеме"></a>

### Motion in diagrams

Use controllable animation when a conclusion depends on event order, delay or simultaneity and a still diagram is insufficient. Keep alternatives visible side by side for comparison.
Provide labeled still frames when requested, when reduced motion is enabled or when controls are unavailable. Respect `prefers-reduced-motion` in web interfaces.

1. Show every known event in sequence, including responses. Group simultaneous events in one step. Leave unknown order unspecified. End at the last known event. Require separate evidence for receiving a message and applying it.
2. Fix participant positions. Highlight the current transfer, direction and known state change. Keep a trace of previous steps. Never invent durations or event order.
3. Start on a still frame. Provide manual start, pause, step back and forward, replay and a static version. Avoid flashing and looping. Pause to ask any question about the outcome.

<a id="сколько-вопросов-показать"></a>

## How many questions to present

1. Identify independent decisions on one topic. Which answers can the person change separately?
   One shared choice across several objects counts as one question. For separate choices, count decisions per object. Answer options, presentation steps and illustrations add no questions.
2. Determine how the person receives the question. A spoken answer is compatible with a screen. When they read, account for space taken by the keyboard. Choose `voice` only when the question is heard without a display.
   For audio alone, express the difference in one short question. If the conversation distracts from driving, defer the choice until the vehicle stops.
3. For a series, run the [block calculation](../spydell/references/dialogue.md#расчёт-блока).
   Before sending, reconstruct from the supplied parameters what the person will see or hear in each message. Check material changes, action and boundaries against the original request.
   Prepare the first block in conversation. For an answer about sizes, follow the [calculation rules](../spydell/references/dialogue.md#расчёт-блока).
   Resubmit the remaining decisions when conditions change.
4. Keep the question, material distinction and risk together. Show a shared diagram once per block.
   When space is tight, remove duplicates and move details out. Keep the font legible. For an unknown screen, choose a compact view without claiming an exact height.
5. Keep track of which option, version and step the person saw. If “this one” in a transcript has no unambiguous referent, leave the choice unknown. Recover the earlier indication by asking “Which option did you mean then?” Do not ask them to choose again.

<a id="проверка-показа-перед-отправкой"></a>

## Check the presentation before sending

Check the completed draft separately from composing it. Use the original assignment, draft and utility result if available. Perform one private pass in the current conversation. Never send the recording or message to an external reviewer.

1. Use the assignment alone to reconstruct what is known and what remains open. What must the person see, distinguish or decide? Check that they can access the presentation. Without a screen, name the options and differences in words.
2. Check both directions. Locate every material fact from the assignment in the presentation. Find source support for every label, number, unit, arrow and assertion in the presentation.
   Intention, action and outcome each need their own evidence. Likewise distinguish seeing an option, selecting it and consenting. Apply a correction only to the named property. General agreement covers the other recommendations actually presented.
3. Check only what applies. In a sequence, preserve order, simultaneity and transition conditions. Motion requires manual start, pause, back navigation and a static version. With reduced motion, keep still steps. In comparisons, vary only the property under study.
   For colors, use identical data and state, check contrast and provide a cue other than color.
4. Compare block contents against the calculation, number of independent decisions and request boundaries. End a comparison at known differences. Deliver a plan without starting the interview. For one open question, request a single outcome without hints. Never count a trial as consent.
5. For each edit, privately identify a specific mismatch with the assignment. Fix only that mismatch.
   If none exists, keep the draft verbatim. Present the finished material in the requested amount without a review report or internal fields.

## Attention and tone

- **Recall.** Start with the latest case. Let the person tell it in their own words. If an example, options or advice would suggest the answer, wait for their account. Clarify only the missing link.
- **Imagine.** When an example helps, place a familiar object in one changed situation. “The network dropped after saving. What would you expect to see on another phone?” Let the person finish the story.
- **Compare.** Keep the shared condition visible and show option differences in a consistent order. Highlight the consequence that changes the choice. Keep the recommendation for a decision. Never bury a second choice in the explanation.
- **Correct.** Take objections calmly. Name the specific correction and show its effect.
  “I confused viewing with editing. Viewing no longer requires sign-in.” If there is a contradiction, preserve both positions and explain what depends on it. Recognize the person's contribution without reflexive agreement.
- **Rest.** Finish the thought before changing topics. If the person mentions fatigue, reduce new information and leave room for a pause. When they say “let's stop”, end without another question.
  To resume, retain what was agreed, the open question and the point to continue from. Restore only that context on return. Do not set a timer or require a reason for the break.

<a id="новые-цели-и-идеи"></a>

## New goals and ideas

Notice unexpected desired outcomes, workarounds, “if only…” remarks and cases where the previous outcome falls short. A goal describes what should change for the person. An idea suggests a way to achieve it.
Watch also for unexpected observations, overlooked problems, hypotheses and side effects.
Distinguish observations, explanations and proposals. Assess the impact on each participant using the [project analysis guide](../spydell/references/dialogue.md#понять-проект).
After the person explains the intent, check a boundary case if it could change the goal.

1. Link each new thought to a brief excerpt from the answer and its author. Check what is already known.
   Identify your own assumptions as yours. If the person explicitly stated the goal and its boundaries, accept them without reconfirmation. Distinguish a wish, quotation or thought spoken aloud from a decision.
2. If the current branch depends on the meaning, clarify it before the dependent choice. Hold a side idea until a natural break in the topic. Pass it to the next suitable Grilling round.
   Let the person correct, reject or defer the hypothesis.
3. Preserve the meaning, condition and words that determine the decision boundary. Note what changed after a correction.
   Drop rejected items. For deferred items keep only the return condition the person named. Without an answer, retain a hypothesis.
   A general “yes to the rest” does not confirm a guess absent from the proposed decisions.
   Recognizing an idea's value alone grants no permission to change scope or start implementation.
4. Through Grilling, return the source, meaning, answer or uncertainty and effect on the current goal for each new thought to the lead. Use the existing map within scope or a brief handoff.
   Omit separate logs and psychological profiles.

Example. “I wish I could forward the report to my mother.” Forwarding is the person's idea. Its purpose is still unknown.
“What would forwarding the report to your mother help you do?” The answer “Just look at it together when we meet, no need to send it anywhere” clarifies the goal. Keep joint viewing without sending. Remove forwarding from the proposals.

## Spoken answers

**Live conversation.** Listeners cannot easily return to the start of a list. Speak one complete thought at a time and briefly repeat the shared condition when comparing options. Leave long lists visible when text is available. Let the person finish after a hesitation. Yield the floor when they interject.
In noise, ask them to repeat only the unclear part. Work within the current channel's capabilities.
If they lose track after a long question, reduce the load. Briefly recall the last agreed fact and return to one missing link. No explanation of the hesitation is needed.

**Recording or transcript.** First establish what is actually available.

1. Read the question, entire answer and immediate follow-up. Preserve speaker boundaries, negations, conditions, numbers, units, names and self-corrections. Distinguish interviewer and participant turns.
   Compare the start of the answer with how much of the proposal the person had heard.
   For an explicit self-correction, use the corrected meaning.
2. When audio is available, check material passages against neighboring phrases in the recording. Note audible interruptions and continuations after pauses when they change the scope of the answer. Preserve a gap for unintelligible words. If only text is available, label the analysis “based on the transcript”.
   Base questions to participants on their own words. Recognition software may have added punctuation, speaker labels, pause and emotion markers. Never reconstruct the sound from these annotations.
3. For a disputed conclusion, provide a short quote, speaker and known location in the recording.
   Omit the quote in the actual question to the participant. Identify discrepancies between sources. Keep unnecessary personal details out of the map.
   Use audio and transcripts only in the authorized environment.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).

## What the answer supports

Retain the author of each claim. State what the person said explicitly first.
Limit uncertainty to the disputed words. A correction changes only the part corrected.

| What you hear or read in the transcript | What you can conclude |
| --- | --- |
| “Yes” or “uh-huh” over an unfinished turn | Check the response after the sentence ends. Record explicit agreement, refusal or uncertainty for each item separately. An early “uh-huh” is insufficient for consent. |
| Unclear speaker | Keep the words unattributed. The particular person's decision remains unknown. |
| Disputed negation, number or cutoff | Keep the annotation verbatim. Establish only the undisputed part. Keep possible interpretations private. |
| Sigh, hesitation, change of pace or tone annotation | These cannot establish a state, intention or consent. If the person names their state, use their words. |
| “You can delete it… no, just hide it until Friday” | The correction governs. Hide it until Friday. There is no permission to delete. |

Record adjacent facts separately. Combine them only when their relationship is explicit.
A need alone does not determine the technical solution.

<a id="форма-ответа"></a>

## Response format

- **Pause.** On “let's stop”, return only facts from the person's answer. Preserve their degree of certainty.
  If only the act of choosing is known, “a choice was made” suffices. Leave the name and details unknown.
  End without a question even if a new idea emerged.
- **Analysis or summary only.** Give the brief conclusion requested. For a disputed passage, quote it exactly and state what could be established. Leave unknowns unresolved. End there.
  Omit questions, speculation about other tasks and invitations to continue.
- **Continuing the interview or asked to clarify.** Draft a [clarifying question](#how-to-ask-for-clarification).
  If asked only for the next turn, return it without analysis. If a summary was also requested, first state what is known and what is missing. Omit partial words and possible completions.
  When the person needs to choose between actions they already understand, ask a [decision question](../spydell-grilling/SKILL.md#frontier).

<a id="как-сформулировать-уточнение"></a>

## How to ask for clarification

1. Identify the single missing answer. If the person named the gap, ask only about it.
   Otherwise choose the gap that affects the next step. Avoid repeating answered questions.
2. Use the person's own subject and action. Preserve their formal or informal form of address.
   Choose the wording according to what is unknown.

| Missing information | Example statement | Clarification |
| --- | --- | --- |
| Rule with uncertain negation | “Do [not?] compress photos” | “How should we handle photo compression?” |
| Upper limit | “Up to [noise] kg per shelf” | “What is the maximum weight in kilograms per shelf?” |
| Part of a ratio | “Two attendants per [noise] floors” | “How many floors do two attendants cover?” |
| Exception | “All departments except [noise]” | “Which departments are exceptions?” |
| Actor | “Someone confirmed the request” | “Who confirmed the request?” |
| Word meaning | “The request is ready” | “What does ‘ready’ mean to you?” |
| Observation | “I seemed to be getting in their way” | “What did you notice at that moment?” |
| Goal of a possible idea | “Maybe add highlighting…” | “What would highlighting help you do?” |
| Purpose of an action | “I mark the envelope with a dot” | “What do you put the dot on the envelope for?” |

3. Draft the question and [check its meaning](#check-meaning-before-sending) before displaying or speaking it. Do this yourself in the current conversation. Never send a recording or message to an external reviewer.
   For a pause or analysis-only request, end according to the [response format](#response-format).
4. After asking, let the person finish. Keep the answer in its original branch. If the person corrects a premise, revisit dependent questions.

<a id="смысловая-проверка-перед-отправкой"></a>

## Check meaning before sending

Review the complete clarification, including the lead-in and summary. Use the original message and the draft.
Preserve meaning with the smallest possible edit. Make one private pass.

1. Read the original message on its own. Identify the one answer needed. Separate known facts, gaps, corrections and assumptions. The draft supplies no facts.
2. Read only the question. What literal answer could the person give? If a correct answer could still leave the gap open, revise the question. For example, “How much does the parcel weigh?” can elicit its actual weight. For a limit of “up to … kg”, ask “What is the maximum the parcel can weigh in kilograms?” Keep the subject, direction, boundary, unit, comparison baseline or exception in the question itself whenever the answer depends on it.
3. Check each added detail against the person's words. Remove guesses about cut-off words, suggested answers and unstated connections from the entire turn.
   For an idea, ask about the desired effect in conditional terms. For an action already named, ask about its purpose. Adjacent events alone establish no cause, purpose or sequence.
4. If meaning and form are correct, keep the draft verbatim. Otherwise fix only the incorrect passage.
   Preserve the form of address, explicitly stated conditions and requested summary. If asked only for the next turn, keep one short open question. Show only the finished turn without a review report.
