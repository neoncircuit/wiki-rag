# Review

Independent review of commit `7389a3b` against its parent `33c19cc`. The reviewer did not write the code. Product code at `HEAD` is identical to `7389a3b`; later commits change only `tasks/`.

**Date:** 2026-12-29
**Verdict:** `CHANGES REQUESTED`

## Verdict per task

A task gets `CHANGES REQUESTED` when it has a Blocking finding or an acceptance criterion that is not met. Warnings alone do not change a verdict.

| Task | Verdict | Reason |
| --- | --- | --- |
| newcomer-eval-set | `PASS` | All criteria are met and the baseline is reproducible. Findings 5 and 6 should be fixed before the set is used to judge sprint-004 work. |
| season-scope | `CHANGES REQUESTED` | Finding 1 (Blocking). Findings 2, 3 and 4 are regressions or gaps in the same task. |
| guided-clarification | `PASS` | All criteria are met. Finding 7 is a usability defect. |
| plain-language-answers | `CHANGES REQUESTED` | The faithfulness criterion (at least 9.0) is not met. The task record says so. It needs a waiver or a replacement measure from the user, not necessarily a code change. |
| rerun-model-comparison | `PASS` | Reported scores match the saved results, and the recommendation survives correction of the faults in findings 5 and 9. |

## Findings: Blocking and Warning

Paths are relative to `apps/backend-py/` unless they start with `tasks/`.

| # | Severity | Task | Location | Failing input and actual result | Suggested fix |
| --- | --- | --- | --- | --- | --- |
| 1 | Blocking | season-scope | `src/pipeline/rag_pipeline.py:275`, `src/pipeline/edition_scope.py:14` | "Who won the 2nd season?" is treated as an edition because `named_editions` returns `["2nd"]`, so season scoping is skipped. Live with `mistral`, three of three runs name Kim Jun-hee's baby, the winner of the 37th games. This breaks the constraint "do not report an edition's winner as the winner of an earlier season". "Who won the second season?" is scoped correctly. "1st season" and "3rd season" are also skipped; "the 3rd season" retrieves the page `3rd Squid Game` first. Any other ordinal does the same, for example "Who was the 2nd player to die in season 1?". `tests/test_season_scope.py:56` passes because it calls `named_seasons` directly. | Do not treat an ordinal followed by "season" as an edition, and let an explicit season win over an unrelated ordinal. Add a test through `RAGPipeline.query`. |
| 2 | Warning | season-scope | `src/pipeline/rag_pipeline.py:340`, `config/eval/squid_game_newcomer.jsonl:8` | "Is the old man in season 2?" regressed and this is not recorded. In the baseline, `mistral` was right in three of three runs (for example "Oh Il-nam ... is not present in Season 2") with `Oh Il-nam` ranked first. In all four later `mistral` result files it is wrong in 12 of 12 runs, and `Oh Il-nam` is no longer retrieved. The tightened scoring rule lowered the baseline from 1.00 to 0.33, which hid most of the drop. The notes list it only as a "remaining miss". | Keep the best normal results alongside the season pages. Record the regression. Planned task `fix-story-answers` covers the symptom. |
| 3 | Warning | season-scope | `src/pipeline/season_catalog.py:102`, `config/model_config.yaml:99` | Spin-off detection fails in both directions. "What was the challenge in season 2?" matches "the challenge" as a spin-off; three of three live runs describe the reality show. "Who won the reality TV show season 1?" does not match; three of three live runs answer Seong Gi-hun, and the prompt states that the question is not about a spin-off. | Match the title form, such as "The Challenge" with capitals or "Squid Game: The Challenge", and add the common "reality TV show" and "game show" wordings. Add both questions as tests. |
| 4 | Warning | season-scope | `src/pipeline/season_catalog.py:129` | "Is there going to be a season 4?" is mapped to season 3 and the prompt never says that season 4 does not exist. `mistral` claimed there will be a season 4 in 4 of 12 runs after the change, and in 0 of 3 baseline runs. The cause is likely but not proven. | When a requested season is not configured, add a note that the catalog has no such season. |
| 5 | Warning | newcomer-eval-set | `config/eval/squid_game_newcomer.jsonl:3,4,9,11,22,23` | Rules pass wrong answers. `season_start`: "I recommend watching Season 2 ... more games than the first season" passes (`qwen2.5:3b`, runs 1 and 3). `s4_exists`: "Yes, there will be a Season 4 ... this final season" passes (`mistral` run 2; `gemma3:4b` run 3 is similar). `last_season_date`: "came out on November 1, 2024. However, Season 3 ... June 27, 2025" passes. `s2_games`, `s2_plot` and `s3_games` pass when games from the other season are listed. See "Effect on scores". | Add `must_not_include` phrases for each case, for example "Hide and Seek" on `s2_games`, then rescore every saved file. Phrase rules must allow answers that say a game is not in the season. |
| 6 | Warning | newcomer-eval-set, season-scope | `config/eval/squid_game_newcomer.jsonl:8` | The tightened `s2_old_man` rule fails correct answers. "Oh Il-nam is a character from Season 1 ... deceased by the end of the season. There is no mention or indication that he appears in Season 2" scores 0. This one rule accounts for the whole fall in the "corrected" baseline (tune 0.509 to 0.474, tune season 0.333 to 0.259), so the reported improvement is overstated. | Accept these wordings and restate the baseline. |
| 7 | Warning | guided-clarification | `src/pipeline/clarification.py:19-28` | Clear questions are interrupted: "Does Gi-hun survive the final games?", "What is the final contest in the show?", "Who plays the winner of the previous games?", "Which season was the first one?". Equivalent ambiguous questions are missed: "Who won the first?", "Who won the 1st one?", "Who won the first Squid Game?". | Skip the question when it names a person or asks "which season". Handle "first" and "1st" the same way. |
| 8 | Warning | season-scope | `src/pipeline/season_catalog.py:27` | Lists and ranges are misread without any signal. "Who won seasons 1-3?" and "seasons 1 to 3" give only season 1. "What happens in the first two seasons?" and "Who won season-2?" give none. "In season 1, 3 people escaped" gives seasons 1 and 3. | Support ranges, "first N seasons" and a hyphen. Accept a comma list only after the plural "seasons". |
| 9 | Warning | rerun-model-comparison | `tasks/sprints/sprint-003/tasks/rerun-model-comparison/compare.py:32` | The unsupported-number count misses common wording. `qwen2.5:3b` answered "her player number being 102" for Han Mi-nyeo, whose number (212) was in the context; `invented` is empty. A second answer gives 112. Neither number is in its context. The count for `qwen2.5:3b` should be 4, not 2. A wider check found none for the other two models. | Allow words between "number" and the digits, or check every three-digit number in the answer. |
| 10 | Warning | rerun-model-comparison | `src/evaluation/judge.py:74,145` | The parser fix is partial. A fenced `{"score": "7"}`, `{"score": "8/10"}`, `**Score:** 7` and prose without a score all return 0, which is stored as a real score. `{"score": null}` raises `TypeError`. `compare.py` drops unparseable replies, but `analyze-quality` still averages them as 0. | Accept quoted and "n/10" values, and return "no score" instead of 0 when nothing can be read. |

## Findings: Notes

| # | Task | Location | Detail |
| --- | --- | --- | --- |
| 11 | season-scope | `src/pipeline/rag_pipeline.py:340` | "Expected pages were retrieved for every question" is close to true by construction. For 14 of 16 season questions, a page pinned by configuration is also an accepted `expected_sources` title. `source_hit` is 1.0 on `s2_old_man` although the page with the answer is missing. |
| 12 | season-scope | `src/pipeline/season_scope.py`, `config/model_config.yaml` | "Who won season 2?" is answered by configuration (`ends_before_winner`). The notes disclose this. No other configured text was found to state an evaluation answer. |
| 13 | newcomer-eval-set | `tests/test_clarification.py:75`, `config/model_config.yaml:99` | Holdout wording has entered development: the test asserts on holdout questions, and "reality show" is both a configured term and the wording of holdout question `challenge_s1_winner`. The holdout is no longer independent evidence. `fresh-holdout` is already planned. |
| 14 | plain-language-answers | `tasks/sprints/sprint-003/tasks/plain-language-answers/notes.md` | "Paired recall is unchanged at 1.000 and 0.933" does not match the only saved result after the change: `paired_full_after_plain_20261229.json` has vague recall 0.867 (`pair_sangwoo` missed). The later comparison supports 0.933 for `mistral` in all three runs, so this looks like run-to-run variation. The three-run faithfulness means (8.622 and 8.133) cannot be reproduced: one run of each is saved (8.400 and 8.067), and no paired run was found in MLflow. |
| 15 | plain-language-answers | `src/pipeline/plain_language.py:19` | The list note is added to "Name the creator of the show" and "List all games in season 2", telling the model to name every person. It is not added to "Who else died?" or "Who are the main characters?". The effect on answers was not measured. |
| 16 | guided-clarification | `src/pipeline/clarification.py:27` | The shared module contains the literal `squid` and assumes events are called "games". Show-specific wording belongs in per-wiki configuration. |
| 17 | rerun-model-comparison | `tasks/sprints/sprint-003/tasks/rerun-model-comparison/compare.py:145` | `rescore` does not update `mean_scores`. The saved `gemma3:4b` file says 0.828 there, while its questions average 0.860. The notes use the correct value. |
| 18 | season-scope | `src/indexing/vector_store.py` | `get_page_chunks` has no test of its own; the only test use is a mock. |
| 19 | newcomer-eval-set | `AGENTS.md:147` | The CLI command list omits `analyze-newcomers` (hard rule 16). |

## Effect on scores

The reviewer read the saved answers and removed clear false passes only. This is a manual judgement, not a rerun.

| Model | Reported, all 31 | Corrected, all 31 | Reported holdout | Corrected holdout |
| --- | --- | --- | --- | --- |
| `mistral` | 0.806 | 0.774 | 0.889 | 0.861 |
| `gemma3:4b` | 0.860 | 0.828 | 0.861 | 0.806 |
| `qwen2.5:3b` | 0.774 | 0.667 | 0.750 | 0.667 |

- Removed for `mistral`: `last_season_date` runs 1 and 2, `s4_exists` run 2.
- Removed for `gemma3:4b`: `s2_games` run 1, `s4_exists` run 3, `s3_games` run 1.
- Removed for `qwen2.5:3b`: `season_start` runs 1 and 3, `s2_plot` runs 1 to 3, `s2_games` runs 1 and 3, `challenge_s1_winner` run 1, `s3_games` runs 2 and 3.
- Keeping `mistral` remains reasonable. `qwen2.5:3b` is weaker than reported.
- For season-scope, tune season moves from 0.333 to about 0.593, instead of the reported 0.259 to 0.704. The criterion "improves on 0.333 in both splits" is still met.

## Confirmed

- Reported newcomer, faithfulness, key-fact and latency figures match the saved files. All seven cited MLflow runs exist, and the comparison runs match the reported scores.
- All configured pages and expected sources exist in the index.
- Wiki isolation holds: with two collections sharing a page title, `get_page_chunks` returned only the requested wiki's chunk, and a missing wiki raised `WikiRagError`. Wikis without a `series` section are unaffected.
- Live, "Who won season 1?" named Seong Gi-hun in three of three runs, and "Who dies in season 3?" did not present one name as the full answer.

## Residual risk

- Live checks used `mistral` only, three runs for each of nine questions. Other phrasings were checked by retrieval or by the pure functions.
- The judge's individual scores were not re-judged. The claim that 91 of 93 zero scores came from the parser could not be checked, because the original values were overwritten.
- Corrected scores depend on one reader's judgement of borderline answers.
- Agent mode, reranking and the `claude` provider were not tested with season scoping.
- `tasks/active/handoff.md` and `tasks/active/review.md` are tracked files outside any task folder. They were not reviewed.

## Verification run

Live checks used a scratch copy of the index and the local Ollama server. MLflow was only read.

```text
make test                                  452 passed, 1 skipped
make lint                                  ruff check, ruff format and eslint clean
pnpm --filter frontend-ts typecheck        clean
Pure-function probe, about 100 phrasings   findings 1, 3, 7, 8, 15
Metric recalculation from saved results    matches, except findings 14 and 17
Retrieval on a scratch index, 22 questions findings 1, 3
Live mistral, 9 questions x 3 runs         findings 1, 3, 7
Judge parser probe, 8 replies              finding 10
```
