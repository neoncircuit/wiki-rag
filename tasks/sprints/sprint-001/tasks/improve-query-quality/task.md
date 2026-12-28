# Task: Improve query quality for underspecified prompts

**Sprint:** `sprint-001`
**Created:** 2026-12-27

## Goal

A reasonably natural wiki question retrieves supporting evidence more often, and the generator states gaps instead of inventing details when that evidence is empty or weak.

## Constraints & Context

- User explicitly requested this work during sprint-001. Do not close the sprint.
- Do not build the dashboard console.
- Keep wiki isolation by `wiki_id`.
- Tests stay offline and use fakes. Do not read `.env` or `.env.local`.
- Do not invent eval ground truth. The local eval JSONL and wiki indexes are currently absent.
- Python type hints and docstrings. Prefer files under ~200 lines.
- Do not git commit.

## Acceptance Criteria

- [x] `python apps/backend-py/main.py query --help` succeeds because the `query` command is registered on the Click group.
- [x] Default / naive query path uses configured `retrieval.mode`, including per-wiki `hybrid`.
- [x] Underspecified questions take a retrieval rewrite path, covered by unit tests with fakes.
- [x] Weak retrieval retries once with a rewritten query before generation, covered by unit tests with fakes.
- [x] Empty retrieval returns an insufficiency statement and does not call the generator.
- [x] Weak remaining evidence is marked in the prompt contract so the model is instructed to answer only supported facts and name gaps.
- [x] BM25 search drops hits that share no query tokens so unrelated chunks are not treated as evidence.
- [x] Adaptive SIMPLE routing still retrieves wiki context.
- [x] Wiki retrieval stays scoped by `wiki_id`.
- [x] `make test` passes.
- [x] `make lint` passes.
- [x] Architecture and configuration docs describe the new query, rewrite, retry, and evidence-handling behaviour.

## Plan

1. Register the CLI `query` command and honor config / per-wiki retrieval mode on the default path.
2. Add conservative underspecified-query detection and LLM rewrite for retrieval only.
3. Retry once when retrieval is weak; treat empty evidence as insufficient.
4. Filter BM25 zero-score hits and tighten RAG prompts.
5. Route adaptive SIMPLE queries through RAG.
6. Add offline tests and update docs.

## Status

`review`

## Outcome

Implemented config-honoring retrieval, underspecified rewrite, weak-evidence retry, BM25 overlap filtering, grounded adaptive SIMPLE routing, and tighter generation prompts. Offline tests and lint passed. Live answer quality still needs an indexed wiki and eval dataset.

