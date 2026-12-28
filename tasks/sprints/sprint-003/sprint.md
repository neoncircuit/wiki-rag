# Sprint `sprint-003` Retrospective

**Dates:** 2026-12-28 → 2026-12-29 (planned end 2027-01-11)
**Goal:** A user who has never seen the show can ask in everyday terms and get a correct answer, or a clarifying question that teaches them the options.
**Outcome:** `partially-completed`

All five tasks shipped, but none was independently reviewed and one acceptance criterion was missed.

## Results

| Task | Status | Note |
| --- | --- | --- |
| newcomer-eval-set | shipped, not reviewed | 31 questions with a held-back split, scored by fixed rules. |
| season-scope | shipped, not reviewed | Season questions use the main-series pages. |
| guided-clarification | shipped, not reviewed | Ambiguous questions list the seasons. |
| plain-language-answers | shipped, not reviewed | Terms are explained. The 9.0 faithfulness target was missed at 8.133. |
| rerun-model-comparison | shipped, not reviewed | No clear winner; `mistral` stays the default. |

Correct answers, `mistral`, three runs per question:

| Questions | Baseline | Final |
| --- | --- | --- |
| tune (19) | 0.474 | 0.754 |
| holdout (12) | 0.500 | 0.889 |
| tune season (9) | 0.259 | 0.667 |
| holdout season (7) | 0.333 | 0.810 |

Baselines use the corrected scoring rules. Paired recall stayed at 1.000 specific and 0.933 vague.

## What Went Well

- Held-back questions improved as much as the tuning questions.
- Reading passing answers exposed scoring rules that accepted wrong answers.
- Repeated runs stopped sampling noise from being reported as an effect.

## What Could Be Improved

- The work was merged without independent review.
- Two evaluation faults were found late: the judge sees only 200-character previews, and its score parser read some scores as 0.
- Scoring rules were corrected several times after results were seen.

## Lessons Learned

- Read passing answers, not only failures → distilled to `tasks/lessons.md` and `docs/architecture.md`
- Rescore the baseline when a rule changes → distilled to `tasks/lessons.md`

## Velocity

- Planned: 5 tasks
- Completed: 5 shipped, 0 reviewed
- Completion: 100% shipped
- Carried over to: `tasks/todo.md` (independent review, judge context, remaining wrong answers, agent mode)

## Scope Changes

- The judge score parser was fixed during `rerun-model-comparison`.
- The user asked for the work to be merged, then for the sprint to be closed, on 2026-12-29.
