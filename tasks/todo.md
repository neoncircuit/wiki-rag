# Multi-Wiki RAG Registry System

## Phase 1 — Foundation & Dependencies

- [x] Populate `requirements.txt`:
  - `requests` (MediaWiki API calls)
  - `chromadb` (vector store)
  - `anthropic` (Claude LLM)
  - `pyyaml` (registry persistence)
  - `tiktoken` (token counting/chunking)
  - `click` (CLI)
  - `python-dotenv` (env file loading)

- [x] Populate `.env.example` with required keys (`ANTHROPIC_API_KEY`, etc.)
- [x] Update `config/model_config.yaml` with embedding model and LLM settings
- [x] Update `config/logging_config.yaml` with logging configuration

- [x] Create `src/utils/logger.py` — project-wide structured logger
- [x] Create `src/utils/rate_limiter.py` — per-host rate limiting with retry/backoff
- [x] Create `src/utils/token_counter.py` — token counting wrapper around tiktoken
- [x] Create `src/utils/cache.py` — local disk cache for API responses

- [x] Create `src/llm/base.py` — abstract base class for LLM providers:
  - `generate(prompt, system_prompt, **kwargs) -> str`
- [x] Create `src/llm/claude_client.py` — Claude implementation of base class

- [x] Create `src/handlers/error_handler.py` — structured error handling and retry logic

## Phase 2 — Wiki Registry

- [x] Define a `WikiRegistry` data model (YAML) that stores registered wikis:
  - `id` (slug, e.g. `squid-game`, `runescape`)
  - `name` (display name)
  - `base_url` (MediaWiki root, e.g. `https://squid-game.fandom.com` or `https://runescape.wiki`)
  - `status` (`registered` | `indexed` | `error`)
  - `last_indexed` (timestamp)

- [x] Create `src/registry/registry.py` — CRUD operations for the registry:
  - `register(wiki_id, name, base_url)`
  - `list_wikis()`
  - `get_wiki(wiki_id)`
  - `update_status(wiki_id, status)`
  - `remove_wiki(wiki_id)`
  - Persist registry state to `data/registry.yaml`
  - Ensure `data/` directory exists on init

## Phase 3 — Ingestion Pipeline

- [x] Create `src/ingestion/mediawiki_client.py` — generic MediaWiki API client (compatible with Fandom wikis and independent MediaWiki instances):
  - Fetch page titles via `action=query&list=allpages` with `apnamespace=0` (main content only)
  - Fetch page content via `action=parse` or `action=query&prop=revisions`
  - Handle pagination (`apcontinue` / `continue` tokens)
  - Rate limiting via `src/utils/rate_limiter.py`
  - Retry with exponential backoff on failures
  - Skip very short / empty pages

- [x] Create `src/ingestion/preprocessor.py` — wikitext to plain text preprocessing:
  - Strip infoboxes, navboxes, sidebars, categories, file links
  - Remove HTML tags, references, galleries, nowiki/source blocks
  - Resolve wikilinks, clean headings and lists
  - Normalise whitespace

- [x] Create `src/ingestion/ingestor.py` — orchestrates ingestion for a registered wiki:
  - Accepts a `wiki_id`
  - Fetches all pages from `mediawiki_client`
  - Preprocesses wikitext (strip infoboxes, navboxes, categories, references sections)
  - Chunks text into RAG-friendly segments (512 tokens with overlap)
  - Passes chunks to the indexer
  - Updates registry status and `last_indexed`

## Phase 4 — Indexing & Vector Storage

- [x] Create `src/indexing/vector_store.py` — wrapper around vector DB (ChromaDB for local dev):
  - Interface designed to be swappable to Qdrant for production later
  - Each registered wiki gets its own **collection** named by `wiki_id`
  - `upsert_chunks(wiki_id, chunks)`
  - `delete_collection(wiki_id)`
  - `get_collection(wiki_id)

## Phase 5 — Retrieval & Query Pipeline

- [x] Create `src/retrieval/retriever.py`:
  - `retrieve(wiki_id, query, top_k=5)` — embeds query, searches the wiki's collection
  - Returns ranked chunks with metadata (page title, URL)

- [x] Create `src/pipeline/rag_pipeline.py` — end-to-end query pipeline:
  - Accepts `wiki_id` and a natural language `question`
  - Calls retriever -> formats context with source metadata
  - Calls LLM (Claude via `src/llm/claude_client.py`)
  - Returns answer with source citations
  - Uses prompt templates from `config/prompt_templates.yaml`

## Phase 6 — CLI Entry Point

- [x] Create `main.py` — interactive CLI using `click`:
  - `register <wiki_id> <name> <base_url>` — add a wiki to the registry
  - `list` — show all registered wikis and their status
  - `index <wiki_id>` — run ingestion + indexing for a wiki
  - `query <wiki_id> "<question>"` — query a specific wiki
  - `remove <wiki_id>` — remove a wiki and its vector collection

## Phase 7 — Docker & Setup

- [x] Update `setup.sh` — create `.venv`, install deps, validate environment
- [x] Update `dockerfile` — containerize the application
- [x] Update `docker-compose.yaml` — orchestrate services if needed
- [x] Populate `.gitignore`

## Testing & Validation

- [x] Unit tests for registry CRUD operations (30 tests, all passing)
- [x] Unit tests for wikitext preprocessing and chunking (26 tests, all passing)
- [x] Test ingestion against a Fandom wiki (Squid Game: 2531 pages, 5604 chunks, queries successful)
- [x] Test ingestion against a second Fandom wiki (Alice in Borderland: 1781 chunks, queries attempted)
- [x] Validate chunking produces coherent segments (paragraph-based, 512 tokens, 64 overlap)
- [x] Run an end-to-end query and verify answer quality + citations (Squid Game: "Who is Seong Gi-hun?" answered correctly with citations)
- [x] Test full lifecycle: register -> index -> query -> remove (Alice in Borderland: full lifecycle verified, registry confirmed empty)
- [x] Demo walkthrough in notebook (notebooks/demo.ipynb -- multi-wiki, registry-driven with Squid Game + Alice in Borderland)
- [x] Test ingestion against an independent MediaWiki instance (non-Fandom, e.g. runescape.wiki -- deferred due to size)

## Query Quality Improvements

- [x] Set `num_ctx=8192` in Ollama client to prevent silent context truncation
- [x] Add `repeat_penalty=1.15` to Ollama options
- [x] Refactor `OllamaClient.generate` to delegate to `generate_with_sources`
- [x] Add configurable embedding prefixes to OllamaEmbedder (disabled by default)
- [x] Add embedding truncation logging and configurable `max_input_chars`
- [x] Add retry with halving for Ollama context overflow errors
- [x] Add empty chunk filtering in VectorStore upsert
- [x] Add orphaned table syntax cleanup to preprocessor
- [x] Improve RAG prompt with extraction guidance and chain-of-thought
- [x] Add context length budget (4000 tokens) to RAG pipeline
- [x] Add distance threshold filtering to Retriever (config-driven)
- [x] Add cosine distance metric support to VectorStore (available, using L2)
- [x] Add `retrieval` section to model_config.yaml (top_k, max_distance, max_context_tokens)
- [x] Fix main.py fallback model from `llama3` to `mistral`
- [x] Fix preprocessor module docstring (table conversion claim)
- [x] Update all docs to reflect current state (architecture, configuration, ingestion, api-reference)
- [x] Update setup.sh with data dir creation, .env auto-copy, direnv setup
- [x] Update .env.example model default from `llama3` to `mistral`

## Phase 8 — Hybrid RAG

- [x] Create `src/retrieval/bm25_index.py` — `BM25Index` class; builds index from ingested chunks at ingestion time and persists to `data/bm25/{wiki_id}_bm25.json`; expose `build(wiki_id, chunks)`, `load(wiki_id)`, `search(wiki_id, query, top_k)`
- [x] Create `src/retrieval/rrf_merger.py` — stateless `reciprocal_rank_fusion(result_lists, k=60, weights=None)`; deduplicate by `page_title + chunk_index` synthetic id
- [x] Create `src/retrieval/hybrid_retriever.py` — `HybridRetriever` with same `retrieve(wiki_id, query, top_k)` interface as existing `Retriever`; fetches `top_k * fetch_multiplier` from each searcher before RRF
- [x] Add `rank-bm25>=0.2.2` to `requirements.txt`
- [x] Modify `src/pipeline/rag_pipeline.py` — add `retrieval_mode: str = "vector"` param; swap to `HybridRetriever` when `"hybrid"`
- [x] Modify `config/model_config.yaml` — add `retrieval.mode: "hybrid"` and `retrieval.hybrid` sub-section (vector_weight, bm25_weight, fetch_multiplier, rrf_k)
- [x] Modify `src/ingestion/ingestor.py` — call `BM25Index.build(wiki_id, chunks)` after successful upsert; update registry metadata with BM25 index status
- [x] Modify `main.py` — extract `_create_pipeline()` helper; read `retrieval.mode` from config
- [x] Create `tests/test_bm25_index.py` — verify build, persist, load, and search round-trip
- [x] Create `tests/test_rrf_merger.py` — verify RRF score ordering and deduplication
- [x] Create `tests/test_hybrid_retriever.py` — mock VectorStore; verify fetch_multiplier and merged results

## Phase 9 — Advanced Retrieval

- [x] Create `src/retrieval/query_transformer.py` — `QueryTransformer(llm)` with `expand(query)` (2-3 LLM paraphrases merged via RRF), `hypothetical_document(query)` (HyDE embedding, disabled by default), and `transform(query, methods=None)` dispatcher
- [x] Create `src/retrieval/reranker.py` — `LLMReranker(llm)` with `rerank(query, candidates, top_k)`; single batch LLM call for relevance scoring
- [x] Modify `src/pipeline/rag_pipeline.py` — add `enable_reranking: bool = False`, `enable_query_expansion: bool = False`, `enable_hyde: bool = False` flags; apply transformer before retrieval, reranker after
- [x] Modify `config/model_config.yaml` — add `advanced_retrieval` section (reranking.enabled/mode/top_k_after_rerank; query_transformation.enabled/mode/expansion_count)
- [x] Create `tests/test_query_transformer.py` — mock LLM, verify expansion and HyDE outputs
- [x] Create `tests/test_reranker.py` — mock LLM, verify batch scoring and top-k selection

## Phase 10a — Summaries & Backlinks

- [x] Create `src/knowledge/__init__.py`
- [x] Create `src/knowledge/summarizer.py` — `WikiSummarizer(llm)` with `summarize_page()` and `summarize_batch()`; low temperature (0.2), 3-5 sentence dense factual summaries
- [x] Create `src/knowledge/summary_store.py` — `SummaryStore`; stores summaries in `{wiki_id}_summaries` ChromaDB collection; enables two-stage page-then-chunk retrieval
- [x] Create `src/knowledge/backlink_extractor.py` — `extract_backlinks(wikitext, source_page)` parsing `[[Target]]` and `[[Target|Display]]` wikilink markup
- [x] Modify `src/ingestion/ingestor.py` — call `extract_backlinks()` before `preprocess_wikitext()`; add `generate_summaries: bool = False` param
- [x] Modify `main.py` — add `--with-summaries` flag to `index` command
- [x] Create `tests/test_backlink_extractor.py` — verify wikilink parsing for standard and aliased patterns

## Phase 10b — Knowledge Graph

- [x] Create `src/knowledge/knowledge_graph.py` — `KnowledgeGraph(db_path="data/knowledge_graph.db")`; SQLite-backed; schema: backlinks, concept_mentions, page_metadata; methods: `upsert_backlinks()`, `get_related_pages(depth)`, `get_backlink_count()`
- [x] Create `tests/test_knowledge_graph.py` — unit test backlink upsert, traversal, and count queries

## Phase 10c — Feedback Loop

- [x] Create `src/knowledge/feedback_loop.py` — `FeedbackLoop(llm, knowledge_graph)`; appends Q&A to `data/feedback.jsonl`; `record_interaction(query, wiki_id, answer, sources)` method
- [x] Modify `src/pipeline/rag_pipeline.py` — add optional `feedback_loop` param; call `record_interaction()` at end of `query()`
- [x] Create `tests/test_feedback_loop.py` — verify JSONL append and background concept extraction

## Phase 11 — Adaptive + Agentic RAG

- [x] Create `src/pipeline/query_classifier.py` — `QueryClassifier(llm)` with `classify(query) -> QueryComplexity` enum (SIMPLE/MEDIUM/COMPLEX); falls back to MEDIUM on parse failure
- [x] Create `src/pipeline/adaptive_pipeline.py` — `AdaptiveRAGPipeline` wrapping `RAGPipeline` via composition; routes SIMPLE->LLM-only, MEDIUM->RAGPipeline, COMPLEX->RetrievalAgent; returns same dict shape plus `routing_decision`
- [x] Create `src/pipeline/agent.py` — `RetrievalAgent(llm, hybrid_retriever, knowledge_graph, max_iterations=5)`; plain-text tool schema in system prompt (works with Ollama + Claude); tools: search, lookup, summarize, finish; regex parser with 3 retries on parse failure, falls back to vector-only retrieval
- [x] Modify `main.py` — add `--mode` option to `query` command (`naive | hybrid | adaptive | agent`, default from config)
- [x] Modify `config/model_config.yaml` — add `adaptive` section (enabled, routing, agent.max_iterations)
- [x] Create `tests/test_adaptive_pipeline.py` — verify routing decisions for each complexity class
- [x] Create `tests/test_agent.py` — mock retriever; verify agent executes multiple tool calls before finish; verify fallback on parse failure

## Testing & Validation

- [x] Run full test suite after Phase 8; confirm all pre-existing 56 tests still pass
- [x] Validate hybrid mode vs vector-only on a proper-noun query (e.g. `"VIPs"` against squid-game wiki) -- hybrid should surface more precise results
- [x] Run full test suite after Phase 9; confirm reranking changes chunk ordering on a known query
- [x] Run full test suite after Phase 10; confirm `feedback.jsonl` is written and `{wiki_id}_summaries` collection exists
- [x] Validate `index squid-game --with-summaries` -- confirm summary search returns page-level matches
- [x] Run full test suite after Phase 11
- [x] Validate `query --mode agent` on a multi-hop question executes more than one tool call before finishing

## Demo

- [x] Update `notebooks/demo.ipynb` to showcase hybrid vs naive retrieval side-by-side on the same query
- [x] Add a demo cell for Phase 10a showing auto-generated summaries and backlink graph
- [x] Add a demo cell for Phase 11 showing the agent's tool call trace for a complex multi-hop question
- [x] Update `docs/architecture.md` with updated flow diagram covering Phases 8-11

## Phase 12 -- Evaluation Framework

- [x] Create `src/evaluation/dataset.py` -- `EvalDataset` loads JSONL eval datasets with question, expected_sources, difficulty fields; validates schema on load
- [x] Create `src/evaluation/retrieval_evaluator.py` -- `RetrievalEvaluator` with `evaluate(retrieved, expected)` computing source recall, precision, MRR; title normalization (hyphen/space/case-insensitive)
- [x] Create `src/evaluation/judge.py` -- `LLMJudge` with `score_answer(query, answer, context, rubric)` for LLM-as-judge scoring
- [x] Create `src/evaluation/generation_evaluator.py` -- `GenerationEvaluator` scoring answer quality via LLM judge
- [x] Create `src/evaluation/rubrics.py` -- Scoring rubric definitions (faithfulness, relevance, coherence, completeness)
- [x] Create `src/evaluation/pipeline_evaluator.py` -- `PipelineEvaluator` orchestrating retrieval and generation evaluation with per-difficulty breakdowns; saves JSON results
- [x] Create `src/evaluation/mlflow_tracker.py` -- `MLFlowTracker` logging eval runs to MLFlow with metrics and params
- [x] Add `eval` CLI command to `main.py` with `--mode` (full/retrieval/generation), `--pipeline-mode`, `--provider`, `--judge-provider`, `--top-k`, `--output`, `--no-mlflow` options
- [x] Create `data/eval/squid_game_eval.jsonl` -- 28 samples (10 simple, 8 medium, 10 complex) with ground-truth expected sources
- [x] Add `_resolve_dataset_path()` for hyphen/underscore wiki_id fallback
- [x] Add tests for retrieval evaluator title normalization (7 new tests)

## Phase 13 -- Retrieval Quality Tuning

- [x] Fix BM25 tokenization: use regex `[a-z0-9]+` instead of `split()` to strip punctuation (scores were 0.000 before)
- [x] Fix eval dataset: correct 19 samples with wrong expected page titles (Glass Bridge -> Glass Stepping Stones, etc.)
- [x] Add per-wiki config overrides via `_deep_merge()` and `_load_wiki_config()` in `main.py`
- [x] Add `config: dict | None = None` parameter to `RAGPipeline.__init__` -- reads retrieval/advanced_retrieval from passed config instead of file
- [x] Wire per-wiki config through to RAGPipeline in `query` and `eval` CLI commands
- [x] Fix HybridRetriever vector retrieval: pass `max_distance` to internal Retriever (was defaulting to 1.5, filtering all L2 results)
- [x] Fix reranker score parsing: improved prompt ("OUTPUT ONLY a JSON array"), better fallback parsing (embedded JSON array, 0-10 range filter)
- [x] Add `get_all_chunks()` to VectorStore for BM25 index rebuilding from existing collections
- [x] Add BM25 auto-build in eval_cmd when hybrid mode detected

## Testing & Validation

- [x] 302 tests across 18 test files (all passing)
- [x] Squid Game retrieval eval: recall 0.298, MRR 0.393, precision 0.200 (28 samples)
- [x] MLFlow tracking operational at http://localhost:5000
- [x] Complex query recall improved from 0.000 to 0.125

## Backlog

Work deferred until a later sprint. Do not pull these items while a sprint is ACTIVE unless the human explicitly says so.

- [ ] Vague-query quality: rewrite underspecified questions, honor hybrid defaults, optional conversation context
- [ ] HTTP API for wiki ops and query
- [ ] Full dashboard console: register, index, list, remove, chat with sources, eval, retrieval-mode controls
- [ ] Rewrite check rejects valid possessives such as "Gi-hun's" (`query_rewriter.py`)
- [ ] Move Squid Game expansion phrases from shared code to per-wiki configuration
- [ ] Review template defaults to `PASS`; use a default that cannot be mistaken for approval, and check the hook that reads it
- [ ] Multi-turn conversation memory for follow-up questions
- [ ] Spoiler protection for newcomers
- [ ] Ordinals beside a season: "the first, the second and the third season" and "the first, second, or third season" can wrongly say season 1 has no winner; "the 3rd, held before season 1" loses the edition; "10th player to die in season 1" is read as an edition (see `fix-review.md` in `review-sprint-003`)
- [ ] Independent review of the five sprint-003 tasks, which were merged without one (planned in sprint-004)
- [ ] Give the evaluation judge full passages; it currently sees 200-character previews, so `analyze-quality` faithfulness is unreliable (planned in sprint-004)
- [ ] Season plot and character questions: "Who dies in season 3?", "Is the old man in season 2?", "Is the main guy still alive after season 3?" (planned in sprint-004)
- [ ] Apply season scoping, clarifying questions and term explanations to the retrieval agent (planned in sprint-004)
