# Task: Fix remaining vague misses

**Sprint:** `sprint-002`
**Created:** 2026-12-27

## Goal

The remaining vague paired questions retrieve their expected source pages without collapsing specific recall.

## Constraints & Context

- Previous sprint-002 retrieval baseline: specific recall 1.000 / MRR 0.833; vague recall 0.500 / MRR 0.208.
- Remaining vague misses: Kang Sae-byeok, Oh Il-nam, Han Mi-nyeo, Hwang In-ho, 33rd Squid Game.
- Wiki isolation stays on `wiki_id`.
- Tests stay offline and use fakes.
- Prefer general retrieval fixes over a large character synonym table.
- Do not git commit.

## Acceptance Criteria

- [x] Each remaining miss has a recorded diagnosis from live or BM25/hybrid retrieval, not invented scores.
- [x] Vague retrieval no longer mixes a noisy underspecified question with wiki-searchable lexical terms when those terms exist.
- [x] Harmful lexical expansions are replaced with wiki-attested terms, covered by unit tests.
- [x] History/Relationships subpages can promote the parent page within the same `wiki_id`.
- [x] `python apps/backend-py/main.py analyze-quality squid-game --mode retrieval` is rerun and compared with the previous baseline.
- [x] Live vague questions for the remaining misses are recorded.
- [x] Specific recall stays high.
- [x] `make test` and `make lint` pass.

## Plan

1. Diagnose each remaining miss with BM25, hybrid retrieval, and the current pipeline.
2. Retrieve lexical expansions as the primary query for underspecified questions.
3. Replace expansions that retrieve the wrong pages.
4. Follow `/History` and `/Relationships` hits back to the parent page.
5. Re-measure retrieval and live vague answers. Keep the change only if vague metrics or live misses improve.

## Status

`review`

## Outcome

Vague retrieval recovered the five remaining misses. Paired retrieval moved from vague recall 0.500 / MRR 0.208 to 1.000 / 0.853. Specific recall stayed 1.000. Live answers now name Kang Sae-byeok, Oh Il-nam, Han Mi-nyeo, and Hwang In-ho. `Who won that year's games?` retrieves `33rd Squid Game` but still answers from the higher-ranked 37th game page.
