# Task: Fix wrong story answers

**Sprint:** `sprint-004`
**Created:** 2026-12-29

## Goal

Questions about what happens to characters in a season are answered correctly.

## Constraints & Context

- All three compared models fail these, so the cause is likely retrieval rather than the model.
- Season pages have no plot section. The story is in `List of Squid Game episodes`, which the season scope does not fetch.
- "Old man" should resolve to Oh Il-nam in season questions too.
- Keep show-specific settings in per-wiki configuration, and do not configure answers.
- Depends on `fresh-holdout`.
- Found on 2026-12-29: "Who won season 3?" names Seong Gi-hun in most `mistral` runs. The winner is Kim Jun-hee's baby, and `37th Squid Game` was retrieved in the runs whose sources were checked.

## Acceptance Criteria

- [ ] "Who dies in season 3?" names Seong Gi-hun in at least two of three runs.
- [ ] "Is the old man in season 2?" does not say he takes part, in at least two of three runs.
- [ ] "Is the main guy still alive after season 3?" says he dies, in at least two of three runs.
- [ ] New `holdout` `answer_pass` improves on its baseline.
- [ ] Paired recall stays at 1.000 specific and at least 0.933 vague.
- [ ] `docs/architecture.md` is updated, and `make test` and `make lint` pass.

## Status

`todo`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
