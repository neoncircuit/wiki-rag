# Task: Rerun quality analysis

**Sprint:** `sprint-002`
**Created:** 2026-12-27

## Goal

Paired quality analysis is rerun after the sprint changes and compared with the 2026-12-27 baseline.

## Constraints & Context

- Baseline: `data/eval/results/paired_20261227_153637.json` with specific recall 0.700, vague recall 0.400, gap 0.300; specific MRR 0.550, vague MRR 0.175, gap 0.375.
- Run `python apps/backend-py/main.py analyze-quality squid-game --mode retrieval`.
- If Ollama generation is available, also run `--mode full` if it finishes in reasonable time; otherwise retrieval plus the live questions from earlier tasks.
- Compare against the baseline. Keep changes only if vague metrics improve or live vague answers clearly improve without wrecking specific answers.
- Do not invent scores. Do not git commit.

## Acceptance Criteria

- [x] `python apps/backend-py/main.py analyze-quality squid-game --mode retrieval` completes and writes a results JSON.
- [x] Notes record specific/vague recall, MRR, and gap versus the baseline file.
- [x] Full-mode analysis is run if Ollama generation finishes in reasonable time; otherwise notes record why it was skipped and the live question results are cited.
- [x] `make test` passes.
- [x] `make lint` passes.

## Plan

1. Run retrieval-mode paired analysis.
2. Run full-mode analysis if generation is available and timely.
3. Compare with the baseline and record leftover risks.

## Status

`review`

## Outcome

Retrieval-mode vague recall rose from 0.400 to 0.500 and vague MRR from 0.175 to 0.208. Specific recall rose from 0.700 to 1.000. Full-mode analysis completed. Changes were kept.
