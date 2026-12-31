# Question interface

For a text request, spoken conversation, pause or recording review, follow the
[response format](../SKILL.md#response-format).

For live on-screen questions use the client's standard question tool. In Codex,
use the available native question form. Keep the assigned question numbers and
offer only the verified choices. Split the block to fit the form. Ask in chat
if the form is unavailable or cannot capture the answer. Wait for the person's
reply before recording a decision. A suggested option is not a reply.

For a simple comparison, show labeled images in chat and use the same labels
in the standard form. Use Spydell's `show_interview` only when the choice needs
a visual the standard form cannot present, such as a chart beside each option.
Include only questions that depend on the visuals. Keep text-only questions native.

## Prepare a visual card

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
3. Attach one visual to each item that needs it. Put shared context on the block,
   the reference on the question and alternatives on their respective options.
   Pick the field by what the person needs to see.

- `image` takes `path`, `alt` and optional `caption`. Choose a PNG or JPEG approved
  for display in this chat. The client can retain the image in history. Use a
  direct relative path from the source project root. Hidden paths, links, URLs
  and paths outside the project are rejected. The combined limit is 4 MiB of
  distinct images. Restricted project reads also block image loading.
- `chart` takes `type` (`line` or `bar`) and `values` (up to 120 finite numbers,
  at least two for a line). For named categories, provide one `labels` entry
  per value. Otherwise positions are numbered from 1. Use `unit` and `caption`
  to identify the measurement. Charts with the same unit in one question share
  a vertical scale. Keep equally spaced categories in the same order across choices.
- `diagram` takes `steps` for a sequence or `links` for directed relationships.
  A nested list in `steps` indicates concurrent actions. Each link has `from`,
  `to` and an optional `label`. Use `caption` to explain the diagram.

If the visual is unavailable, resolve the missing material before asking the
person to choose. Use another [presentation method](../SKILL.md#how-to-present-a-choice)
when the format cannot express the necessary distinction.

```json
{
  "title": "Weekly report",
  "questions": [{
    "text": "Which chart should replace this preview?",
    "image": {"path":"assets/report.png","alt":"Current weekly report"},
    "options": [
      {"label":"Trend","chart":{"type":"line","values":[7,12,9],"unit":"orders"}},
      {"label":"Daily totals","chart":{"type":"bar","values":[7,12,9],"unit":"orders"}}
    ]
  }]
}
```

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

## After the visual card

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
