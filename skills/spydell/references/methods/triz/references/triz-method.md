# Spydell TRIZ method

## 1. Mini-problem and constraints

- The system and its main useful function.
- The goal in measurable terms and the current result.
- What must remain unchanged (equipment, external services, contracts, positioning, regulations). Treat these as hard boundaries.
- The current trade-off, which parameter it sacrifices and why that matters.

Frame the mini-problem as “Achieve <goal> with minimal change to the system while preserving <constraints>”.

### Cause and effect chain of drawbacks

Use this when the problem is stated as a symptom. Start with the target drawback and ask “Why does this happen?” until you reach a cause that cannot or need not be analyzed further, such as a physical limit, external constraint or decision outside the scope.

- Explicitly distinguish AND links (the drawback requires all causes together) from OR links (any cause suffices). Breaking one AND branch removes the drawback. For OR, address every branch.
- For each cause, note whether data confirms it and whether you can change it within scope.
- The key drawback is the changeable cause that affects the largest part of the chain. If removing it directly degrades another property, that is the technical contradiction for the next step. Otherwise, state that the problem can be solved without TRIZ.

```text
symptom
└─ cause A (OR)
   ├─ cause A1 — confirmed, changeable → candidate
   └─ cause A2 (AND) — hypothesis
      ├─ …
```

## 2. Resources

Search for resources before generating ideas. Include harmful factors as potential resources.

| Type | What to look for |
| --- | --- |
| Information | data already collected, state flags, timestamps, logs, signal quality, user history, archives |
| Time | time before the operation (preparation), pauses, time afterward (further computation, refinement), parallel intervals |
| Space | other layers, channels, devices, client/server, cache |
| Function | a subsystem that already performs a similar function, a byproduct of existing processing |
| Supersystem | users and their actions, other users, external services, organizational process |
| Harmful factors | noise, artifacts, failures and delays as sources of information about state |

### System operator

Check the coverage of the resource search and problem definition. Fill each cell briefly. An empty cell marks a place nobody searched.

| | Before the operation (past) | During (present) | After the operation (future) |
| --- | --- | --- | --- |
| Supersystem | environment, user and prior processes | surroundings, other systems, people | what happens to the result next |
| System | preparation, previous generation | current operation | further computation, storage, next generation |
| Subsystem | prior state of components and data | components, signals, flags | what remains in components and logs |

## 3. IFR

Use the formula “X **itself** delivers Y without degrading Z or complicating the system”. Where possible, choose an existing resource for X. Then ask what prevents the ideal final result (IFR) and what smallest step toward it is possible.

## 4. Contradictions

- **Administrative** — “We need to improve this but do not know how.” Translate it into a technical contradiction before trying to solve it.
- **Technical** — “If A, then B improves but C deteriorates.” Formulate a TC1/TC2 pair with opposite states of the element.
- **Physical** — “Element E in the operating zone at the operating time must be P (for B) and non-P (for C).” A good statement identifies a specific element, property and moment.

For software and data, the operating zone is the component, call, buffer, channel or data region where the conflict arises. The operating time is the cycle, request, batch or pipeline phase that requires both sides.

Common mistakes include conflicting wishes without a mechanism, too broad an element (“system”, “process”), missing operating time and a physical metaphor in place of a real property (“the data must be heavy and light”). If no real property emerges, stop at a sharply defined technical contradiction involving a specific component.

## 5. Separation principles

| Separation | Question | Examples in software and data |
| --- | --- | --- |
| In time | Can we have P at one moment and non-P at another? | accumulation in place of continuous operation, preliminary and refined results, lazy evaluation, advance preparation |
| In space | Can we have P in one location and non-P in another? | different layers, channels or stores, some data on the client and some on the server |
| By condition | Can we have P under one condition and non-P under another? | adaptive threshold, modes based on input quality, different paths for different users |
| Between levels | Can the whole have P and a part (or the supersystem) have non-P? | an aggregate of short segments, a pool across sessions, a group norm with a personal adjustment |

## 6. Transfer from other fields

Use function-oriented search. A solution often already exists where the same function is central.

1. Express the function generally as verb + object + condition, without terms specific to your industry (“keep a data stream complete when packets are lost”, “distinguish reliable results from unreliable ones over a short observation period”).
2. Find 2–3 leading fields where people have performed this function at scale for a long time (telecommunications, distributed systems, metrology, finance, aviation, games, medicine, logistics).
3. List their mechanisms and the conditions each requires.
4. Transfer the mechanism and check which condition from the other field fails here. That is the transfer risk.
5. Confirm the mechanism’s existence and parameters through `research` or documents. Until then, treat the analogy as a hypothesis.

## 7. Exploring inventive principles

After separation, use these principles to explore directions you missed. The table interprets them for software, data and services.

| № | Principle | Interpretation |
| --- | --- | --- |
| 1 | Segmentation | segments, chunks, small steps, independent parts |
| 2 | Taking out | move the interfering part to another process, layer or time |
| 3 | Local quality | apply different rules to different data regions or users |
| 4 | Asymmetry | use different schemes for different flow directions or data subsets |
| 10 | Preliminary action | prepare in advance with readiness checks, warm-up or precomputation |
| 11 | Beforehand cushioning | fallback path, buffer, graceful degradation in place of failure |
| 13 | The other way round | work with dirty data while awaiting clean data, switch from client push to server pull |
| 15 | Dynamics | adaptive duration, threshold or frequency |
| 16 | Partial or excessive action | compute extra results and discard the worst, show a partial result |
| 22 | Turn harm into benefit | use artifacts and failures as signs of state or quality |
| 23 | Feedback | show progress and quality during operation, stop when a criterion is met |
| 24 | Intermediary | intermediate model, calibration, proxy metric |
| 25 | Self-service | the system determines sufficiency or quality itself |
| 26 | Copying | use archives, simulation or synthetic variants for verification |
| 27 | Cheap short-lived objects | disposable prototype, temporary proxy, throwaway experiment |
| 28 | Mechanics substitution | replace a manual or rigid rule with computation or a model |
| 35 | Parameter changes | change the counting unit (usable seconds in place of elapsed time), scale or window |

Altshuller’s matrix draws on mechanical patents. Its cells are often irrelevant to software. If you use it, identify the cell and keep the output separate from evidence supporting an idea.

## 8. Domain fact check

Use this table for each retained concept.

| Claim | Source or basis | Status | What changes if false |
| --- | --- | --- | --- |

Use the statuses confirmed (by a project document, supplied material or `research`), corrected, hypothesis (with a verification plan) and withdrawn. Model memory can substantiate only widely known mathematical and engineering facts. Treat any other unsourced claim as a hypothesis. Only code in the current revision, cited by file and line, can confirm a code claim (“the handler is unregistered”, “the field is unused”). Documentation alone is insufficient. Pay particular attention to physical and statistical limits (resolution, minimum duration, sample size), method and standard requirements, external device and API behavior, regulatory constraints and positioning constraints. Make absolute promises conditional.

## 9. Reality check

`hypothesis → metric and threshold (before the experiment) → experiment on existing data → accept / revise / discard`.

Set the threshold in advance. Choosing it after seeing the result fits it to the outcome.

Before changing the contract, prefer an experiment on archived data, a simulation with injected distortions or an A/B test on a small share of users.
