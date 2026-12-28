# ML problem framing and sampling

[Choose a method](../methods/index.md)

You need to decide whether a model helps and which data can demonstrate that.

Specify the decision, prediction time, unit of observation, horizon, and how to obtain the target value. Estimate the cost of each error type and define a baseline without a model. Describe data provenance, valid ranges, missing values, and labeling delays. Split by entity and time to reflect future use.

**Check.** Compare the baseline and candidate on identical inputs. Report performance across relevant groups, the proportion of unusable examples, and failure cases. If an important group lacks data, limit the scope of the conclusion. See [feature checks](../methods/models.md).

See [examples and counterexamples](examples/ml-problem-framing-and-data-design.md) from the source materials. Check assumptions and library versions against the project.
