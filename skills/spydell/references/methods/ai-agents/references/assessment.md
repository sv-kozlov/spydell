# AI agent feasibility assessment

## Level of work

- **Task** — one verifiable action.
- **Module** — a related group of tasks with a local result.
- **Process** — a repeatable sequence of modules.
- **Project** — integration of different modules with changing priorities.
- **Systems integration** — coordination of interdependent processes in a dynamic environment.

One successful task does not establish that a process or project can run autonomously.

## Agent characteristics

- **Environment** — terminal or code, API, browser, graphical interface, physical world.
- **Role** — assistant, executor, delegate, autonomous operator, coordinator of other agents.
- **Topology** — single agent, agent with subagents, heterogeneous system.
- **Horizon** — one session, one procedure or long-lived operation.
- **Oversight** — confirmation of each action, checkpoints, retrospective spot checks or incident response.

Describe the action space, constraints and how a human regains control before calling a system autonomous.

## Suitability gates

An adverse factor calls for less autonomy, a narrower task, stronger independent verification or a pilot. See [detailed/assessment-gates.md](detailed/assessment-gates.md) for the full list.

## Choosing an autonomy level

1. An assistant prepares options. A human acts.
2. The agent acts only after confirmation.
3. The agent acts between predefined checkpoints.
4. The agent runs a bounded process. A human conducts spot checks.
5. The agent works independently. A human intervenes when an incident occurs.

Increase autonomy only after the previous level proves reliable on representative data under near-production conditions. Specify criteria for promotion and automatic demotion.
