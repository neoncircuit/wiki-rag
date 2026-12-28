# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/config/model_config.yaml` | squid-game hybrid weights set to vector 1.0 and BM25 1.0. |
| `docs/configuration.md` | Documents the measured squid-game weights. |
| `data/eval/results/paired_bm25_only_after_rewrite.json` | BM25-only paired retrieval after rewrite/entity changes. |
| `data/eval/results/paired_mixed_1_1.json` | Mixed-weight paired retrieval. |

## How to verify

```text
# BM25-only after rewrite/entity changes
# specific recall 0.800 MRR 0.725; vague recall 0.300 MRR 0.133

# mixed 1.0 / 1.0
# specific recall 1.000 MRR 0.800; vague recall 0.400 MRR 0.200
```

Numbers are recorded in `notes.md` from the saved JSON files.

## Acceptance criteria

- [x] BM25-only paired retrieval measured.
- [x] Mixed-weight paired retrieval measured.
- [x] Notes record the scores.
- [x] Weights changed only after vague and specific scores improved.
- [x] Docs updated.

## Not run

- Additional mixed ratios such as 0.7 / 1.3.
- Full generation analysis.

## Deviations from task.md

- None

## Open questions

- None
