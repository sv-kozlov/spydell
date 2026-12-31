---
name: spydell-glossary
description: >-
  Create or revise the domain glossary. Define DDD concept boundaries, reconcile synonyms and
  distinguish different meanings of the same term, even before an OpenSpec change exists.
---

# Build a glossary

Deliver the vocabulary of one domain and open questions about meaning. For analysis, return suggestions in chat. To apply established terms, use the [specification language guide](../spydell/references/language.md).

1. Establish boundaries from current documents and examples of the owner's language. Locate the glossary using the [project format](../spydell/references/language.md#project-vocabulary). If definitions already live in `CONTEXT.md`, requirements or another source, keep that source and avoid a parallel copy. Check meanings against code, UI and tests. Distinguish observations from accepted decisions.
2. Start with candidates from the [glossary check](../spydell/references/language.md#validation). Verify examples at the cited lines. Include domain words from scenarios even if they occur only once. For each, identify the object, its relationships and the distinguishing feature separating it from the nearest concept. Within a domain, qualify shared words by their owner, for example “order status” and “payment status”. Across domains, the same word may have different meanings. At a boundary, record the source, recipient and concept mapping on the map. Check whether identity survives attribute changes and whether one object can map to several. One order may produce two shipments.
3. Test the boundary with an example and a counterexample. If the buyer cancels one of three items, does the whole order end? Keep concepts separate while outcomes differ. Show any discrepancy with the source. Take material unresolved choices to the [interview](../spydell/references/dialogue.md). Keep disputed alternatives in the discussion.
4. Once the meaning is clear, record the term in the authorized source. Create the file with the first definition. Include relationships, word forms and verified synonyms. Keep behavior in requirements and the reasoning in the project's decision log. Trace meaning changes to affected scenarios. Report contract implications separately.
5. Run the [glossary check](../spydell/references/language.md#validation). Return the path, changed concepts, an example of a distinction and unresolved questions. Stop before changing specs or code unless assigned to do so.

For annotated links, follow the [link types](../spydell/references/link-types.md).
