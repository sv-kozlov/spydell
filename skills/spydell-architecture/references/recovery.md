# Verifying an architecture decision

Before dependent development starts, analyze each material risk against the scenario and the accepted requirement. Record the decision and a link to the check in the design. For specification-only work, return the analysis and experiment plan without running it.

## Invariant and recovery

State the initial condition, allowed outcome, and forbidden effect. Walk through the normal path, a halt during transfer of data ownership, a race, and recovery. Fill in one row per event as shown below. Identify where to verify the outcome independently after a failure.

In this example, the contract guarantees exactly one order per operation key `K`. The client retains the key until it receives an order number. The store saves the number and key together and enforces key uniqueness.

| Event | What the client knows | What the provider has stored | Allowed action and observation |
|---|---|---|---|
| Submission | Has K, no number | No order yet | Create the order and return the number after commit |
| Halt after commit but before the response | Outcome unknown | Order #1 with K | Query by K. The list shows one order |
| Two handlers accept retries concurrently | Reused K | Both inserts rejected because K must be unique | Both look up #1 by K and return it |
| Return after restart | Received #1 | One pair of K and #1 | Verify the number and order count with a separate read |

Try to break the invariant. If the key is written separately after the order, a halt between writes leaves an order without a key. A retry creates a second order. If no safeguard exists, send this sequence back to the architect before dependent development starts.

Use an isolated test environment with the project's actual data store. Halt the first handler immediately after commit and synchronize two retries at a barrier just before the write. After restart, compare responses, record count, and number of external effects with the contract. For an external effect, check the safeguard at the receiver. Row uniqueness covers only the write. Preserve the defect reproduction as an integration test.

## Recovery budget

If the decision depends on recovery time, find the agreed threshold, units,
source, and owner. Record the load, failure time, observable recovery signal,
measurement window, and stop conditions. Schedule an experiment in the test environment.
A diagram supports a latency hypothesis. Until the threshold is agreed, report only
the measurement and conditions. Leave budget compliance open.

For the order example, start with a clean test environment. When you detect the handler
halt, launch two concurrent retries with K. Use a monotonic clock to measure milliseconds
from detection until both numbers arrive and the verification read completes. Use one
such sequence as the window. Stop and investigate any duplicate, number mismatch, or
timeout. A fast response with a duplicate fails to demonstrate recovery. The measurement
excludes failure detection time. The service owner has yet to agree on a threshold in this example.

## Limits of the conclusions

Attach the subject's version, conditions, and source of observation to each conclusion. Here is a pre-test analysis.

| Subject | Supported conclusion | Remaining checks |
|---|---|---|
| Proposed design | The table shows how to handle a lost response | Does the chosen database save the key and order together? |
| Model | An arrow from the handler to the store shows the planned relationship | Actual call and atomicity |
| Experiment | The plan above tests one race in a test environment | Results are unavailable until execution. Conclusions then apply only to the tested conditions |
| Working build | The implementation remains unverified until tested | Repeat the path with the real client on the shared version and verify the effect |

For every assumption, identify the owner, consequences if wrong, response deadline, and limits of the conclusion. For example, the client owner checks whether K survives a restart before approving retries. Losing K can produce a duplicate, so the analysis covers only retries that retain K.
