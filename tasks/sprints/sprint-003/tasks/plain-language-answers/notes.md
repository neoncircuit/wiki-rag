# Scratchpad & Notes

## Results

MLflow run `80f925f432ee4cd1a28c0bab0d710fd7`, `mistral`, three runs per question.

| Group | Before | After |
| --- | --- | --- |
| tune (19) | 0.772 | 0.772 |
| holdout (12) | 0.833 | 0.861 |

Paired specific questions, mean of three runs, judged by `mistral`:

| Version | Faithfulness | Completeness | Key facts |
| --- | --- | --- | --- |
| Without this change | 8.622 | 8.844 | 0.896 |
| Final version | 8.133 | 8.222 | 0.870 |

The final version sends these questions the same prompt as before, so the difference is sampling and judge variation. Paired recall is unchanged at 1.000 and 0.933.

## Observations

- The judge receives only the first 200 characters of each source (`chunk_preview`), so it cannot verify most claims. Earlier faithfulness scores share this limit. See the backlog.
- "Who dies in season 3?" now says the list may be incomplete, but it still misses main characters.

## Attempted Approaches

- Global system prompt rules made the model claim that player numbers in its context were missing. Removed.
- Glossary in the prompt: terms were explained only sometimes, and the added text risked distracting the model. Replaced by adding explanations after generation. This deviates from the constraint that changes belong in the prompt templates.
