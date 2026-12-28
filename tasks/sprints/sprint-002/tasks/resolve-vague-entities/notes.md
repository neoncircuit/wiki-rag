# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- First live run of `Who is the main character?` after title expansion alone named T.O.P / Thanos. First-pass BM25 titles were `Player 246`, `Soldiers`, and `T.O.P`. Seong Gi-hun was not sourced.
- BM25 `protagonist` returns `Seong Gi-hun` at rank 2. BM25 `main character protagonist` returns `Seong Gi-hun` at rank 1.
- Vector search for `Who is the main character?` did not return Seong Gi-hun in the top 5.
- After lexical expansion to `protagonist`, live answer named Seong Gi-hun and sources included the Seong Gi-hun page.

## Live query

`Who is the main character?`

- Named Seong Gi-hun: yes
- Sourced Seong Gi-hun: yes, source 2
- Remaining issue: answer still hedges and dumps unrelated cast trivia. Generation tightening is a later task.

## Attempted Approaches

- Blind title expansion from first-pass hits reinforced the wrong pages. Titles are now kept only when chunk text overlaps the question or lexical expansion terms.

## Blockers / Questions

- None

## References

- `apps/backend-py/src/pipeline/vague_resolution.py`
- `apps/backend-py/src/retrieval/lexical_expand.py`
