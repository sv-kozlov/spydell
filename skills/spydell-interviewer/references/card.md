# Card for the current question block

Call `show_interview` on the `spydell` server during a live on-screen interview
when the user needs to compare options, see a diagram, answer several independent
questions, or explicitly asks for a card. Ask brief clarifying questions in chat.
For a text request, spoken conversation, pause, or recording review, follow the
[response format](../SKILL.md#форма-ответа).

## Before the call

1. Use only the validated current block from the [dialogue](../../spydell/references/dialogue.md#size-and-numbering).
   Pass the assigned `id` and `number` unchanged. Omit them outside the map.
   Choose the next dependent branch in Grilling after the user answers.
2. Put the topic in `title`, the shared condition in `hint`, and the questions in `questions`.
   Make each `text` clear on rereading. Use the question's `hint` for an essential condition.
   For an open narrative, omit `options` and hints. For a choice, give each option a distinct
   `label`, describe consequences in `detail`, and mark a justified recommendation
   with `recommended: true`. Set `multiple: true` for compatible options.
   The card already supports a custom answer and “Decide later”. Give each option
   a unique label that conveys its meaning in the summary.
3. Put a shared `diagram` at block level, a question-specific one in the question,
   and differences between options in the options themselves. Use `steps` for
   sequencing. A nested list indicates concurrent steps. For directed relationships,
   use `links` with `from`, `to`, and an optional `label`. Explain the meaning in
   `caption`. Use text labels. If this format cannot show a necessary distinction,
   choose another [way to present the choice](../SKILL.md#как-показать-выбор).

```json
{
  "title": "Order validation",
  "questions": [{
    "text": "When should address validation start?",
    "options": [
      {"label":"After payment","detail":"The address stays unchecked until payment.",
       "diagram":{"steps":["Payment","Address validation","Shipping"]}},
      {"label":"Alongside payment","detail":"Validation may be wasted if payment is canceled.",
       "diagram":{"steps":[["Payment","Address validation"],"Shipping"]}}
    ]
  }]
}
```

## After the call

Use the card as the sole questionnaire. For a client that cannot display it,
use the text version of the same block. If the tool is unavailable, ask the
validated questions directly in chat. For data errors, correct the indicated
parameter before displaying the card.

The tool returns the questions. Accept answers only from a new application message
containing the confirmed summary for this card or from the user's explicit reply.
Check the topic, wording, and numbers. Ignore reattached context from an earlier
card when looking for new answers. If a continuation message lacks the summary,
ask only for the missing result. Keep deferred decisions open. Treat free text as
the user's words in the context of the question. Pass decisions and new ideas to
Grilling, then continue with the next unresolved question or finish the assigned
deliverable. Confirming answers alone does not authorize project changes.
