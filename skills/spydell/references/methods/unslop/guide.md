# Editing

Edit the text to remove signs of machine writing. Find the patterns below and rewrite them. Preserve meaning and the intended tone.
Keep numbers, conditions, exceptions and qualifications intact. Leave code, diagram source, identifiers and quoted error messages unchanged.
Before editing, list the numbers, conditions, exceptions and qualifications in the source. After editing, check against the list
and restore anything missing.

If a qualification is ambiguous, keep it verbatim and ask one question about its meaning.
For example, "except weekends" («кроме выходных») could apply to the calculation of a deadline or the days when applications are accepted.
Wait for clarification before choosing an interpretation for the author.

Apply this method to text people read, including concept documents, requirements, roadmaps, reports, READMEs and commit messages.
Use `writing-for-agents` to edit skill text that agents read.

Unless asked to write files, return the proposed version in chat. Check exact notation and links against the original.

## Patterns

Rule numbers are stable identifiers used in reviews. When a rule is removed, leave a gap in the numbering.

### Content

3. **Empty trailing participial phrases.** Examples include «подчёркивая…», «обеспечивая…», «отражая…» and, in English, "highlighting…" and "ensuring…".
   Delete the phrase or expand it with a specific source.
5. **Vague appeals to authority.** Examples include «Эксперты считают», «исследования показывают» and "Experts believe".
   Name the source or delete the claim.

### Language

7. **Telltale words.** In Russian, watch for «ключевой», «важно отметить», «является неотъемлемой частью», «данный»,
   «в рамках», «осуществлять», «позволяет», «обеспечивает». In English, watch for additionally, crucial, delve, enhance,
   fostering, intricate, landscape (abstract), pivotal, showcase, tapestry, testament, underscore, vibrant.
   Substitute a plain word.
8. **Elaborate ways to say "is".** Replace «является», «представляет собой», «выступает в качестве» or the English "serves as", "stands as",
   "boasts". Use «это», a dash or «есть» in Russian and "is" or "has" in English.
9. **«Не только X, но и Y» or "not just X, but Y".** State the main point directly.
10. **Rule of three.** Let the number of items reflect what you have to say. Avoid forcing ideas into threes.
11. **Cycling through synonyms.** Use one word per subject throughout the text. Take terms from the [glossary](../../language.md).
12. **False ranges.** When X and Y have no common scale, replace «от X до Y» ("from X to Y") with a direct list.

### Style

13. **Dashes in place of periods.** Russian uses dashes routinely, including between subject and predicate.
    Keep periods where needed and avoid a dash in every sentence. In English, avoid dashes. Use a period or comma.
14. **Overused colons.** Reserve a colon for a list or example. Avoid using it as a connective in mid-sentence.
15. **Excessive bold.** Avoid bolding every name and abbreviation.
16. **List items that repeat the label.** Turn «**Производительность:** производительность выросла…» into prose.
    A bold label ending in a period is fine if new information follows.
17. **Capitalization in headings.** In Russian, capitalize only the first word. In English, use sentence case.
18. **Decorative emoji.** Remove them from headings and lists.
19. **Quotation marks.** Use «ёлочки» in Russian and straight quotes in code and English text.

### Chat residue

20. **Chatbot phrases.** Delete «Надеюсь, это поможет!», «Конечно!» and «Отличный вопрос!».
22. **Flattery.** Replace «Вы абсолютно правы!» with a substantive answer.

### Filler

23. **Empty phrases.** In Russian, replace «В целях» and «для того чтобы» with «чтобы», and «в связи с тем что» with «потому что».
    Delete «стоит отметить, что». In English, use "in order to" → "to" and "due to the fact that" → "because".
24. **Excessive hedging.** Replace «могло бы, возможно, в некоторой степени» with «может».
25. **Generic conclusions.** Replace «Будущее выглядит многообещающе» with a specific plan or fact.

### Jargon

26. **Abstract metaphors.** Watch for «вектор», «драйвер роста», «экосистема» (outside nature), «ландшафт», «фундамент»,
    «точка входа» in place of «начало» and the English substrate, wedge, vector, nexus, paradigm, north star, flywheel.
    Choose a concrete word.

### Plain language

27. **Describe what it does.** Name the mechanism or give a number. If a sentence would fit another project's document
    unchanged, it says nothing about this project. Remove it.
28. **Dense sentences.** If the reader needs to reread the beginning, split the sentence. Keep one idea per sentence.
29. **Active voice.** «Запросы проверяются» → «компилятор проверяет запросы». Use the passive only when
    the actor is unknown or irrelevant.
30. **Adverbs propping up weak verbs.** Replace «значительно улучшает» with the measured difference. If a weak verb needs
    an adverb, choose a better verb.
31. **Plain words.** «Осуществить проверку» → «проверить», «произвести настройку» → «настроить»,
    «использовать в качестве» → «использовать как». Replace strings of verbal nouns with verbs.
    In English, replace "utilize" and "leverage" with "use", and "facilitate" with "help".
32. **Affected style.** Replace aphorisms, figurative verbs and personified code («план это держит») with direct statements.
33. **Overcompression.** Restore missing verbs and expand fragments, arrows and abbreviations that readers must decipher.
    «Парсер отвергает плохую дату → код 2, без записи» → «Парсер отвергает неверную дату, завершается
    с кодом 2 и ничего не записывает». Write complete sentences.

## Simplified technical language

This mode draws on ASD-STE100 and GOST R 58049-2017. The default "80%" describes a style. It gives no compliance score
or assurance of conformance to a standard. Applying every rule literally makes prose stiff.
Use strict mode on request and for test case steps in `qa-plan`, agent task briefs and reports to the owner.
For descriptive documents (concept, requirements), apply the rules above plus the "80%" style.

Apply these rules in both Russian and English.

- П1. Give one action per sentence. Use the imperative for instructions, such as «проверь» ("check") or «запусти» ("run").
- П2. Limit instructions to 20 words per sentence and descriptions to 25. Keep each paragraph to one topic and at most 6 sentences.
- П3. Use active voice and direct word order (rule 29).
- П4. Put the condition before the action, as in «Если X, сделай Y» ("If X, do Y"). Start a warning with a command or condition.
- П5. Use one term per concept and avoid synonyms (rule 11).
- П6. Limit noun strings to three words. In Russian, apply this to chains of genitives.
- П7. Avoid semicolons in prose. Present steps as a list.
- П8. Avoid metaphors and jargon (rules 26 and 32).

In Russian, also limit participial and adverbial participial phrases. Replace verbal nouns with verbs
(rule 31).

The "80%" style permits technical terms (API, cache, Docker) and abbreviations. In strict mode, avoid «т. е.», «и т. п.»,
"e.g." and "i.e.". Use direct expressions of obligation and permission, such as «обязан», «можно», «нельзя» in place of «следует», «рекомендуется».

## Boundaries

Change only the wording. If an edit would change the meaning, a requirement or a decision, leave the original intact and tell the author.
End with “Not verified: …” in the user’s language (“Не проверено: …” in Russian).
