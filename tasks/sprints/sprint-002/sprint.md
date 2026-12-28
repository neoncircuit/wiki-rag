# Sprint `sprint-002` Retrospective

**Dates:** 2026-12-27 → 2026-12-28 (planned end 2027-01-10)
**Goal:** Vague questions retrieve and answer as reliably as their specific counterparts.
**Outcome:** `partially-completed`

## Results

| Task | Status | Note |
| --- | --- | --- |
| fix-query-rewrite | done | Named questions skip rewrite; unusable rewrites fall back to the original. |
| resolve-vague-entities | done | Lexical expansion, evidence titles and constrained rewrite added. |
| retune-hybrid-weights | done | Vector and BM25 weights set to 1.0 / 1.0 from measured results. |
| tighten-answer-generation | done | Prompts require the asked fact first. |
| rerun-quality-analysis | done | Retrieval and full-mode results recorded against the baseline. |
| fix-remaining-vague-misses | carried-over | Criteria met, but review found that expansion drops season qualifiers. |

Paired results, ten pairs, retrieval mode:

| Metric | Baseline | Final |
| --- | --- | --- |
| Specific recall / MRR | 0.700 / 0.550 | 1.000 / 0.733 |
| Vague recall / MRR | 0.400 / 0.175 | 1.000 / 0.853 |

On the later fifteen-pair set, mistral full mode scored 1.000 specific and 0.933 vague recall.

## What Went Well

- Every retrieval change was measured against a recorded baseline.
- Specific questions improved alongside vague ones.

## What Could Be Improved

- No task was reviewed until sprint close. The review template defaults to `PASS`, so blank reviews looked approved.
- Expansion phrases were tuned on the evaluation questions, so vague recall overstates performance on new wording.
- Edition scoping and the model comparison were done without task folders.

## Lessons Learned

- Hold back evaluation questions that are never used for tuning → distilled to `docs/architecture.md`
- Query expansion must keep qualifiers such as season, edition and year → distilled to `docs/architecture.md`

## Velocity

- Planned: 5 tasks, plus 1 added
- Completed: 5 tasks
- Completion: 83%
- Carried over to: `sprint-003` (`season-scope`, `newcomer-eval-set`)

## Scope Changes

- `fix-remaining-vague-misses` added after the first rerun left vague recall at 0.500.
- Edition and year scoping, five edition question pairs, and a six-model comparison were added without task folders. `mistral` stayed the default.
- Closed early on 2026-12-28 when the user approved sprint-003.
