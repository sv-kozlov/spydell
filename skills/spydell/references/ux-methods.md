# UX source methods

Open only the source relevant to the current question. In a local copy, use the path after the revision in the link.
You can read the methods without installation. Add the result to the current journey map, mockup, review report or evaluation plan.
Project requirements, the design system and the agreed scope take precedence.

## Research and journey mapping

| What to find out | How to use the source |
| --- | --- |
| Where does the journey break for this role, and what evidence supports that? | [discover-journey-map](https://github.com/product-on-purpose/pm-skills/blob/3456e5e309f38ac2a66943f20d4aaf8031268dfb/skills/discover-journey-map/SKILL.md) provides a template for stages, transitions and the basis for conclusions. Use [journey-map](https://github.com/Owl-Listener/designer-skills/blob/9a6930cf84a822eb458624bd11c61aac5bbdf224/design-research/skills/journey-map/SKILL.md) to compare current touchpoints with future changes. Keep only the stages that matter to the role’s goal. |
| Why does the difficulty arise? | In [ux-research](https://github.com/cuellarfr/design-skills/blob/7e25e66e87f64f9d3dea22198f9e29937e7c48f5/skills/ux-research/SKILL.md), choose interviewing-guide for an interview about a specific past case or analysis-synthesis for reviewing records. Group observations, cite their sources and keep conflicting cases. State which decision the finding changes. |
| Can the person complete the task on the prototype? | Use [usability-test-plan](https://github.com/Owl-Listener/designer-skills/blob/9a6930cf84a822eb458624bd11c61aac5bbdf224/design-research/skills/usability-test-plan/SKILL.md) for the session plan, participant selection and pilot. For neutral task prompts and analysis of observations, see usability-testing-guide in ux-research. Limit conclusions to the tested role and session conditions. |

<a id="дизайн-и-ревью"></a>

## Design and review

| Task | How to use the source |
| --- | --- |
| Propose a new visual direction | [frontend-design](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/frontend-design/SKILL.md) helps compare composition and typography with product content. For palette options, patterns or techniques for a specific platform, see [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/f2f7266b07805025421611656045e9b44b41e2eb/.claude/skills/ui-ux-pro-max/SKILL.md). In an existing system, start with its tokens and components. |
| Find a likely obstacle in a scenario | Walk through the selected flow using [heuristic-evaluation](https://github.com/Owl-Listener/designer-skills/blob/9a6930cf84a822eb458624bd11c61aac5bbdf224/prototyping-testing/skills/heuristic-evaluation/SKILL.md). Identify the location, violated heuristic and consequence for the task. Ask the evaluator to check the cause with participants. |
| Review the visual hierarchy | Apply [Impeccable · critique](https://github.com/pbakaus/impeccable/blob/b49177d32788f2dc585c42831d845dacf1ebed2c/.agents/skills/impeccable/reference/critique.md) to a specific screen with the role’s task and a reference. Report what distracts from the action or hides it. Send any aesthetic alternative to the designer as a suggestion. |
| Check the web interface implementation | Apply [web-design-guidelines](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/web-design-guidelines/SKILL.md) to the affected files. The set includes the pinned [original Vercel rules](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/command.md). Link the finding to a line and a rule. Check focus, keyboard behavior or recovery from errors in the running interface. |

<a id="пробная-массовая-правка"></a>

### Trial run for a bulk edit

Before making a uniform change to a series of mockups or components, choose a reference. Record which properties
to change and which to preserve. Try the edit on a copy of a small set covering the significant variants.
Compare changed properties with the reference and preserved properties with the original. If the edit affects interaction, test it
in the prototype. Apply the edit to the entire series only after a successful trial.

<a id="проверка-макета-на-контенте"></a>

### Checking a mockup with content

If content affects the layout, check the mockup with typical and boundary data for the role’s task.
Use the same dataset to compare variants. For example, test a typical label and a long one at
a supported narrow width. Check readability, wrapping or truncation, and whether the action remains accessible.
