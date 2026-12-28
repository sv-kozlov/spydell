# Service boundaries in Go and Python

[Choose a method](../methods/index.md)

You are choosing package boundaries or examining how business logic depends on transport.

Start with an operation and the smallest interface it needs. In Go, check import direction, context propagation, and error mapping at the transport boundary. In Python, separate input validation from the domain model. Define lifetimes for the network client, connections, and background tasks.

**Check.** Call the same operation without HTTP, then interrupt a request and stop the process. Show that resource cleanup completes, cancellation does not turn into success, and internal errors receive handling before they reach callers.

See [examples and counterexamples](examples/service-design.md) from the source materials. Check assumptions and library versions against the project.
