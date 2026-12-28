# System profile

Find the consumer or trigger, current contract version, and initial state. Define the observable effect and signs of failure. Choose checks based on consequences. If no person participates directly, explain why user QA does not apply in the project's designated plan. For acceptance, present system check results, including failure.

- **Service.** For an unchanged journey, test the existing client for success, error handling, and data compatibility. Observe the result at the consumer. Depending on risk, add checks for permissions, concurrency, timeouts, and load with an agreed threshold.
- **Queue or schedule.** Test redelivery and interruption after a partial write. After recovery, compare final state, number of external effects, and integrity with expectations. Correlate the failure with a log or metric.
- **Migration.** Before execution, confirm permissions, transition order, success and stop signals, and how to roll back or recover. Reproduce failure and recovery on an isolated copy. Check availability through the consumer and data preservation against the baseline, accounting for accepted changes. Configuration review confirms settings alone.
