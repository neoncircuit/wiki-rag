# Scratchpad & Notes

## Results

MLflow run `f32fc3533ea14e9d98c9670b6d7eebd0`, `mistral`, three runs per question.

| Group | After season-scope | Now |
| --- | --- | --- |
| tune (19) | 0.667 | 0.772 |
| tune ambiguous (2) | 0.000 | 1.000 |
| holdout (12) | 0.806 | 0.833 |
| holdout ambiguous (1) | 0.000 | 1.000 |

## Observations

- The holdout question "Who won the previous games?" was known when the wording rules were written, so its pass is not independent evidence.
- Other questions moved by one run in three in both directions. Their code path is unchanged, so this is sampling variation.
- One "Who won season 2?" run was marked wrong for "has not been determined by the end of the season", which is correct. The rule now accepts that wording. The table keeps the logged scores; tune would be 0.789 under the new rule.
- The paired question "Who won that year's games?" expects the 33rd edition. Asking back is intended, so it stays the one vague recall miss.
