# Features and model quality

[Choosing a method](index.md)

<a id="доступность-признаков"></a>

## Feature availability

For each feature, specify event time, arrival time and decision time. Reconstruct the row using only data known by decision time. First split the sample by independent entities or time, then fit transformations on the training portion of each split only.

Run the same raw examples through training preparation and production computation. Compare ordering, units, missing values and unknown categories. Add future data and check that past features stay unchanged. For multiple records per person, check for overlap between groups.

<a id="изменение-качества-модели"></a>

## Changes in model quality

After release, record the reference period and the data and model versions. For each segment, distinguish input schema errors, feature drift, the prediction distribution and performance on examples with known outcomes. Compare groups with the same delay before labels become available.

When a signal appears, first check the source, completeness and composition of the stream. Compare the current and previous versions on the same newly labeled examples. Define when to monitor, correct data, roll back or retrain. Without confirmed outcomes, state the limits of any conclusion about quality.
