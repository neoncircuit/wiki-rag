# Scratchpad & Notes

## Results

Three runs per question. The judge, `granite4.1:8b`, is not a candidate and saw the full text each model answered from.

| Metric | `mistral` | `qwen2.5:3b` | `gemma3:4b` |
| --- | --- | --- | --- |
| Correct, all 31 newcomer questions | 0.806 | 0.774 | 0.860 |
| Correct, holdout (12) | 0.889 | 0.750 | 0.861 |
| Correct, holdout season (7) | 0.810 | 0.762 | 0.810 |
| Correct, tune (19) | 0.754 | 0.789 | 0.860 |
| Faithfulness, newcomer | 8.179 | 7.928 | 8.452 |
| Faithfulness, paired specific | 8.578 | 8.705 | 8.711 |
| Faithfulness, paired vague | 9.214 | 9.048 | 9.048 |
| Key facts, paired specific | 0.874 | 0.833 | 0.933 |
| Unsupported player numbers | 0 | 2 | 0 |
| Median response time | 2.6 s | 1.8 s | 2.9 s |

MLflow runs: `d8ec50098c0c450d8d7219c3f8d422c3` (`mistral`), `43de6aa991bb4feb8265da03f3b6ddfc` (`qwen2.5:3b`), `ff8802394cce46d8b0d8b610674200b5` (`gemma3:4b`).

## Recommendation

Keep `mistral`. The gap to `gemma3:4b` is about one question and changes direction between `tune` and `holdout`. `qwen2.5:3b` is fastest but least accurate, and it once gave Seong Gi-hun the player number 091.

## Limits

- Prompts were developed against `mistral`, which may favour it.
- Holdout has 12 questions, so one question moves the score by about 8 points.
- Every model wrongly answers "Is the main guy still alive after season 3?" and "Is the old man in season 2?".
- The unsupported-number check misses a wrong number that appears elsewhere in the context.

## Corrections made during this task

- The judge score parser read `"score": 7` as 0 when the reply was fenced or cut off. This affected 91 of 93 zero scores. Fixed in `judge.py` with a test. The first three MLflow runs are tagged as superseded.
- Two answer rules were corrected and applied to all models: `s2_winner` rejected "has not yet been determined", and `s3_deaths` accepted answers that named no deaths.
- Saved results were rescored; no model was rerun.

## Reproduce

From `apps/backend-py`, for each model:

```bash
python ../../tasks/sprints/sprint-003/tasks/rerun-model-comparison/compare.py generate mistral
```

```bash
python ../../tasks/sprints/sprint-003/tasks/rerun-model-comparison/compare.py judge mistral
```
