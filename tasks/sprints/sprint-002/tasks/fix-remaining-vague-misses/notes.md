# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

Previous retrieval baseline `paired_sprint002_final_retrieval.json`:
- specific recall 1.000, MRR 0.833
- vague recall 0.500, MRR 0.208
- remaining misses: Kang Sae-byeok, Oh Il-nam, Han Mi-nyeo, Hwang In-ho, 33rd Squid Game

Live diagnosis before the change:
- `Who is the girl who defected?` retrieved North Korea / Pink Guards. `defector` alone ranked Kang Sae-byeok first, but mixing the vague question plus LLM paraphrases dropped it.
- `Who was the old man?` BM25 already ranked Oh Il-nam highly. The expansion `elderly player` retrieved numbered players and pushed Oh Il-nam out.
- `Who was the loud woman in the games?` never retrieved Han Mi-nyeo. The wiki page does not say "loud"; it does say "obnoxious".
- `Who is the masked guy in charge?` expansions `masked leader` / `leader` missed. `Front Man` retrieved `Hwang In-ho/History`, not the parent page.
- `Who won that year's games?` had no expansion and retrieved 3rd/37th game pages.

After the change, retrieval-only paired analysis `paired_sprint002_remaining_misses_retrieval.json`:
- specific recall 1.000, MRR 0.733
- vague recall 1.000, MRR 0.853
- vague recall drops: 0

Live answers after the change:
- `Who is the girl who defected?` named Kang Sae-byeok; source 1 was Kang Sae-byeok.
- `Who was the old man?` named Oh Il-nam / Player 001; source 1 was Oh Il-nam.
- `Who was the loud woman in the games?` named Han Mi-nyeo / Player 212; source 1 was Han Mi-nyeo.
- `Who is the masked guy in charge?` named Hwang In-ho / Front Man; source 1 was Hwang In-ho.
- `Who won that year's games?` retrieved 33rd Squid Game at source 3, but the answer named the 37th winner.
- Previous wins still held: `Who is the main character?` named Seong Gi-hun; `What happens in the first game?` named Red Light, Green Light.

## Attempted Approaches

- Blind parent promotion from any `/` subpage pulled `222` and list pages and wrecked earlier wins.
- Mixing lexical terms with the original vague question and LLM paraphrases kept Sae-byeok and 33rd out of the top 5.
- Title follow-up on generic token overlap (`game`) replaced `Red Light, Green Light (game)` with History pages. Phrase overlap on the expansion term fixed that.

## Blockers / Questions

- `Who won that year's games?` now retrieves `33rd Squid Game` at rank 3, but the live answer still names the 37th winner because that page ranks first. Hardcoding `33rd` into the expansion would leak the eval answer.

## References

- `apps/backend-py/src/retrieval/lexical_expand.py`
- `apps/backend-py/src/pipeline/query_retrieval.py`
- `apps/backend-py/src/pipeline/subpage_parents.py`
- `data/eval/results/paired_sprint002_remaining_misses_retrieval.json`
