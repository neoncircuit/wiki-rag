# Task: Retune hybrid weights

**Sprint:** `sprint-002`
**Created:** 2026-12-27

## Goal

Squid-game hybrid weights are chosen from measured paired retrieval, not from an untested BM25-only default.

## Constraints & Context

- Current squid-game weights are `vector_w=0.0`, `bm25_w=1.0`.
- Measure retrieval with current BM25-only weights versus mixed weights, at least on the paired dataset retrieval mode.
- Change squid-game weights only if vague recall/MRR improve or stay equal while specific scores do not collapse.
- Record the numbers in the task notes. Do not invent scores.
- Do not git commit.

## Acceptance Criteria

- [x] Paired retrieval is measured with the current BM25-only squid-game weights.
- [x] Paired retrieval is measured with at least one mixed-weight configuration.
- [x] Notes record specific and vague recall and MRR for each measured configuration.
- [x] `apps/backend-py/config/model_config.yaml` squid-game weights change only if vague recall/MRR improve or stay equal and specific scores do not collapse.
- [x] Docs mention the chosen squid-game hybrid weights if they change.

## Plan

1. Run paired retrieval analysis with current weights, or reuse a just-measured current-weight run if rewrite/entity changes already landed.
2. Measure at least one mixed-weight configuration.
3. Keep or change squid-game weights from the recorded numbers.
4. Update docs if the weights change.

## Status

`review`

## Outcome

Measured BM25-only and equal mixed weights after rewrite/entity changes. Kept `vector_weight=1.0` and `bm25_weight=1.0` because vague recall/MRR and specific scores improved versus the BM25-only run.
