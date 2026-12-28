# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- `query` is decorated with `@click.command()` instead of `@cli.command()`, so `main.py --help` does not list `query`.
- Default `adaptive.default_mode` is `naive`, and the naive branch constructs `RAGPipeline(..., retrieval_mode="vector")`.
- `RAGPipeline` default `retrieval_mode="vector"` is truthy, so `config.retrieval.mode` is ignored unless the caller passes a falsy mode.
- squid-game override sets `retrieval.mode: hybrid` and query expansion, but naive CLI still forces vector.
- Global query expansion, HyDE, and reranking are off. Lessons say reranking hurt with a small local judge.
- `BM25Index.search` returns `top_k` hits even when every score is `0.0`. Existing test `test_search_no_results_for_gibberish` currently expects that.
- Empty retrieval returns a canned miss. Non-empty weak retrieval still generates.
- Adaptive SIMPLE routing skips wiki retrieval and answers from the LLM alone.
- Local `data/registry.yaml` is `{}`. `data/chroma` and `data/bm25` are empty. `data/eval` has no JSONL dataset.
- Ollama is reachable and has embedding plus chat models, but there is no indexed wiki to query.

## Attempted Approaches

- Live retrieval eval skipped: no registered wiki, no Chroma collection, no BM25 files, no eval JSONL.

## Blockers / Questions

- Live answer quality still needs an indexed wiki and a real model after this change.

## References

- `apps/backend-py/main.py` query path
- `apps/backend-py/src/pipeline/rag_pipeline.py`
- `apps/backend-py/config/model_config.yaml`
- `tasks/lessons.md` sessions 11-12
