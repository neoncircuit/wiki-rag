# Scratchpad & Notes

## Baseline, 2026-12-28

`mistral`, hybrid retrieval, top 5, three runs per question. MLflow run `df6c4d4353cf4b92ba28d1a17c6b5a8d`. Results file `data/eval/results/newcomer_baseline_20261228.json` (not tracked by git).

| Group | Questions | answer_pass | source_hit | avoided_source_cited |
| --- | --- | --- | --- | --- |
| tune | 19 | 0.509 | 0.882 | 0.228 |
| tune, season | 9 | 0.333 | 0.778 | 0.481 |
| holdout | 12 | 0.500 | 0.727 | 0.194 |
| holdout, season | 7 | 0.333 | 0.571 | 0.286 |

Ambiguous questions score 0 in both splits. No code sets `needs_clarification` yet, so this is expected until `guided-clarification`.

## Observations

- "What games are in the first season?" lists reality-show games such as Warships, although the right page ranks first.
- Season pages do not name a winner. "Who won season 1?" must be answered from the edition or character page.
- Season 2 has no winner; the 37th games continue into season 3.
- `source_hit` can be 1.0 while the answer is wrong, so judge progress by `answer_pass`.
- Answers vary between runs. One run is not enough to compare changes.

## Limits

- `must_include` checks wording, not full correctness. Some correct answers may fail and some weak ones may pass.
- Two scoring rules were corrected after a trial on `tune` questions and before the baseline: the doll question and the `[Sources: 1, 2]` citation style.
- With 12 holdout questions, one question moves the overall score by about 8 points.

## Correction

Three scoring rules were tightened during `season-scope`. Under the corrected rules the baseline is tune 0.474, tune season 0.259, holdout 0.500 and holdout season 0.333.
