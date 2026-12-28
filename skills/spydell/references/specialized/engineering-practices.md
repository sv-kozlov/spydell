# Engineering practices and review

[Choose a method](../methods/index.md)

The same feedback keeps recurring, or checks block a release for unclear reasons.

Distinguish blocking defects, recommendations, and questions. For a blocker, show the violated requirement, how to reproduce the issue, and what would clear it. For recurring issues, check whether you can automate the rule. For a temporary flag, specify the owner, removal condition, and behavior in both states.

**Check.** Run a known incorrect example and a correct one through the check. Verify that the mandatory rule distinguishes them, recommendations remain visible, and any exception has a rationale and a condition for reconsideration.

See [examples and counterexamples](examples/engineering-practices.md) from the source materials. Check assumptions and library versions against the project.
