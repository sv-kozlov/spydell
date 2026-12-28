---
name: spydell-architecture
description: >-
  Analyze architecture from source code, file ownership, imports and module dependencies. Build C4
  diagrams, check code constraints or prepare models for Arch, LikeC4 and Easement.
---

# Project architecture

When invoked directly, follow the request. When invoked through a profile, return findings and questions about the lead's scenario to the lead. Stay within the stage. For analysis and read-only requests, respond without writing files, installing tools, changing settings or rebuilding.

To present a model in an interview, follow the [presentation guide](../spydell-interviewer/SKILL.md#how-to-present-a-choice).

1. Check the roots, source and map revision against the working copy and local changes. Exclude maps from other projects. Locate project rules, decisions, requirements, the model and active checks. See [sources and scope](references/decisions.md).
2. Trace the path from input to outcome. For each connection, show owners, direction, justification and the actual call or evidence gap. Distinguish allowed, planned and observed behavior. An import alone does not authorize a dependency. For repository boundaries, use the [repository map](../spydell/references/multi-repo.md#repository-map).
3. Check architectural decisions through [failure and recovery analysis](references/recovery.md).
4. In a spec, tie permitted and prohibited interactions to the scenario. When implementing an agreed change, update the model and rebuild derived files with the project's standard command only within the permitted write scope. See [model format and commands](references/model.md).
5. You must check constraints using [boundary verification](references/verification.md). Report the version, actual coverage, evidence and open questions.

When reading or creating annotated links, apply the [link types](../spydell/references/link-types.md).
