# End-to-end verification and release

[Choosing a method](index.md)

<a id="сквозной-поток-данных"></a>

## Tracing data across layers

When the screen and storage disagree, choose a scenario with a known outcome. Describe the user step, request and response versions, write and subsequent read separately. Connect them with a case ID and links. Identify what each transformation can lose.

For example, after an edit the detail card is correct but the list shows the old value. Compare the stored record, read response, cache key and rendered value. Identify the first boundary where they diverge. For a CJM discussion, the impact on the user suffices. Complete joint acceptance only after checking every affected boundary.

<a id="уровни-сквозной-проверки"></a>

## Levels of verification

When several layers change, map each risk to the narrowest check that can expose the defect. Supply different states to a component, compare both sides of a contract and test storage with an appropriate real engine on isolated data.

Keep an end-to-end check that exercises the actual critical integration. For example, a correct screen backed by two writes must fail the overall case. If only a simulated service is available, state which guarantee remains unverified.

<a id="переход-версий"></a>

## Version migration

For an incompatible change, separate schema expansion, backfilling existing data, switching reads and removing the old representation. For each step, specify which versions read and write, whether the step is reversible, how to check completeness and when to stop. Separate code deployment from feature activation.

On a copy, reproduce a write during the backfill and a restart partway through. Reconcile values, including new records when rolling back to the old version. Remove the old format only when no readers depend on it and the rollback window has closed. See the [recovery check](../practical-methods.md#migration-and-recovery).

<a id="выпуск-мобильного-приложения"></a>

## Mobile app release

For an app store update, account for older installed versions, the distribution channel, signing, availability of build symbols for crash analysis and local database compatibility. Distinguish halting distribution, remotely disabling a feature and releasing a fix.

On a test channel, compare a first launch with an upgrade that preserves existing data, including offline use. Before expanding the rollout, check crashes, hangs and completion of the main journey by version and device. Explain the threshold and what to do for devices that already received the faulty build.
