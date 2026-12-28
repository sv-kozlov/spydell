# React component architecture

[Choose a method](../methods/index.md)

A feature change touches unrelated directories, or screen state is hard to isolate.

Trace one action from the component to the source. Group code that changes together, separate the module's public interface, and identify import cycles. Verify similar behavior before extracting shared code. Place state with the nearest owner capable of maintaining consistency.

**Check.** Change one scenario and see which modules had to change. Test the component in isolation using its accessible name and role. Justify added structural complexity by identifying a specific dependency conflict it resolved.

See [examples and counterexamples](examples/frontend-architecture-and-component-design.md) from the source materials. Check assumptions and library versions against the project.
