# Task: Independently review sprint-003

**Sprint:** `sprint-004`
**Created:** 2026-12-29

## Goal

The five sprint-003 tasks, already on `master`, have a verdict from someone who did not write them.

## Constraints & Context

- The reviewer must not be the session that wrote the code.
- Code under review: commit `7389a3b`. Task records: `tasks/sprints/sprint-003/tasks/`.
- Closed sprints are not edited, so findings go in this folder.
- The review template defaults to `PASS`. Replace the verdict deliberately.

## Acceptance Criteria

- [x] `review.md` in this folder gives a verdict and findings for each of the five tasks.
- [x] Each finding has a severity and a location.
- [x] Blocking findings are fixed or listed as blockers in `current_sprint.md`.

## Status

`done`

## Outcome

Reviewed on 2026-12-29 by a separate AI agent that did not write the code. Overall verdict:
`CHANGES REQUESTED`, with one Blocking finding and nine Warnings in `review.md`.

The session that wrote the code briefed the reviewer and then checked its findings. It reproduced
finding 1 and both spin-off cases in finding 3 live (three of three runs each), and findings 4, 7, 8
and 10 at code level. Saved answers confirm findings 2 and 6, one missed number in finding 9, and
examples in finding 5. The corrected score table was not rechecked. No verdict was changed.

### Finding 1 fixed on 2026-12-30

An ordinal that counts seasons is no longer read as an edition. Beside a named season, 1st to 9th are
editions only if some ordinal describes the event, as in "33rd Squid Game". Larger ordinals are always
editions. The first version (`87d9d0d`) broke other questions; the correction passed an independent
review by a separate AI agent. See `fix-review.md`.

The table was measured on `87d9d0d`. The correction reads these two questions the same way.

| Question, `mistral`, ten runs | Before | After |
| --- | --- | --- |
| Who won the 2nd season? | 37th games winner given as the season's winner: 10 | Says no one has won by the end of season 2: 10. Four of these also name the later winner |
| Who won the 3rd season? | Winner of the unrelated 3rd games: 10 | Names the correct winner: 5, one of them also claiming Seong Gi-hun won. Wrongly names only Seong Gi-hun: 5 |

"Who won the 1st season?" named Seong Gi-hun in three of three runs after the fix. The season 3
error is a separate weakness: "Who won season 3?" and "Who won the third season?", which this fix does
not affect, were wrong in 17 of 20 runs. It is recorded in `fix-story-answers`. No question in either
evaluation file is read differently, so those scores were not rerun.

The nine Warnings are open, so the folder stays in `active/`.
