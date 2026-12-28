# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Measurements

All runs used `python apps/backend-py/main.py analyze-quality squid-game --mode retrieval` after rewrite and vague-entity changes.

Original baseline `data/eval/results/paired_20261227_153637.json` (BM25-only, before sprint-002 code):
- specific recall 0.700, MRR 0.550
- vague recall 0.400, MRR 0.175

BM25-only after rewrite/entity changes, `data/eval/results/paired_bm25_only_after_rewrite.json`:
- specific recall 0.800, precision 0.260, MRR 0.725
- vague recall 0.300, precision 0.080, MRR 0.133
- gap recall 0.500, MRR 0.592
- vague recall drops: 5

Mixed weights `vector_weight=1.0`, `bm25_weight=1.0`, `data/eval/results/paired_mixed_1_1.json`:
- specific recall 1.000, precision 0.340, MRR 0.800
- vague recall 0.400, precision 0.100, MRR 0.200
- gap recall 0.600, MRR 0.600
- vague recall drops: 6

## Decision

Keep mixed 1.0 / 1.0. Versus the BM25-only run after the same code changes, vague recall and MRR improved and specific scores rose. Versus the original baseline, vague recall stayed equal, vague MRR improved, and specific scores rose.

## Remaining misses with mixed weights

Vague recall still 0 for: Kang Sae-byeok, Han Mi-nyeo, Hwang In-ho, Red Light Green Light first-game phrasing, Season 1, 33rd Squid Game.

## References

- `apps/backend-py/config/model_config.yaml`
