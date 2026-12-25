# S03 shared acceptance example

A person learns whether their record was saved after a disconnect. In this example, the journey owner, API owner, and service team use save contract v2. The shared check depends on both implementations using that version. In the project, link to the actual tasks and contract.

- **S03-F · Journey.** “Checking save status” → return to the person's own record after confirmation. Can the person leave while waiting, and where can they see the result later? Confirmation remains conditional until service behavior is known. Sample states suffice to check the screen.
- **S03-K · Contract.** In v2, one identifier links submission and retry. An unknown outcome leaves the record pending. Confirmation returns the saved record's identifier. Give both examples to the client and service teams.
- **S03-B · Service.** Check recovery after failure along the agreed path. Wait for the first attempt to finish and count records by identifier in the store itself. Repeat the submission with the same identifier.

For the shared check, reproduce both cases through the client and service. Check the contract versions on both sides and the actual build pair against the evidence.

| Disconnect | Before retry | After retry | Screen after confirmation |
|---|---:|---:|---|
| Before the write | 0 | 1 | Person's own record |
| After the write but before the response | 1 | 1 | Person's own record |

Two records violate S03-B and the shared criterion even if the screen looks correct. A v1 run leaves S03 on v2 unverified. Keep separate confirmations that remain current and identify the pair requiring a rerun.
