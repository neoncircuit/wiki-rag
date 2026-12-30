# Review of the "2nd season" fix

Independent review of commit `87d9d0d` against `e2d70ce`, by a separate AI agent that did not write
the code. Cursor Bugbot reported findings 1 and 2 separately on the pull request.

**Date:** 2026-12-29
**Verdict:** `CHANGES REQUESTED` for `87d9d0d`; `PASS` for the correction (2026-12-30, see "Rechecks")

The reported bug is fixed, but some questions that name an edition became worse.

| # | Severity | Location | Finding | Suggested fix |
| --- | --- | --- | --- | --- |
| 1 | Blocking | `apps/backend-py/src/pipeline/edition_scope.py:57` | A bare edition is dropped when the question says "season" without a number, so no scoping applies. "Which season shows the 33rd?" no longer retrieves `33rd Squid Game` reliably. | Restrict ordinals only when a season is actually named. Otherwise drop only those that count seasons. |
| 2 | Warning | `apps/backend-py/src/pipeline/edition_scope.py:18` | Only the last edition of a pair is kept: "the 33rd and 37th games" gives `37th`. | Let joined ordinals share the event word. "33rd differ from the 37th Squid Game in season 2" needs its own rule. |
| 3 | Warning | `apps/backend-py/src/pipeline/season_catalog.py:28` | "2nd and 3rd seasons" names no season, although a new test uses the phrase. The test checks only that no edition was found. | Accept plural and joined ordinals, and assert the seasons found. |
| 4 | Warning | `apps/backend-py/src/pipeline/edition_scope.py:19` | "Who won the 2nd Squid Game season?" is still read as an edition. This is unchanged by the fix. | Ignore an event word followed by "season", and read the phrase as season 2. |
| 5 | Note | `docs/architecture.md:825` | The rule is described too broadly, and it also applies to wikis without a season catalog. | Correct with the code. |
| 6 | Note | `apps/backend-py/src/pipeline/edition_scope.py:17` | "S24" or "player S1" is read as a season and overrides the edition. | Accept; unlikely wording. |

## Live check of finding 1

"Which season shows the 33rd?", `mistral`, three runs on each side:

| Checked by | Before the fix | After the fix |
| --- | --- | --- |
| Reviewer | 3 correct | 0 correct |
| Session that wrote the fix | 3 correct | 2 correct, with `33rd Squid Game` retrieved in one run |

The session that wrote the fix also reproduced findings 2, 3 and 4 at code level. In finding 2, the
`33rd Squid Game` page left the sources in three of three runs.

## Verification run

```text
make test                      457 passed, 1 skipped
make lint                      clean
New tests against the old code 3 failed, 32 passed
Old and new detection          46 phrasings compared
```

Not checked: models other than `mistral`, the API and frontend, agent mode, and the full evaluations.

## Rechecks

The same reviewer checked the correction twice, using `origin/master` as the baseline.

1. **`CHANGES REQUESTED`:** findings 1 to 5 were fixed, but "33rd season" was read as season 33 and fell back to season 3. Joined "Squid Game seasons" lost the first season, and long lists of ordinals were slow to match.
2. **`PASS`:** those points are fixed. The reviewer compared 64 phrasings with `origin/master`, plus 28 new ones, and ran 5 questions live, three runs on each side. 14 of 16 deliberate breaks to the code were caught by the tests. One suggested test was added afterwards; the code was not changed.

After the second recheck, Cursor Bugbot reported two more points on `c93cb7d`: "What came first, the
second season or the third season?" was read as seasons 1, 2 and 3, and "2nd Squid Games season" was
still read as an edition. Fixing them took three more rounds.

3. **`CHANGES REQUESTED`:** both points were fixed, but "1st, 2nd and 3rd season" lost season 1.
4. **`CHANGES REQUESTED`:** "1st, 2nd, and the 3rd season" still lost season 1.
5. **`PASS`:** that wording is fixed. For this round the user accepted the list wordings below as known gaps, and only an ordinary single-season question, a repeated fault or a false claim could block. The reviewer agreed with that bar. It compared 289 phrasings with `origin/master`, and the tests caught all 19 deliberate breaks to the code.

## Known gaps

| Input | `origin/master` | Now | Effect |
| --- | --- | --- | --- |
| "the first, the second and the third season" | Season 3 | Seasons 2 and 3 | Can wrongly say season 1 has no winner. Not run live |
| "the first, second, or third season" | Season 3 | Seasons 2 and 3 | Same risk. Not run live |
| "Who died first, second and third season?" | Season 3 | Seasons 1, 2 and 3 | Neither version answered it |
| "the 3rd, held before season 1" | 3rd edition | Season 1 | Worse: right in three of three runs before, wrong in three of three now |
| "the 10th player to die in season 1" | 10th edition | 10th edition | Unchanged; the original fault remains for 10 and above |

"When did the 2nd season come out?" was right in 21 of 23 runs, against 23 of 23 on `origin/master`.
The reviewer considered this too small to call a regression.
