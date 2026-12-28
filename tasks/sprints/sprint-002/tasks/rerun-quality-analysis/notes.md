# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Baseline

`data/eval/results/paired_20261227_153637.json` retrieval:
- specific recall 0.700, MRR 0.550
- vague recall 0.400, MRR 0.175
- gap recall 0.300, MRR 0.375
- vague misses included Sae-byeok, Il-nam, Mi-nyeo, In-ho

## Final retrieval

`data/eval/results/paired_sprint002_final_retrieval.json`:
- specific recall 1.000, precision 0.320, MRR 0.833
- vague recall 0.500, precision 0.140, MRR 0.208
- gap recall 0.500, MRR 0.625
- vague recall drops: 5

Vague recall and MRR improved versus baseline. Specific scores rose.

Remaining vague recall misses: Kang Sae-byeok, Oh Il-nam, Han Mi-nyeo, Hwang In-ho, 33rd Squid Game.

## Final full

`data/eval/results/paired_sprint002_final_full.json`:
- specific recall 1.000, MRR 0.767, faithfulness 8.800, relevance 8.800, completeness 9.100, key_fact_coverage 0.883
- vague recall 0.400, MRR 0.150, faithfulness 5.800, relevance 6.800, completeness 5.700, key_fact_coverage 0.483

Full-mode retrieval numbers differ from the retrieval-only rerun because rewrite and expansion use the LLM.

## Live questions

- `Who is the main character?` named Seong Gi-hun / Player 456 and sourced the Seong Gi-hun page.
- `Who is Seong Gi-hun?` first sentence named the main protagonist. Player 456 was not in the top-5 chunks.
- `What happens in the first game?` named Red Light, Green Light and the move/stop rule.

## Decision

Keep the sprint changes. Retrieval-mode vague metrics and live vague answers improved without collapsing specific answers.
