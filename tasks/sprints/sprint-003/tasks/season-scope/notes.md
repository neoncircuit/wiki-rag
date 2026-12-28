# Scratchpad & Notes

## Results

MLflow run `4d16e805e1dd4f3c956cefb4a8a9a486`. The baseline was rescored with the corrected rules.

| Group | Baseline | After |
| --- | --- | --- |
| tune (19) | 0.474 | 0.667 |
| tune season (9) | 0.259 | 0.704 |
| holdout (12) | 0.500 | 0.806 |
| holdout season (7) | 0.333 | 0.810 |

## Observations

- Three scoring rules were too loose and passed wrong answers: `s2_winner`, `s2_old_man` and `s3_lead_alive`. They were tightened during this task. The stored baseline JSON and its MLflow run keep the original scores (tune 0.509, tune season 0.333).
- "Who won season 2?" is answered from configuration (`ends_before_winner`), because no wiki page states it. That question does not measure retrieval.
- Holdout answers were read once, after tuning stopped, to check for false passes. No change was made from them.
- `spin_off_terms` was narrowed after the measured run. No evaluation question mentions America.

## Attempted Approaches

- A descriptive note that season 2 ends before anyone wins did not stop the model naming Player 222. An explicit instruction did.

## Remaining misses

| Question | Problem |
| --- | --- |
| Who dies in season 3? | Names one minor player; the season page has no plot section |
| Is the old man in season 2? | Says yes; "old man" is not resolved to Oh Il-nam |
| What happened in season 2? | Often lists production facts instead of the story |
| Is the main guy still alive after season 3? | Wrong in two of three runs |
| Is there going to be a season 4? | Wrong or unclear in two of three runs |
