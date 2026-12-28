# Task: Explain wiki terms plainly

**Sprint:** `sprint-003`
**Created:** 2026-12-28

## Goal

Answers are understandable without knowing wiki terms, and partial lists are not presented as complete.

## Constraints & Context

- Changes belong in `prompt_templates.yaml` and evidence notes.
- Explanations must come from retrieved context or per-wiki configuration.
- Depends on `season-scope`.

## Acceptance Criteria

- [x] Live, "Who won season 1?" explains the 33rd Squid Game in a few words if it uses the term.
- [x] Live, "Who dies in season 3?" does not present one name as the full answer.
- [x] An offline test covers the prompt contract.
- [ ] Paired faithfulness for specific questions does not fall below 9.0 with the same judge as the 2026-12-28 run (9.2).
- [x] `make test` and `make lint` pass.

## Status

`review`

## Outcome

Answers explain glossary terms below the text, and questions asking for a list of people say when others may be missing. The faithfulness criterion was not met: 8.133 over three runs against a target of 9.0. The code without this change also missed it (8.622), and the measure itself is unreliable, as described in `notes.md`. Independent review is outstanding.
