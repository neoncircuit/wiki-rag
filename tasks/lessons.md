# Lessons Learned

## Session 1 -- Initial Implementation

### LLM Provider Strategy
- **Always default to local-first.** The original plan assumed Claude/OpenAI API keys would be available. In practice, most development happens without paid API access. Ollama provides zero-cost local inference and should be the default.
- **Design the provider interface first, implement specific providers after.** `BaseLLM` ABC with `generate()` and `generate_with_sources()` makes swapping trivial. Ollama and Claude are just two implementations.
- **Embedding providers need a ChromaDB adapter.** ChromaDB expects embedding functions to implement `__call__(input: List[str])`. The `OllamaEmbeddingFunction` adapter wraps `OllamaEmbedder` to satisfy this contract.

### Dependency Ordering
- **Configuration and dependencies must come first.** Phase 6 (config/deps) was originally last in the plan. This is wrong -- every other phase depends on packages being installed and config being populated.
- **Cross-cutting concerns (logging, rate limiting, error handling) should be built before the features that depend on them.** Otherwise you end up with circular imports or ad-hoc solutions baked into feature code.

### Vector Store Embedding Function
- **ChromaDB's default embedding function is all-MiniLM-L6-v2.** If you switch to Ollama embeddings (e.g. nomic-embed-text), the embedding dimensions change. You cannot mix embedding providers within a single collection. If you re-index with a different embedder, you must delete the old collection first.
- **The vector store must auto-detect the embedding provider from config.** Hardcoding the embedding function in the vector store creates a tight coupling. Reading `embedding_provider` from `model_config.yaml` and lazy-importing the right class keeps things clean.

### MediaWiki API Realities
- **`action=query&list=allpages` returns everything.** Talk pages, user pages, templates, redirects. Always filter by `apnamespace=0` for main content and `apfilterredir=nonredirects` to skip redirects.
- **Large wikis have 100k+ pages.** Pagination via `continue` tokens is essential. Batch size of 500 for title listings works well.
- **Wikitext is noisy.** Infoboxes, navboxes, categories, file links, references, HTML comments all pollute embeddings. A dedicated preprocessor step before chunking is non-negotiable.
- **Rate limiting is per-host, not global.** A token-bucket rate limiter keyed by hostname prevents hammering any single wiki while allowing parallel ingestion of different wikis.

### Chunking Strategy
- **Split on paragraph boundaries, not raw token counts.** Paragraph-aware chunking keeps related content together and produces more coherent embeddings.
- **Overlap is essential for context continuity.** 64-token overlap between consecutive chunks prevents losing information at chunk boundaries.
- **Skip pages shorter than ~10 tokens after preprocessing.** They add noise to the vector store without contributing useful retrieval signal.

### Registry Design
- **YAML is the right choice for a small registry.** It is human-readable, version-controllable, and requires no database server. For the expected scale (dozens of wikis, not thousands), it is more than sufficient.
- **Validate wiki IDs strictly on registration.** A regex like `^[a-z0-9][a-z0-9\-]{1,48}[a-z0-9]$` prevents filesystem issues, URL injection, and collection name conflicts downstream.
- **The registry needs `update_status()` as a first-class method.** The ingestor updates status after indexing. Without this explicit method, status updates become ad-hoc dict mutations.

### Error Handling
- **Classify errors by category, not just type.** `ErrorCategory.NETWORK`, `.API`, `.LLM`, `.VALIDATION`, `.FILESYSTEM` makes it easy to decide whether to retry, alert, or silently handle.
- **The `@retry_with_backoff` decorator should wrap at the API call level, not the business logic level.** Retrying a full ingestion pipeline after a transient network blip would re-fetch everything. Retrying just the individual API call is correct.
- **Always re-raise as a domain exception.** Catching raw `requests.RequestException` deep in business logic leaks implementation details. Wrap in `WikiRagError` at the boundary.

### CLI Design
- **Use `click` for structured CLIs.** It handles argument parsing, help text, validation, and subcommands with minimal boilerplate.
- **Support `--provider` flags for LLM selection.** Hardcoding the provider forces config file edits to switch between Ollama and Claude. A CLI flag is faster for development.
- **Load `.env` before importing project modules.** Some modules (like `ClaudeClient`) read env vars at import time. `load_dotenv()` must run first.

## Session 2 -- Ollama Integration & First Live Test

### MediaWiki API URL Detection
- **Fandom uses `/api.php`, not `/w/api.php`.** Standard MediaWiki uses `/w/api.php` but Fandom wikis serve the API at the root `/api.php`. Sending to the wrong path returns an HTML page (not JSON), which causes a JSON parse error.
- **Auto-detect the API endpoint at client init time.** Probe both `/api.php` and `/w/api.php` and check for a `200` with `content-type: application/json`. Fall back to `/w/api.php` if both fail.

### MediaWiki allpages List
- **`allpages` does not support `approp=info`.** Adding `approp=info` to `list=allpages` results in an "Unrecognized parameter" warning. Page length filtering cannot be done at the title-listing level -- it must be done during content fetching.
- **Filter short pages at content fetch time, not title listing time.** Remove `min_length` from `fetch_all_page_titles()` and rely on `fetch_page_content()` to skip pages with <50 bytes of wikitext.

### Batch Page Fetching
- **Fetching pages one at a time is too slow for large wikis.** 2547 pages at ~1 req/sec = ~42 minutes. Using `fetch_pages_batch()` with 50 titles per call reduces this to ~40 seconds.
- **Use `fetch_pages_batch` in the ingestor, not individual `fetch_page_content` calls.** The batch endpoint uses `action=query&prop=revisions&titles=|separated`.

### Ollama Embedding Function & ChromaDB Compatibility
- **ChromaDB 1.5.x requires `embed_query()` and `embed_documents()` methods.** Just implementing `__call__` is not enough. Both methods must exist.
- **ChromaDB 1.5.x passes `input` as a keyword argument.** `embed_query(text='', input=...)` and `embed_documents(documents=None, input=...)`.
- **ChromaDB 1.5.x passes `input` as a *list* to `embed_query`.** Even for a single query, it sends `input=['query text']`. The method must handle `isinstance(input, list)`.
- **ChromaDB 1.5.x expects `embed_query` to return `List[List[float]]`, not `List[float]`.** The Rust backend needs a list of embedding vectors (one per query text).
- **ChromaDB has a max batch size (~5461 items for upsert).** Upserting 5604 chunks at once raises `ValueError: Batch size of 5604 is greater than max batch size of 5461`. Split the upsert into batches of 5000.

### Ollama /api/embed vs /api/embeddings
- **`/api/embed` concatenates all inputs internally.** Even with 8 short texts, if their combined length exceeds the model's context window, you get "the input length exceeds the context length". This makes batch embedding via `/api/embed` unreliable.
- **Use `/api/embeddings` sequentially instead.** Each call embeds one text. Slower but reliable.
- **Truncate inputs to ~5000 characters.** The `nomic-embed-text` model has ~8192 tokens of context. 5000 characters is a safe limit that avoids context overflow for any text.

### Session Initialization Order
- **The `_session` must be created before `_detect_api_url()`.** The API probe uses `self._session`, so the session must exist first. Reorder `__init__` to create the session, then detect the URL.

### Missing Imports
- **Always check `typing` imports.** `WikiRagError` used `Dict` in its constructor but `Dict` was not imported in the `from typing import` line. This causes `NameError` at class definition time, not at runtime.

## Session 3 -- Query Quality Improvements

### Ollama Context Window
- **Always set `num_ctx` explicitly.** Ollama's default context window varies by model and can be as low as 2048. If the system prompt + RAG context + question exceeds this, the model silently truncates input. Setting `num_ctx=8192` (or higher) prevents this. The `repeat_penalty` parameter (default 1.1) should also be set explicitly (1.15 works well for RAG extraction tasks).

### Table Conversion vs Stripping
- **Converting MediaWiki tables to text adds too much noise for retrieval.** Tables on Fandom wikis can be very large (character lists, episode guides, game results). Converting them produces thousands of characters of tabular text that dilutes the embedding signal. For now, stripping tables is better for retrieval quality. Table conversion should only be applied to small, data-rich tables with a size limit.
- **Table rows must use `\n\n` separators, not `\n`.** The chunker splits on `\n\n` (double newline). If table rows are separated by `\n`, a large table becomes a single giant paragraph that exceeds chunk size limits and embedding truncation thresholds.

### Embedding Prefixes
- **Nomic-embed-text prefixes (`search_query:`, `search_document:`) are model-version-dependent.** They improve retrieval for nomic-embed-text v1.5+ but degrade quality for v1. Default to empty strings and let users opt in via config. The infrastructure should be in place (prefix parameters on OllamaEmbedder and OllamaEmbeddingFunction) but disabled by default.
- **Double-prefixing is a silent bug.** If `_embed_with_prefix` prepends the prefix to text AND passes it as a parameter to `embed_batch`, the prefix is applied twice. The embed method should be the single point where the prefix is applied.

### Distance Metrics and Thresholds
- **Distance thresholds are metric-dependent.** A threshold of 1.5 is permissive for cosine distance (range 0-2) but extremely strict for L2 distance (range 0-500+). If using L2, disable the threshold entirely (`null`). The threshold must be read from config, not hardcoded as a constructor default.
- **Cosine vs L2 can change ranking.** Switching from L2 to cosine distance changes which chunks are ranked highest. For an existing index, changing the metric requires re-indexing.

### Section Heading Preservation
- **Adding newlines around headings changes paragraph splitting.** Converting `== Title ==` to `\n[Section: Title]\n` adds blank lines that change how the chunker splits paragraphs. This subtly alters chunk boundaries and embedding content, causing retrieval quality regression. Any text transformation that changes whitespace structure must be tested against the original.
- **Section metadata extraction must happen without changing chunk text.** If section names are needed in metadata, extract them BEFORE the heading markers are stripped, not by adding markers and removing them later. The chunk text must remain identical to the original processing.

### Embedding Truncation
- **Context overflow requires graceful degradation.** When Ollama returns "input length exceeds context length", halving the text and retrying works but produces a semantically different embedding. Guard against empty embeddings (0 dimensions) which crash ChromaDB upserts. Also filter out empty chunks before upserting.
- **The `_MAX_INPUT_CHARS` should be configurable.** Hardcoding 5000 chars in the embedder prevents tuning. Make it a constructor parameter and read from config.

### Demo Notebook Design
- **Registry-driven demos scale better than hardcoded variables.** A `WIKIS` list with wiki configs that the notebook iterates over is easier to extend than declaring separate variables per wiki. The `WikiRegistry` already persists everything, so the notebook should read from it and let the user pick wikis at query time.
- **Helper functions (`ask`, `show_sources`, `compare`) make notebooks reusable.** Wrapping the pipeline call in a function that renders Markdown output and captures the result for inspection makes cells concise and composable.

## Session 4 -- Hybrid RAG Implementation

### BM25 Index Persistence
- **BM25 indexes must persist alongside vector collections.** The BM25Index stores JSON files in `data/bm25/{wiki_id}_bm25.json`. This parallels the vector store's per-wiki collections and enables hybrid retrieval without re-indexing.
- **Index size can be significant.** A wiki with 5604 chunks produces a ~2MB JSON file. For large wikis (100k+ pages), disk space becomes a consideration. The file format is simple JSON for portability, but compression could be added if needed.

### Hybrid Retrieval Design
- **Reciprocal Rank Fusion (RRF) is robust to score scale differences.** Vector distances (0-500+ for L2) and BM25 scores (typically 0-20) operate on vastly different scales. RRF normalizes via `1/(k+rank)`, making fusion simple without score normalization.
- **Fetch multiplier trades recall for latency.** Fetching `top_k * 3` from each source improves recall by providing more candidates for RRF, but increases query time. A multiplier of 3 is a reasonable default for most use cases.
- **Deduplication by metadata key is essential.** The same chunk may appear in both vector and BM25 results (especially for keyword-heavy queries). Using `page_title::chunk_index` as a synthetic ID prevents duplicates in the merged list.

### Retrieval Mode Configuration
- **Retrieval mode should be a config-level decision, not code-level.** Setting `retrieval.mode` in `model_config.yaml` allows switching between vector and hybrid modes without code changes. This is particularly valuable for A/B testing retrieval quality.
- **Hybrid mode requires BM25 index availability.** If a wiki was indexed in vector mode only, switching to hybrid mode will fall back to vector-only (BM25 returns empty). The CLI warns but doesn't fail, which is appropriate for gradual rollouts.

### Testing Hybrid Retrieval
- **Mocking is essential for testing retrievers.** Testing `HybridRetriever` requires mocking `VectorStore.query` to avoid dependency on a live ChromaDB. Tests should verify the fetch multiplier passes through correctly and RRF scores are present in results.
- **BM25 tests need temporary directories.** `BM25Index` writes to disk, so tests must use `tempfile.TemporaryDirectory` to avoid polluting the project's `data/bm25/` directory. The `data_dir` parameter makes this straightforward.

### Implementation Order Matters
- **Implement RRF before HybridRetriever.** RRF is a pure function with no dependencies, making it easy to test in isolation. Once RRF works, combining it with vector and BM25 retrievers is straightforward composition.
- **BM25Index is independent of vector store.** BM25 can be built and tested without ChromaDB. This parallelism speeds up development: one developer can work on BM25 while another refines vector retrieval.

## Session 5 -- Advanced Retrieval Implementation

### Query Transformation
- **Query expansion improves recall for ambiguous queries.** Generating paraphrases via LLM helps surface results that might be missed by the original query phrasing. For example, "boss strategies" might miss "tactics" or "how to defeat," but paraphrases can capture these.
- **HyDE is powerful but adds latency.** Hypothetical Document Embeddings generate a fake answer passage, then embed that passage instead of the query. This can improve semantic matching for complex queries, but requires an additional LLM call per query. Defaulting to `disabled` is appropriate for latency-sensitive applications.
- **Response parsing must be robust.** LLMs may return paraphrases in numbered lists, bullet lists, or plain text. The parser should handle all formats and clean prefixes/styling. Deduplication is important to avoid returning the same paraphrase twice.

### LLM-Based Reranking
- **Reranking improves precision over raw retrieval.** Vector search and BM25 are efficient but imperfect. LLM-based reranking scores each candidate's relevance to the specific query, enabling better final ranking. This is particularly valuable for multi-faceted queries where retrieval might surface mixed-relevance content.
- **Response format affects parsing reliability.** The LLM should be instructed to return JSON arrays for scores, but fallback parsing for comma-separated or numbered formats is necessary. LLMs are not deterministic in output format.
- **Reranking must handle failures gracefully.** If the LLM call fails or returns malformed scores, reranking should fall back to the original order (no-op). This ensures the pipeline continues working even if the reranker fails.
- **Score mismatch should not crash the pipeline.** If the LLM returns fewer scores than candidates (e.g., due to hallucinations or truncation), the reranker should detect this and return unsorted candidates rather than crashing.

### Integration with RAG Pipeline
- **Optional features should have clear defaults.** Query expansion, HyDE, and reranking all add latency. They should default to `disabled` in config and only be enabled when explicitly needed. This ensures that baseline pipeline remains fast.
- **Transformation happens before retrieval; reranking after.** Query expansion and HyDE modify the retrieval query or provide additional documents. Reranking happens after retrieval to improve the final ranking. This order is optimal: better retrieval candidates first, then rank them precisely.
- **Multiple LLM calls compound latency.** If query expansion, HyDE, and reranking are all enabled, a single query might require 3-4 LLM calls. This is acceptable for high-quality applications but should be measured in production. Consider caching or disabling features for latency-sensitive endpoints.

## Session 6 -- Summaries & Backlinks Implementation

### Backlink Extraction
- **Backlinks enable knowledge graph traversal.** Extracting wikilinks from pages builds a graph showing which pages reference each other. This enables multi-hop queries like "What other pages discuss the same topic?"
- **Filter special namespaces aggressively.** MediaWiki has many special namespaces (Category:, File:, Template:, etc.) that should be excluded from backlinks. The exclusion list should include all non-content namespaces.
- **Deduplication is essential.** A single page may link to the same page multiple times (e.g., different sections). Backlink extraction should deduplicate results to avoid noise.
- **Wikilink parsing must handle aliased links.** The syntax [[Target|Display]] is common and should be parsed correctly, extracting "Target" as the page reference.

### Page Summarization
- **Summaries provide page-level overviews.** LLM-generated summaries (3-5 sentences) give users quick context about a page before diving into detailed chunks. This is particularly valuable for overview queries like "What is this page about?"
- **Low temperature ensures consistency.** Using temperature 0.2 generates stable, factual summaries. Higher temperatures introduce variance and creative language.
- **Batch generation reduces LLM calls.** Summarizing 100 pages at once is more efficient than individual calls. The limit of 100 is a reasonable batch size for most wikis.
- **Summaries should be stored separately.** Storing summaries in a dedicated `{wiki_id}_summaries` ChromaDB collection enables two-stage retrieval: page summaries first, then chunk-level details. This improves precision for broad queries.
- **Summary generation is optional and expensive.** The `--with-summaries` flag defaults to false for this reason. For large wikis (1000+ pages), full summarization can take significant time. Use selectively for wikis where page-level overviews are valuable.

### Ingestion Integration
- **Extract backlinks before preprocessing.** Backlink extraction works on raw wikitext, so it should happen before `preprocess_wikitext()` to capture all links including those in infoboxes or navboxes.
- **Summaries require clean text.** Page summarization uses preprocessed text (after `preprocess_wikitext`) to avoid noise from templates, categories, and other wiki markup.
- **Backlinks enrich chunk metadata.** Each chunk's metadata includes a `backlinks` field listing linked pages. This enables cross-page context in retrieval results.

### Collection Naming Strategy
- **Summary collections use `{wiki_id}_summaries` pattern.** This naming convention clearly separates summaries from chunk-level collections. The vector store's custom collection name support enables this pattern.
- **Custom collection names must be sanitized.** ChromaDB requires collection names to be 3-63 alphanumeric characters. The sanitization logic in `_collection_name` ensures valid names.

### Testing Strategy
- **Mock backlink extraction comprehensively.** Tests should cover standard links, aliased links, mixed formats, deduplication, and invalid links (external, special namespaces).
- **Test deduplication behavior.** The `dict.fromkeys()` method preserves insertion order in Python 3.7+, which is the expected behavior. Tests should verify this order preservation.

## Session 7 -- Knowledge Graph Implementation

### SQLite Foreign Key Ordering
- **Parent rows must exist before child rows.** When inserting a backlink (child) that references `page_metadata` (parent), the target page must be inserted into `page_metadata` first. Inserting the backlink before the target page metadata causes `FOREIGN KEY constraint failed`. The order matters: metadata first, then backlinks.
- **`PRAGMA foreign_keys=ON` is per-connection, not per-database.** SQLite does not enforce foreign keys by default. The pragma must be set after every `sqlite3.connect()` call. This is easy to forget and leads to silent data integrity violations.
- **WAL journal mode is better for concurrent reads.** `PRAGMA journal_mode=WAL` allows simultaneous readers and one writer, which is appropriate for a knowledge graph that may be written during ingestion and read during querying.

### Schema Design
- **Composite primary keys enable per-wiki isolation.** Using `(wiki_id, page_title)` as the composite PK for `page_metadata` naturally isolates wikis. The same page title can exist in different wikis without conflict.
- **ON DELETE CASCADE simplifies cleanup.** When a wiki is removed, cascading deletes from `page_metadata` automatically clean up `backlinks` and `concept_mentions`. Without this, orphaned rows would accumulate.
- **Indexes on FK columns are essential for traversal queries.** The `get_related_pages()` method queries `backlinks` by both `source_page` and `target_page`. Without indexes on these columns, graph traversal degrades to full table scans.

### Graph Traversal
- **BFS with visited set prevents infinite loops.** The `get_related_pages()` method uses a `visited` set (case-insensitive) to avoid revisiting pages. This is critical for cyclic graphs (page A links to B links to A).
- **Depth-limited traversal controls latency.** Each additional hop multiplies the number of candidate pages. Defaulting to depth 1 and letting callers opt into deeper traversal is the right trade-off.
- **Sorting by shared backlinks surfaces the most related pages first.** Pages that share more backlink targets with the starting page are more likely to be topically related. This ranking signal is simple but effective.

### SQLite as a Knowledge Graph Backend
- **SQLite is sufficient for the expected scale.** For wikis with up to 100k pages and ~1M backlink relationships, SQLite handles traversal queries in milliseconds. No need for a graph database (Neo4j, etc.) at this scale.
- **`check_same_thread=False` is necessary for multi-use connections.** SQLite connections created in one thread cannot be used in another by default. Setting `check_same_thread=False` allows the `KnowledgeGraph` instance to be passed between components, but callers must still avoid concurrent writes.
- **Target pages auto-created with minimal metadata.** When `upsert_backlinks()` encounters a target page that does not exist in `page_metadata`, it creates a stub entry (no URL, no chunk count). This ensures FK integrity without requiring all pages to be ingested first.

## Session 8 -- Feedback Loop Implementation

### JSONL for Interaction Logging
- **JSONL is the right format for append-only interaction logs.** Each line is a self-contained JSON object, making it safe to append without reading the whole file. Newline-delimited JSON is also easy to parse with standard tools (`jq`, `grep`, `python`).
- **The feedback file should be optional and non-blocking.** If writing to disk fails, the pipeline should still return the answer. The `record_interaction()` method catches `OSError` and returns a `"recorded": false` status without raising.
- **Parent directories must be created at init time.** The `FeedbackLoop` constructor creates `data/feedback/` via `mkdir(parents=True, exist_ok=True)` so the first interaction never fails due to a missing directory.

### Concept Extraction Design
- **Concept extraction should be decoupled from the main pipeline.** The `FeedbackLoop` is an optional dependency injected into `RAGPipeline`. If not provided, no recording or extraction happens. This keeps the baseline pipeline fast.
- **Extraction failures must not break the pipeline.** The `record_interaction()` call in `RAGPipeline.query()` is wrapped in a `try/except`. If the LLM call for concept extraction fails, or writing to the knowledge graph fails, the query still succeeds.
- **Deduplication and short-item filtering improve quality.** Concepts shorter than 2 characters are filtered out, and duplicate concepts from the LLM response are deduplicated. This prevents noise like single-letter items from polluting the knowledge graph.
- **LLM response parsing needs fallbacks.** The LLM may return concepts as a JSON array, numbered list, or plain text. The `_parse_concepts()` method tries JSON first, then falls back to splitting by newlines. This handles the inherent non-determinism of LLM output formats.
- **Mention count enables frequency tracking.** Repeated mentions of the same concept (e.g., "dragon claws" appearing in multiple answers) increment the `mention_count` in `concept_mentions`. This surfaces frequently discussed topics over time without complex analytics.

### Knowledge Graph Extension
- **`upsert_concept()` follows the same FK pattern as `upsert_backlinks()`.** It creates a stub `page_metadata` entry if the page does not exist, then upserts the concept mention with `ON CONFLICT DO UPDATE SET mention_count = mention_count + 1`.
- **The `concept_mentions` table was already in the schema.** Phase 10b created the table definition but had no write path. The feedback loop provides the first write access, completing the intended design.
- **`get_concepts()` enables future retrieval enrichment.** Concepts associated with source pages can be used to expand queries or rank results by concept relevance in later phases.

## Session 9 -- Adaptive + Agentic RAG Implementation

### Query Classification
- **Classification adds one LLM call per query in adaptive mode.** This is acceptable because it enables significant latency savings for SIMPLE queries (which skip retrieval entirely). The classification prompt is short and uses temperature 0.0 for deterministic results.
- **Always fall back to MEDIUM on parse failure.** If the LLM returns something other than SIMPLE/MEDIUM/COMPLEX, or if the LLM call fails entirely, defaulting to MEDIUM ensures the query still gets a full RAG treatment rather than failing silently.
- **Temperature 0.0 is critical for classification.** Higher temperatures cause the same query to be classified differently across calls, leading to inconsistent routing. Classification is a categorisation task, not a creative one.

### Adaptive Pipeline Design
- **Composition over inheritance.** `AdaptiveRAGPipeline` wraps `RAGPipeline` via composition rather than inheritance. This keeps the RAG pipeline independent and testable while allowing the adaptive layer to add routing logic on top.
- **The agent must be explicitly provided, not lazily created for routing decisions.** The `_select_strategy()` method checks `self._agent is not None` to decide whether COMPLEX queries can use the agent. Lazy creation in the strategy selector causes unexpected behaviour when a mock vector store is provided (it succeeds but produces useless results). The agent is only lazily created in `_handle_agent()` as a fallback path.
- **Every strategy returns the same base dict shape.** Whether the query goes to LLM-only, RAG, or the agent, the result always has `answer`, `sources`, and `usage` keys. Additional fields like `routing_decision`, `tool_trace`, and `iterations` are added only when relevant. This makes downstream code simpler.
- **Fallback chains must be exhaustive.** If the agent fails, fall back to RAG. If RAG fails, the pipeline already handles it. If LLM-only fails, return an error message. No path should raise an unhandled exception.

### Retrieval Agent
- **Plain-text tool calls work with all LLM providers.** Using `TOOL_NAME(arg="value")` format parsed via regex avoids the need for structured output support (function calling), which varies between Ollama and Claude. The regex approach is simple, reliable, and portable.
- **Parse failures need retries with a hard fallback.** The LLM may return conversational text, markdown, or malformed tool calls. Three retries per iteration gives the model multiple chances. After exhausting retries, falling back to direct vector retrieval ensures the user still gets an answer.
- **Max iterations prevent infinite loops.** Without a cap, a confused agent could keep calling `search` forever. The default of 5 iterations is generous enough for multi-hop queries while bounding worst-case latency.
- **The `summarize` tool uses a separate LLM call.** This means the agent can combine information from multiple search results before composing a final answer. However, each summarize call adds latency. The agent should use it judiciously.
- **Tool execution must handle missing state.** Calling `_tool_search()` directly (outside the `run()` loop) requires `_wiki_id` to be set. Tests that exercise tools in isolation must set this state manually.
- **Sources are built from the tool trace, not retrieval results.** The agent's source list is derived from `search` and `lookup` arguments in the trace, not from the raw retrieval results. This produces cleaner source attribution aligned with what the agent actually looked up.

### CLI Mode Selection
- **Four modes cover all use cases.** `naive` (vector-only), `hybrid` (vector + BM25), `adaptive` (complexity-routed), and `agent` (always multi-step) give users fine-grained control over query strategy. The default is configurable via `adaptive.default_mode`.
- **The `--mode` flag overrides config.** Users can always specify a mode explicitly, regardless of the config default. This is essential for debugging and A/B testing.

## Session 10 -- Testing, Validation, and Demo

### Test Suite Growth
- **239 tests across 13 test files.** The suite grew from 56 tests (pre-Phase 8) to 239 after Phases 8-11. Each phase added focused test files: `test_bm25_index.py`, `test_rrf_merger.py`, `test_hybrid_retriever.py`, `test_query_transformer.py`, `test_reranker.py`, `test_backlink_extractor.py`, `test_knowledge_graph.py`, `test_feedback_loop.py`, `test_adaptive_pipeline.py`, `test_agent.py`.
- **Mock-heavy tests keep the suite fast.** All 239 tests run in under 20 seconds because they mock external dependencies (LLM, vector store, network). No live Ollama or ChromaDB calls during CI.
- **Tests validate behaviour, not implementation.** Good tests check the observable contract (return shapes, side effects, error handling) rather than internal state. This allows refactoring without breaking tests.

### Validation Strategy
- **Unit tests validate code paths; integration tests validate data flows.** The unit tests prove each component works in isolation. Live validation (indexing a wiki, querying it, checking output) proves the components work together. Both are necessary.
- **Hybrid vs naive comparison needs a proper-noun query.** Queries like "Who are the VIPs?" are ideal because BM25 excels at exact keyword matching for names. The comparison function in the demo notebook makes this easy to run and inspect.
- **Agent validation needs multi-hop questions.** Questions like "How do X, Y, and Z relate?" require multiple tool calls (search, lookup, summarize) before finishing. The test suite validates this with mocked LLM responses that simulate multi-step tool use.

### Demo Notebook Design
- **Incremental sections mirror the phase progression.** The demo starts with basic query (Phase 1-7), adds hybrid comparison (Phase 8), summaries and backlinks (Phase 10a), and adaptive/agent modes (Phase 11). This makes the demo a living document of the system's capabilities.
- **Helper functions reduce cell verbosity.** `ask()`, `show_sources()`, `compare_modes()`, `classify_and_ask()`, and `ask_with_agent()` encapsulate common patterns. Each cell stays focused on one concept.
- **The demo notebook should work with or without live data.** If no wikis are indexed, the query cells will return "no information found" gracefully. The notebook does not crash on empty state.

## Session 11 -- Demo Notebook: Externalised Wiki Config

### Externalising Notebook Configuration
- **Hardcoded wiki configs in notebook cells are fragile.** Editing a JSON-like list inside a notebook cell is error-prone and couples the demo to specific wikis. Moving wiki definitions to a separate YAML file (`config/demo_wikis.yaml`) lets users add, remove, or change wikis without touching notebook source.
- **The registration cell must handle duplicates, not block on them.** The original design skipped the entire registration block if ANY wiki existed. This prevented adding new wikis to an already-populated registry. The fix: check each wiki individually against `registry.list_wikis()` and skip only the ones that already exist.
- **Three-way reporting (new / skipped / failed) makes the registration cell self-documenting.** Users can see at a glance which wikis were added, which were already present, and which failed (with the error). This is more useful than a single pass/fail message.

### Notebook JSON Truncation
- **Editing Jupyter notebooks as raw JSON is dangerous.** An `edit` operation that replaces a cell can silently drop subsequent cells if the JSON structure is not preserved correctly. Always write the full notebook file rather than patching individual cells, or verify the cell count after editing.

### .gitignore Completeness
- **Data directories created by `setup.sh` should all be in `.gitignore`.** `data/bm25/`, `data/feedback/`, and `data/knowledge_graph.db` were missing from `.gitignore` even though `setup.sh` creates them. A periodic audit of `setup.sh` mkdir calls against `.gitignore` entries prevents accidentally committing generated data.

### Query Quality and Model Limitations
- **Small local models struggle with multi-chunk synthesis.** Mistral 7B tends to blend information across retrieved chunks, producing answers that mix details from unrelated pages. Stronger models (llama3.1:8b, mistral-nemo:12b, qwen2.5:14b) or cloud LLMs (Claude) handle this better.
- **LLM-as-a-judge evaluation is a future consideration.** Without paid API keys for a strong judge model, automated answer quality scoring is not feasible yet. Once API access is available, an evaluation pipeline that scores answers on faithfulness, relevance, and coherence would provide objective quality metrics and enable systematic comparison across retrieval modes and model choices.

## Session 12 -- Evaluation Framework and Retrieval Quality Tuning

### Evaluation Dataset Design
- **Ground-truth page titles must match wiki exactly.** The wiki uses "Glass Stepping Stones" but the dataset had "Glass Bridge"; "Han Mi-nyeo" not "Han Mi Nyo"; "Season 1 (Squid Game)" not "Squid Game (season 1)". Always verify titles against the actual wiki pages before creating eval samples.
- **Title normalization must be forgiving.** Wikis use inconsistent hyphenation and spacing ("Cho Sang-woo" vs "Cho Sang Woo"). Normalizing by lowercasing, replacing hyphens with spaces, and collapsing whitespace enables fuzzy matching without false positives. Use `unicodedata.normalize("NFC")` first to handle Unicode variants.
- **Difficulty buckets should be balanced.** 10 simple (single-entity lookup), 8 medium (multi-entity or relationship), 10 complex (multi-hop reasoning). Complex queries start at 0.000 recall -- they require multi-step retrieval that the current single-query pipeline cannot handle.

### BM25 Tokenization
- **`query.lower().split()` leaves punctuation attached.** "game?" becomes a different token from "game". Use a regex like `re.compile(r"[a-z0-9]+")` to strip all non-alphanumeric characters. This is the single biggest BM25 fix -- scores went from all-0.000 to meaningful values.
- **Tokenization must be identical at index and query time.** The `_tokenize()` function must be used in `build()`, `load()`, and `search()`. If index and query use different tokenizers, BM25 scores will be wrong.

### Vector Retrieval with L2 Distance
- **L2 distances for nomic-embed-text can be 200+.** The default `Retriever` max_distance of 1.5 filters out everything. When using L2 distance, set `max_distance: null` in config (disables filtering) or switch to cosine distance.
- **HybridRetriever must propagate max_distance to its internal Retriever.** The RAGPipeline correctly resolves `max_distance=None` from config, but HybridRetriever was creating its internal Retriever with the hardcoded default (1.5). Every vector result was filtered out, making hybrid effectively BM25-only.
- **Noisy vector results degrade hybrid fusion.** With L2 distances 200+, the vector results are essentially random. Equal-weight RRF fusion (vector_weight=1.0, bm25_weight=1.0) dilutes the BM25 signal. Setting vector_weight=0.0 (BM25-only) produced the best results for this embedding/distance combination.

### Per-Wiki Config Overrides
- **Per-wiki overrides must reach RAGPipeline.** If RAGPipeline reads config internally from file, wiki-specific settings like hybrid weights and query expansion are ignored. Adding a `config: dict | None = None` parameter lets callers pass pre-merged config.
- **Deep merge is needed for nested overrides.** A simple `dict.update()` replaces nested dicts entirely. A recursive `_deep_merge(base, override)` preserves unset keys in nested sections (e.g., overriding `retrieval.mode` without losing `retrieval.top_k`).

### LLM Reranking Limitations
- **Small models (mistral 7B) are unreliable score parsers.** The LLM outputs passage numbers mixed with scores ("Passage 1: 7, Passage 2: 5") and the regex `re.findall(r"\d+")` extracts both. The fix: (1) strict prompt ("OUTPUT ONLY a JSON array"), (2) try embedded JSON array extraction first, (3) filter extracted numbers to valid score range (0-10).
- **Reranking can hurt more than help with weak judges.** The LLM sometimes demotes relevant results. With mistral, disabling reranking produced better MRR than enabling it. Reranking requires a model strong enough to reliably distinguish relevance levels.

### Retrieval Quality Plateau
- **The biggest gains came from data fixes, not algorithm changes.** Fixing BM25 tokenization (0.000 -> 0.238 recall) and correcting eval dataset titles were the two largest improvements. Query expansion added a smaller but consistent boost (0.238 -> 0.298).
- **Complex queries (multi-hop) remain at 0.000-0.125 recall.** These require the retrieval agent or adaptive pipeline to execute multiple search steps. Single-query retrieval cannot answer "Which characters survive all six games?" because the answer spans multiple pages.
- **Vector embedding quality is the bottleneck.** The nomic-embed-text + L2 distance combination produces very high distances (200+), meaning embeddings are not well-suited for this content type. Better embeddings or cosine distance would likely improve vector retrieval significantly, but require re-indexing.

### Phrase-Based Answer Scoring
- **Read passing answers, not only failures.** A rule that looks for "unfinished" passed "Player 222 won Season 2, but the games are unfinished". Add contradicting phrases to `must_not_include`, and avoid single words such as "no" or "not".
- **Rescore the baseline when a rule changes.** Otherwise the comparison mixes two rulers.
