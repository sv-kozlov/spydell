# Work profiles

State the outcome, who receives it, what changes and where the assignment ends. Select a profile by the consequences of the change, regardless of repository, depth or stage. Open only the relevant branches.

- [User](profiles-user.md) — a person interacts with the product, including conversations without a screen.
- [System](profiles-system.md) — a service, handler or infrastructure changes behavior. Check internal functionality here when there are no new external commitments.
- [Contract](profiles-contract.md) — the interface itself is the deliverable, external commitments change, participants can upgrade independently or a compatibility decision is needed.

Carry sources, versions and criteria through each stage for every profile. During exploration, establish the facts and identify pending decisions. When specifying the work, choose checks by risk before technical design and prepare only the requested material. Implement only the assigned part. During verification, compare conditions with observations on the required version. A profile grants no authority to take the next action.

Use [document profiles](profiles-documents.md) for content and [project rules](artifacts.md) for placement.
For questions about boundaries, changes to responsibilities or connections, or checks on constraints, you must consult [spydell-architecture](../../spydell-architecture/SKILL.md) within the same scenario and action. For one request, the relevant boundary might be the endpoint a screen calls, the route through a gateway or a public operation.

## One outcome across multiple profiles

In the existing overview, link the parts and identify their owners, what the boundary means, the contract version both sides use, the integration dependency and the shared criterion. A reply is enough for a short task. Across repositories, follow the [coordination rules](multi-repo.md).

Keep discussions, sections and tasks separate. Agree with the journey owner on what the user sees and can do. Explain a technical constraint through its consequences and link to it. Use the accepted journey when working with the service owner. Agree on the format and each party's obligations in the contract. When assigned only one part, state assumptions about adjacent work without creating tasks for it.

For acceptance, check each part and the combined outcome on the agreed versions. If the combined scenario fails or remains unverified, show the related tasks and the unmet condition or evidence gap. Keep independent confirmations. See [example S03](profiles-s03.md).

## Changes in scope or session

Keep links to accepted materials in the current overview or reply. When resuming, use them to recover each part's profile, latest agreement, version, outstanding checks and next decision. Check these against the current assignment. When new facts emerge, explain the change of scope and reconsider only the decisions and checks that depend on those facts. Explain any steps you remove. Preserve approved materials and the compatibility check.

For example, a service analysis reveals a delay in confirmation. Flag the dependency on the user profile. Through the lead, ask the owner to decide which actions are available while waiting. Keep the affected part open pending that decision. Resume at this decision in the next session.
