# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- `is_underspecified` previously treated every question of eight words or fewer as vague, so `Who is Seong Gi-hun?` was rewritten.
- Weak retry also rewrote specific questions when the first pass looked weak.
- Live malformed rewrites included quotes and `[Title of Work]`.

## Attempted Approaches

- Named-entity detection uses hyphenated names and capitalised tokens after the first word.

## Blockers / Questions

- None

## References

- `apps/backend-py/src/retrieval/query_rewriter.py`
- `apps/backend-py/tests/test_query_quality.py`
