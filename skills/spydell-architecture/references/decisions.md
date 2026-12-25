# Architecture and context decisions

| Task | Preferred source | Cross-check |
|---|---|---|
| Keep the goal and completion criterion in view | Requirement, scenario, task | Check the observable outcome |
| Understand why a boundary exists | Accepted ADR, contract | Find the code and test affected by the decision |
| Locate the change | File owner and adjacent modules | Trace actual imports, calls, and dependent modules |
| Assess the impact | Incoming and outgoing relationships | Check the API, queue, data stores, and consumers |
| Explain the structure | C4 overview, then one container or scenario | Check the level of detail and relationship directions against the code |
| Detect drift | Executable rule | Check the baseline, a violation, and an allowed change |

## Scope

When authorized to maintain documentation, find the project's accepted source. If the model is unavailable, record the gap. A second copy cannot fill it.

- **By default**, start a model when a module's responsibility, an allowed dependency, or an interaction pattern first changes. Describe the affected path, constraints, and links to supporting evidence. For example, trace sender → queue → receiver. When adding a consumer, reuse the queue node, check related constraints, and preserve other details. Project onboarding and local edits that leave relationships unchanged do not by themselves require a model.
- **When asked for an overview**, start by identifying the main modules from entry points, build and deployment definitions, and documentation. Compare the inventory with the existing model. Show each module's responsibility, relationships, and sources. For inaccessible parts, identify known boundaries and outstanding checks.

## One editable source

Keep the project's accepted model authoritative for components and relationships. Generate views and configurations from it in a separate directory. When asked to update instructions, include the model path, update procedure, and drift check. If the project already uses Structurizr DSL, LikeC4, or another supported format, assess migration costs and potential loss of meaning. First try an adapter or a query against the existing model. A map with verifiable links suffices for a small project.

An ADR records the rationale and consequences of a choice. A specification defines expected behavior. The model ties responsibilities and constraints to code. Each new kind of check needs an algorithm to execute it. A list of intentions alone blocks nothing.

## Agent context

Start with the question and one module. Expand as needed to adjacent modules, then the governing document and specific implementations. Use read-only MCP for successive queries against a large model. Check the server path and version against the working copy. A local query usually suffices for a short answer. For discussion with a person, use an overview diagram with links to detail.

To compare Markdown, DSL, and MCP, fix the task, baseline snapshot, agent model, budget, and evaluation criteria before the run. Repeat in clean sessions. Count input, reused tokens, output, tool responses, and errors separately. Report the number of runs. Generalize savings only to comparable tasks. Send private source code to an external service only within the scope of the permission granted.
