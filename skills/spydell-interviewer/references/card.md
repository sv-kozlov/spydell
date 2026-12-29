# Question interface

For a text request, spoken conversation, pause or recording review, follow the
[response format](../SKILL.md#форма-ответа).

For live on-screen questions use the client's standard question tool. In Codex,
use the available native question form. Keep the assigned question numbers and
offer only the verified choices. Split the block to fit the form. Ask in chat
if the form is unavailable or cannot capture the answer. Wait for the person's
reply before recording a decision. A suggested option is not a reply.

For image choices, show the images in chat with distinct labels such as A and B.
Use the same labels and order in the standard form, with a short description of
each choice. If the images are missing, resolve that before asking for a choice.

Use Spydell's `show_interview` only when the answer requires a diagram the
standard form and accompanying images cannot convey. Include only questions
that depend on that diagram. Never add decorative diagrams to text questions.

## Prepare a diagram card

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

## After the diagram card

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
