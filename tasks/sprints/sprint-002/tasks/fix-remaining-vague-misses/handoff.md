# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/src/retrieval/lexical_expand.py` | Wiki-attested expansions for the remaining vague misses. |
| `apps/backend-py/src/pipeline/query_retrieval.py` | Underspecified questions with lexical terms retrieve those terms only. |
| `apps/backend-py/src/pipeline/subpage_parents.py` | Promote `/History` and `/Relationships` hits to the parent page. |
| `apps/backend-py/src/pipeline/vague_resolution.py` | Parent follow-up and phrase-filtered title expansion. |
| `apps/backend-py/src/retrieval/evidence.py` | Weak-evidence checks include lexical expansion tokens. |
| `apps/backend-py/tests/test_vague_resolution.py` | Offline coverage for expansions, parent promotion, and first-game titles. |
| `apps/backend-py/tests/test_query_quality.py` | Rewrite test uses a question without a lexical expansion. |
| `docs/architecture.md`, `docs/configuration.md` | Document lexical-primary retrieval and parent promotion. |
| `data/eval/results/paired_sprint002_remaining_misses_retrieval.json` | Retrieval-mode paired rerun. |

## How to verify

```text
make test
# 360 passed, 1 skipped

make lint
# exit 0
```

Paired retrieval analysis:

```bash
python apps/backend-py/main.py analyze-quality squid-game --mode retrieval
```

Recorded result in `data/eval/results/paired_sprint002_remaining_misses_retrieval.json`:
specific recall 1.000 / MRR 0.733; vague recall 1.000 / MRR 0.853.

Live queries:

```bash
python apps/backend-py/main.py query squid-game "Who is the girl who defected?"
python apps/backend-py/main.py query squid-game "Who was the old man?"
python apps/backend-py/main.py query squid-game "Who was the loud woman in the games?"
python apps/backend-py/main.py query squid-game "Who is the masked guy in charge?"
python apps/backend-py/main.py query squid-game "Who won that year's games?"
```

## Acceptance criteria

- [x] Each remaining miss has a recorded diagnosis in notes.md.
- [x] Lexical terms are the primary retrieval query when they exist.
- [x] Harmful expansions replaced and covered by unit tests.
- [x] History parent promotion stays on the requested wiki_id.
- [x] Retrieval analysis rerun and saved.
- [x] Live vague questions recorded in notes.md / this handoff.
- [x] Specific recall stayed 1.000.
- [x] `make test` and `make lint` passed.

## Not run

- Full-mode paired analysis with judge scoring.
- Reviewer verdict.

## Deviations from task.md

- None

## Open questions

- The 33rd vague question still answers from the 37th Squid Game page even though `33rd Squid Game` is now retrieved.
