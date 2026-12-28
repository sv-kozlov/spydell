# Reproducible training

[Choose a method](../methods/index.md)

You need to repeat an experiment, compare versions, or decide whether to release a model.

Record the code revision, data snapshot and splits, environment, parameters, randomness settings, and preprocessing steps. Save the results and their link to the model file. Separate tuning from final evaluation. Check performance by group, calibration when using probabilities, and performance relative to the baseline.

**Check.** Repeat the run from the saved description in a clean environment. State the acceptable variation and source of any discrepancy. The release decision must account for usage limits, an available previous version, and a [drift check](../methods/models.md).

See [examples and counterexamples](examples/training-pipelines-and-reproducibility.md) from the source materials. Check assumptions and library versions against the project.
