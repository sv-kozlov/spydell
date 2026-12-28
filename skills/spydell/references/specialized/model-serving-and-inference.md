# Model serving and inference

[Choose a method](../methods/index.md)

You are choosing between a service request, batch processing, and streaming.

Specify latency, volume, freshness, and availability constraints. Version inputs, transformations, model, and output together. For a service, check loading and warm-up. For batches, check resumption and partial results. For streams, check late and duplicate data. Define failure behavior.

**Check.** Compare the export with the source model on a fixed dataset within the specified tolerance. Reproduce unavailability, an incorrect schema, and a timeout. Check that the failure is visible and the previous compatible set can be restored.

See [examples and counterexamples](examples/model-serving-and-inference.md) from the source materials. Check assumptions and library versions against the project.
