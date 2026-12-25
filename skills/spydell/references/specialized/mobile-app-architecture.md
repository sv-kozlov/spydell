# Mobile app lifecycle

[Choose a method](../methods/index.md)

A screen loses data after recreation or repeats an action on return.

Separate persistent data, screen state, and one-time effects. Identify the owner of each, when to cancel work, and how to restore navigation. For cross-platform code, check where shared logic ends and device permissions, navigation, and background restrictions begin.

**Check.** Exercise a deep link launch, rotation, backgrounding, process termination, and re-entry. Recheck access, verify that navigation does not repeat unnecessarily, and confirm that only permitted data persists.

See [examples and counterexamples](examples/mobile-app-architecture.md) from the source materials. Check assumptions and library versions against the project.
