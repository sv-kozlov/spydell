# Choosing a method

Choose a question that changes a decision or a check. Follow the link to the relevant section. If sufficient evidence already exists, use it. You can substitute or combine methods. Justify thresholds, tools and depth in terms of project conditions. Record the observation, limitation and conclusion in the current work product.

Keep the user journey separate in CJM and design discussions. For a contract, record the promise between parties. For a service, record the internal guarantee. Connect the affected parts through one end-to-end scenario and a shared acceptance criterion. Checking a boundary does not authorize implementation or test execution.

## Spydell methods

If the user names a method, start there. Otherwise, choose by task. Open only the relevant guide and the sections it requires. If the method does not apply, explain why and address the original question within scope. The method leaves the lead in charge and grants no permission to write or run an experiment.

| Method | When to use it and what to return | When to skip it |
|---|---|---|
| [TRIZ](triz/guide.md) | Improving one property degrades another. Preserve both requirements and propose testable options | Comparing existing options suffices |
| [Systems analysis](systems/guide.md) | Feedback, delays or cascades. Show model boundaries, scenarios and a point of intervention | Direct calculation or a linear list |
| [AI agent design](ai-agents/guide.md) | Decide whether an AI agent is needed, what permissions it needs and when it should stop. Compare with rules and human involvement | A factual question about AI |
| [Evaluating usefulness](evaluator/guide.md) | Plan a test or decide based on results. Compare useful work, reliability and total cost. Check for spurious improvement | Only a data extract is needed |
| [Editing](unslop/guide.md) | Improve or rewrite text for people, including a direct request to polish wording. Preserve facts, conditions and notation | Agent instructions or a review without edits |

## Applied methods

| Area | Method |
|---|---|
| User needs and release | [User needs research](product.md#user-needs-research) · [Testing a product hypothesis](product.md#testing-a-product-hypothesis) · [Decision after launch](product.md#decision-after-launch) |
| Product analytics | [Metric tree](metrics.md#metric-tree) · [Event quality](metrics.md#event-quality) · [Funnels and cohorts](metrics.md#funnels-and-cohorts) · [Comparing variants](metrics.md#comparing-variants) |
| Interface and user journey | [Accessibility and localization](client.md#accessibility-and-localization) · [Client state and the API](client.md#client-state-and-the-api) · [Diagnosing client failures](client.md#diagnosing-client-failures) · [Offline use](client.md#offline-use) |
| Contracts and data exchange | [API contract](contract.md#api-contract) · [Mapping between systems](contract.md#mapping-between-systems) · [Streaming events to the client](contract.md#streaming-events-to-the-client) |
| Data and services | [Data model](service.md#data-model) · [Data access](service.md#data-access) · [Event delivery](service.md#event-delivery) · [Service observability](service.md#service-observability) · [Service boundaries](service.md#service-boundaries) |
| End-to-end verification and release | [Tracing data across layers](delivery.md#tracing-data-across-layers) · [Levels of verification](delivery.md#levels-of-verification) · [Version migration](delivery.md#version-migration) · [Mobile app release](delivery.md#mobile-app-release) |
| Risk-based testing | [Consumer API testing](quality.md#consumer-api-testing) · [Exploratory testing session](quality.md#exploratory-testing-session) · [Load testing](quality.md#load-testing) |
| Incidents and technical debt | [Incident analysis](operations.md#incident-analysis) · [Cost of technical debt](operations.md#cost-of-technical-debt) |
| Features and model quality | [Feature availability](models.md#feature-availability) · [Changes in model quality](models.md#changes-in-model-quality) |

## Specialized references

Open only the reference you need. Code examples, templates and PRD tools are available separately. These references work without the original team structure or external plugins.

- [Service boundaries in Go and Python](../specialized/service-design.md) — choose package boundaries or examine a dependency of business logic on transport.
- [Service testing in Go and Python](../specialized/service-testing.md) — make tests reproducible when they rely on time, a database or an external service.
- [React component architecture](../specialized/frontend-architecture-and-component-design.md) — a feature change touches unrelated directories or screen state is hard to isolate.
- [Web performance](../specialized/web-performance-and-bundling.md) — a page loads, responds or stabilizes slowly.
- [TypeScript types and boundaries](../specialized/typescript-and-quality.md) — the shared API schema diverges from client types or a screen allows an impossible combination of states.
- [ML problem framing and sampling](../specialized/ml-problem-framing-and-data-design.md) — decide whether a model would help and which data could establish that.
- [Model serving](../specialized/model-serving-and-inference.md) — choose between a service request, batch computation and streaming data.
- [Reproducible training](../specialized/training-pipelines-and-reproducibility.md) — repeat an experiment, compare versions or decide whether to release a model.
- [Mobile networking](../specialized/api-integration-mobile.md) — several requests lose authorization or connectivity at the same time.
- [Mobile app lifecycle](../specialized/mobile-app-architecture.md) — a screen loses data after recreation or repeats an action on return.
- [Mobile app testing](../specialized/mobile-testing.md) — a risk depends on the device, operating system or resource consumption.
- [Product requirements document](../specialized/prd.md) — the project uses a PRD or you need to extract requirements from an existing PRD.
- [Engineering practices and review](../specialized/engineering-practices.md) — the same findings recur or checks block a release for unclear reasons.
