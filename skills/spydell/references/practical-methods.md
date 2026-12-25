# How to check a decision before handoff

Choose a section based on a question that could change the decision. One counterexample may suffice. Keep the outcome alongside the requirement, case or check. Do not create a document or convene a team just to use this reference.

| Unknown | Technique |
|---|---|
| Is the feature needed and how can we measure impact? | [Checking usefulness](#checking-usefulness) |
| What will users see on failure? | [User journey](#user-journey) |
| What should the frontend team receive? | [Interface](#interface) |
| How can parties agree on data across versions? | [Contract](#contract) |
| How can we prove integrity after redelivery? | [Service](#service) |
| What happens during a version switch? | [Migration and recovery](#migration-and-recovery) |
| Where could a critical defect go unnoticed? | [Verifying the outcome](#verifying-the-outcome) |
| What happens offline or when model data changes? | [Special cases](#special-cases) |

For more detailed techniques and specialized references, see the [method index](methods/index.md). For exchanges between systems, see [contracts](methods/contract.md). For storage and delivery, see [data and services](methods/service.md).

## Checking usefulness

Separate the observation, cause and proposed solution. If people leave a page after submission, first check whether they received the expected outcome another way. Interviews test an assumption about a need. A prototype tests whether people understand an action. Measuring on production data requires separate justification and access.

Ask which decision the metric will change. Record the event, counting unit, denominator, window, exclusions and sign of deterioration alongside the target metric. Check one ordinary case, a retry and a lost event. Compare groups with comparable observation periods.

For example, one hundred people started a submission. The log shows 95 success events, five of which repeat confirmations of the same operations. If each person performed one operation, success is confirmed for 90 people. Check separately for duplicates on the receiving side. A higher event count alone cannot establish benefit.

## User journey

Take one role and one complete journey. Identify an observable difficulty in the current state. For the target state, describe how the person will know they reached their goal. For a disconnection, trace the path from the last understandable state back to the result. Ask where the person can go, what will persist and when it is safe to return.

For example, in one CJM segment, there is no confirmation after submission. The person wants to know whether the record was saved. Discuss staying on the screen until a response arrives or leaving and seeing the result in a list. The owner decides if this introduces a new product rule.

The discussion must cover only the visible consequence of the constraint. Leave retry handling to the service discussion. For research and comparison of options, use [UX methods](ux-methods.md).

<a id="интерфейс"></a>

## Interface

For each changed transition, map the action, component state, permitted actions and exit. Check that users can distinguish empty results, loading, lack of access, partial data, errors and unknown outcomes wherever these states are possible. If two states look identical but retrying is unsafe in one, flag the conflict before handoff.

In a form, check where focus returns after an error, which valid values persist and how to correct one field without retyping the others. Test keyboard use, text enlargement and long labels. When changing a theme or variant, preserve the token’s purpose and check related uses. For sources and the handoff format, see the [design rules](ux-design.md).

## Contract

Construct a minimal example where two parties could interpret the contract differently. Agree on the initiator, permissions, units, missing values, errors and allowed retries. For a disputed rule, show one valid and one invalid input. See the decision table in [refinement methods](planning-methods.md#requirements-and-rules).

| Version pair | Check |
|---|---|
| Old consumer and old provider | Save a control request and the observable effect |
| Old consumer and new provider | Repeat the request without new fields and check how the old consumer interprets the response |
| New consumer and old provider | Check the stated upgrade order and whether rollback is possible |
| Both sides updated | Test the new variant, failure and retry after a lost response |

Test only supported combinations. Justify exclusions. An unknown version remains a gap. For OpenAPI, locate the authoritative source and compare the example with a real request. For Protobuf, compare an old message with how the new version reads it, including field numbers, presence and defaults. Check JSON and the generated interface separately when used. An unchanged field type cannot prevent a switch from seconds to milliseconds. Base the condition for ending support on consumer data and the owner’s decision.

## Service

Define a domain invariant. For example, one accepted operation produces one record. Consider a failure before and after each durable effect. For each case, identify who retries, how to distinguish a new operation from a retry and which authorized boundary allows you to verify the result.

| Failure point | Expected observation |
|---|---|
| Before the write | Exactly one record appears after successful recovery and a permitted retry |
| After the write, before the response arrives | Retrying creates no second record |
| After the write, before event delivery | Evidence establishes the outcome for the recipient, including possible redelivery |
| Two identical requests at once | One operation produces no duplicate effect and responses comply with the contract |

If the identifier matches but the content differs, clarify the conflict rule before testing. The project chooses the storage and delivery mechanisms. For observation, linking the attempt to the outcome suffices. Keep personal data and secrets private.

## Migration and recovery

Identify the last state from which you can still reverse the migration. Specify which pair of versions operates during migration and what happens to data written by the new version. If the old code can no longer read it, rolling back the version alone cannot demonstrate recovery.

For a risky migration, define an observable stop signal, an owner, a recovery method and a subsequent integrity check. Verify on an authorized copy or mark it unverified. After an incident, distinguish the initial failure, the reason it spread and the reason detection was late. For each accepted fix, name an observation that would show it is insufficient.

## Verifying the outcome

First choose a defect that would be costly to miss. Show how the current check could pass while that defect remains. Add the missing observable outcome. For load testing, specify the request model, duration, initial state and source of the threshold. Distinguish a single peak, queue buildup and recovery after removing the load.

For example, in joint acceptance, the owner sees one result after a retry. The reviewer reconciles three pieces of evidence for the same case — the visible outcome, both parties’ interpretation of the response and the actual number of records. A duplicate record disproves success even if the screen text is correct.

For handoff, provide a link to the result, input versions, the remaining assumption and the decision it constrains. For a defect, record a minimal example, expected and actual behavior, version, impact and retest. See [wave review](wave-review.md) for the general acceptance procedure.

## Special cases

**Mobile client.** On a copy, interrupt the scenario after a local save and before server confirmation. Test restart, reconnection and account switching. A pending operation must never silently pass to another user. Check how a person distinguishes local storage from confirmed submission.

**Models and data.** Record the dataset version, split by independent entities or time, preprocessing, model version and baseline. Check that dependent observations do not overlap between training and evaluation. Compare options on the same inputs, including failure cases. A change in the input distribution warrants checking quality on new examples. By itself, it cannot establish a decline in quality.
