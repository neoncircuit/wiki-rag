# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/main.py` | Registers the `query` command, honors config retrieval mode on the default/naive path, and rebuilds BM25 when hybrid is configured. |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Reads retrieval mode from config when unset; rewrites underspecified queries; retries weak retrieval once; refuses empty evidence without generation. |
| `apps/backend-py/src/pipeline/query_retrieval.py` | New retrieval orchestration for rewrite, expansion merge, and one weak-evidence retry. |
| `apps/backend-py/src/retrieval/query_rewriter.py` | Conservative LLM rewrite used only for retrieval. |
| `apps/backend-py/src/retrieval/evidence.py` | Deterministic underspecified and weak-evidence checks plus insufficiency copy. |
| `apps/backend-py/src/retrieval/bm25_index.py` | Drops BM25 hits that share no query tokens. |
| `apps/backend-py/src/pipeline/adaptive_pipeline.py` | SIMPLE queries now route to RAG instead of ungrounded LLM-only answers. |
| `apps/backend-py/config/model_config.yaml` | Enables query rewrite and weak-retrieval retry by default. |
| `apps/backend-py/config/prompt_templates.yaml` | Tightens grounding rules and adds an evidence-note placeholder. |
| `apps/backend-py/tests/test_query_quality.py` | Offline coverage for rewrite, retry, empty evidence, weak prompts, and hybrid config. |
| `apps/backend-py/tests/test_cli_query.py` | Confirms `query` is registered and naive mode honors hybrid config. |
| `apps/backend-py/tests/test_bm25_index.py` | Gibberish BM25 search now expects no hits. |
| `apps/backend-py/tests/test_adaptive_pipeline.py` | SIMPLE routing now expects RAG. |
| `apps/backend-py/tests/test_hybrid_retriever.py` | Hybrid fixture query uses a token present in the BM25 corpus. |
| `docs/architecture.md`, `docs/configuration.md`, `docs/api-reference.md` | Documents rewrite, retry, evidence handling, and config-honoring retrieval mode. |
| `tasks/current_sprint.md`, `AGENTS.md` | Lists this user-requested task in sprint-001. |

## How to verify

```text
python apps/backend-py/main.py query --help
# exit 0; query command listed

make test
# 326 passed, 1 skipped, exit 0

make lint
# ruff check, ruff format --check, frontend eslint; exit 0

pnpm --filter frontend-ts typecheck
# exit 0
```

## Acceptance criteria

- [x] `query --help` succeeds — command is registered on the Click group.
- [x] Default / naive path uses configured retrieval mode — `resolve_retrieval_mode` tests and CLI wiring.
- [x] Underspecified rewrite covered by fakes — `test_query_quality.py`.
- [x] Weak retrieval retries once — `test_weak_retrieval_retries_once`.
- [x] Empty retrieval skips generation — `test_empty_retrieval_does_not_generate`.
- [x] Weak evidence marked in prompt — `test_weak_evidence_marks_prompt`.
- [x] BM25 drops non-overlapping hits — `test_search_no_results_for_gibberish`.
- [x] Adaptive SIMPLE uses RAG — updated adaptive tests.
- [x] Retrieval stays scoped by `wiki_id` — pipeline test asserts `wiki_id` on vector query.
- [x] `make test` passes.
- [x] `make lint` passes.
- [x] Docs updated.

## Not run

- Live retrieval or generation eval. Local `data/registry.yaml` is empty, Chroma and BM25 directories are empty, and `data/eval` has no JSONL dataset. No ground truth was invented.
- Live Ollama rewrite/answer quality. Ollama is available, but there is no indexed wiki to query.
- Conversation rewrite for multi-turn follow-ups. CLI queries remain single-shot.

## Deviations from task.md

- None

## Open questions

- After a wiki is re-indexed, does live recall improve on underspecified Squid Game questions with rewrite + hybrid enabled? → needs a live eval run, not a docs guess.
