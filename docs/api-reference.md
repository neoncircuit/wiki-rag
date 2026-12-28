# API Reference

## HTTP API

The FastAPI application in `apps/backend-py` currently exposes a health stub for local frontend integration. Wiki register, index, query, and evaluation remain on the Click CLI.

Start the API from the repository root:

```bash
python -m uvicorn api:app --app-dir apps/backend-py --host 0.0.0.0 --port 8000
```

### `GET /health`

Liveness check used by process monitors and the Next.js placeholder page.

Preferred local URL:

```bash
curl http://localhost:8000/health
```

Successful response:

```json
{"status": "ok"}
```

| Item | Value |
|------|-------|
| Method | `GET` |
| Path | `/health` |
| Success status | `200` |
| Success body | `{"status": "ok"}` |

CORS allows the documented frontend origin `http://localhost:3000`. When `make dev` selects a fallback frontend port, it sets `FRONTEND_ORIGIN` so the health page can call the API from that origin.

## CLI -- `apps/backend-py/main.py`

Entry point for wiki register, list, index, query, evaluation, and removal. Built with `click`. Run commands from the repository root.

Show CLI help:

```bash
python apps/backend-py/main.py [OPTIONS] COMMAND [ARGS]
```

### Global Options

| Flag | Description |
|------|-------------|
| `--version` | Show version (0.1.0) |
| `--help` | Show help message |

### Commands

#### `register`

Register a new wiki.

Register command:

```bash
python apps/backend-py/main.py register <wiki_id> <name> <base_url>
```

| Argument | Description |
|----------|-------------|
| `wiki_id` | Unique slug (lowercase alphanumeric + hyphens, 1-50 chars) |
| `name` | Human-readable display name |
| `base_url` | MediaWiki root URL (must start with `http://` or `https://`) |

#### `list`

Show all registered wikis.

List command:

```bash
python apps/backend-py/main.py list
```

#### `index`

Ingest and index a registered wiki.

Index command:

```bash
python apps/backend-py/main.py index <wiki_id> [--with-summaries]
```

| Argument | Description |
|----------|-------------|
| `wiki_id` | Slug of the wiki to index |
| `--with-summaries` | Generate page-level summaries using LLM (default: false). |

When `--with-summaries` is enabled:
1. Ingestor calls `WikiSummarizer` to generate summaries for up to 100 pages
2. Summaries are stored in a dedicated `{wiki_id}_summaries` ChromaDB collection
3. Enables two-stage retrieval: page summaries first, then detailed chunks

Note: Summary generation requires an LLM (Ollama or Claude) and adds significant processing time. Use selectively for wikis where page-level overviews are valuable. |

#### `query`

Query a registered wiki with a natural language question.

Query command:

```bash
python apps/backend-py/main.py query <wiki_id> "<question>" [--top-k N] [--provider PROVIDER]
```

| Argument | Description |
|----------|-------------|
| `wiki_id` | Slug of the wiki to query |
| `question` | Natural language question (quote if it contains spaces) |

| Option | Default | Description |
|--------|---------|-------------|
| `--top-k` | `5` | Number of chunks to retrieve |
| `--provider` | From config | LLM provider: `ollama` or `claude` |

#### `remove`

Remove a wiki and its vector collection(s).

Remove command:

```bash
python apps/backend-py/main.py remove <wiki_id>
```

| Argument | Description |
|----------|-------------|
| `wiki_id` | Slug of the wiki to remove |

Removes the wiki from the registry and deletes its ChromaDB collection(s), summary collection (`{wiki_id}_summaries`), and BM25 index (if in hybrid mode).

#### `eval`

Evaluate RAG pipeline quality against a ground-truth dataset.

Eval command:

```bash
python apps/backend-py/main.py eval <wiki_id> [--mode MODE] [--pipeline-mode MODE] [--provider PROVIDER] [options]
```

| Argument | Description |
|----------|-------------|
| `wiki_id` | Slug of the wiki to evaluate |

| Option | Default | Description |
|--------|---------|-------------|
| `--dataset` | Auto-resolve | Path to eval dataset JSONL |
| `--mode` | `full` | Evaluation scope: `full`, `retrieval`, `generation` |
| `--pipeline-mode` | `naive` | Pipeline variant: `naive`, `hybrid`, `adaptive`, `agent` |
| `--provider` | From config | RAG LLM provider |
| `--judge-provider` | Same as provider | Judge LLM provider |
| `--top-k` | `5` | Number of chunks to retrieve |
| `--output` | Auto-generated | Write results JSON to this path |
| `--no-mlflow` | `false` | Disable MLFlow logging |

#### `analyze-quality`

Compare retrieval and answer quality for paired specific and vague prompts that share the same information need and expected sources.

Analyze-quality command:

```bash
python apps/backend-py/main.py analyze-quality <wiki_id> [--mode MODE] [--pipeline-mode MODE] [options]
```

| Argument | Description |
|----------|-------------|
| `wiki_id` | Slug of the wiki to analyse. Pairs for other wiki IDs are ignored. |

| Option | Default | Description |
|--------|---------|-------------|
| `--dataset` | Auto-resolve | Path to paired JSONL. Defaults to `data/eval/{wiki_id}_paired.jsonl`, then the bundled config copy. |
| `--mode` | `retrieval` | Analysis scope: `retrieval`, `generation`, or `full` |
| `--pipeline-mode` | `naive` | Pipeline variant: `naive` or `hybrid` |
| `--provider` | From config | RAG LLM provider |
| `--judge-provider` | Same as provider | Judge LLM provider, used when generation scoring is requested |
| `--top-k` | `5` | Number of chunks to retrieve |
| `--output` | Auto-generated | Write results JSON to this path |

The JSON report includes per-pair retrieval metrics, optional generation metrics, and `mean_gap` values computed as specific minus vague.

#### `analyze-newcomers`

Score questions from users who know nothing about the show. Scoring is deterministic and uses no LLM judge.

Analyze-newcomers command:

```bash
python apps/backend-py/main.py analyze-newcomers squid-game
```

| Option | Default | Description |
|--------|---------|-------------|
| `--dataset` | Auto-resolve | Path to newcomer JSONL. Defaults to `data/eval/{wiki_id}_newcomer.jsonl`, then the bundled config copy. |
| `--split` | `tune` | `tune`, `holdout`, or `all`. Use `holdout` only to measure finished work. |
| `--provider` | From config | RAG LLM provider |
| `--model` | From config | Override the chat model |
| `--top-k` | `5` | Number of chunks to retrieve |
| `--repeats` | `1` | Runs per question. Scores are averaged because answers vary between runs. |
| `--output` | Auto-generated | Write results JSON to this path |
| `--no-mlflow` | `false` | Disable MLFlow logging |

| Metric | Meaning |
|--------|---------|
| `answer_pass` | The answer contains the required facts, no known wrong answer, and no citation of an avoided page. A question that needs clarifying passes only when the result sets `needs_clarification` and offers the expected options. |
| `source_hit` | At least one acceptable page was retrieved. |
| `mrr` | Reciprocal rank of the first acceptable page. |
| `avoided_source_cited` | The answer cites a page it should not use, such as a spin-off. Lower is better. |

#### `model-fit`

Check whether candidate Ollama tags or llmfit catalog names fit this machine. Requires the optional host `llmfit` binary on `PATH`. This command reports hardware suitability only.

Model-fit command:

```bash
python apps/backend-py/main.py model-fit mistral qwen2.5:7b
```

| Argument | Description |
|----------|-------------|
| `models` | One or more Ollama tags or llmfit catalog names |

| Option | Default | Description |
|--------|---------|-------------|
| `--max-context` | `8192` | Context cap passed to llmfit memory estimation |

---

## `apps/backend-py/src/registry/registry.py`

### `WikiRegistry`

**Constructor**: `WikiRegistry(registry_path: Path = Path("data/registry.yaml"))`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `register` | `(wiki_id: str, name: str, base_url: str)` | `dict` | Register a new wiki. Validates ID format and URL. Persists to `data/registry.yaml`. |
| `get_wiki` | `(wiki_id: str)` | `dict \| None` | Look up a single wiki by slug. |
| `list_wikis` | `()` | `list[dict]` | Return all registered wiki entries. |
| `update_status` | `(wiki_id: str, status: str, last_indexed: datetime \| None)` | `dict` | Update status (`registered`, `indexed`, `error`). Auto-sets `last_indexed` to current UTC time when status is `indexed`. |
| `remove_wiki` | `(wiki_id: str)` | `dict` | Remove a wiki from the registry and persist. |

### Registry Entry Schema

```yaml
id: "runescape"
name: "RuneScape Wiki"
base_url: "https://runescape.wiki"
status: "indexed"           # registered | indexed | error
last_indexed: "2026-04-06T12:00:00+00:00"
```

---

## `apps/backend-py/src/ingestion/mediawiki_client.py`

### `MediaWikiClient`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `fetch_all_page_titles` | `(namespace: int = 0, min_length: int = 50)` | `Generator[str]` | Yield all page titles, paginating automatically via `continue` tokens. |
| `fetch_page_content` | `(title: str)` | `dict \| None` | Fetch wikitext and metadata for a single page. Returns `None` on missing/error pages. |
| `fetch_pages_batch` | `(titles: list[str])` | `list[dict]` | Fetch content for multiple pages in a single API call (up to 50 titles). |

---

## `apps/backend-py/src/ingestion/preprocessor.py`

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `preprocess_wikitext` | `(wikitext: str)` | `str` | Clean raw wikitext into plain text. Removes templates, HTML, categories, resolves links. |

---

## `apps/backend-py/src/ingestion/ingestor.py`

### `Ingestor`

**Constructor**: `Ingestor(registry, rate_limiter=None, cache=None, chunk_size_tokens=None, chunk_overlap_tokens=None)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `ingest` | `(wiki_id: str, generate_summaries: bool = False)` | `dict` | Full ingestion pipeline. Returns `{wiki_id, pages_fetched, chunks, summaries?}`. When `generate_summaries=True`, generates LLM summaries for up to 100 pages. |

During ingestion, `extract_backlinks()` is called on raw wikitext before preprocessing. Extracted backlinks are stored in each chunk's `metadata.backlinks` field.

---

## `apps/backend-py/src/indexing/vector_store.py`

### `VectorStore`

**Constructor**: `VectorStore(persist_directory=None, embedding_function=None)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `upsert_chunks` | `(wiki_id: str, chunks: list[dict])` | `int` | Insert or update chunks in the wiki's ChromaDB collection. Returns count of upserted chunks. Skips empty chunks. |
| `query` | `(wiki_id: str, query_text: str, top_k: int = 5)` | `list[dict]` | Search the wiki's collection. Each result has `text`, `metadata`, `distance`. |
| `delete_collection` | `(wiki_id: str)` | `bool` | Delete the wiki's collection. Returns `False` if it did not exist. |
| `get_collection` | `(wiki_id: str)` | `dict \| None` | Get collection metadata (`name`, `count`). Returns `None` if not found. |
| `get_all_chunks` | `(wiki_id: str)` | `list[dict]` | Extract all chunks from a wiki's collection for re-indexing. Returns list of dicts with `text` and `metadata` keys. |

---

## `apps/backend-py/src/indexing/ollama_embedder.py`

### `OllamaEmbedder`

**Constructor**: `OllamaEmbedder(model="nomic-embed-text", base_url="http://localhost:11434", timeout=60, max_input_chars=5000)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `embed` | `(text: str, prefix: str = "")` | `list[float]` | Embed a single text string via Ollama. Truncates at `max_input_chars`. Retries on context overflow. |
| `embed_batch` | `(texts: list[str], prefix: str = "")` | `list[list[float]]` | Embed a batch of strings sequentially via `/api/embeddings`. |
| `dimension` | property | `int \| None` | Embedding vector dimension (queried dynamically). |

### `OllamaEmbeddingFunction`

**Constructor**: `OllamaEmbeddingFunction(model, base_url, timeout, batch_size=8, document_prefix="", query_prefix="", max_input_chars=5000)`

ChromaDB-compatible adapter. Implements three interfaces required by ChromaDB:

| Method | Signature | Description |
|--------|-----------|-------------|
| `__call__` | `(input: list[str])` | Embed documents (used during indexing with `document_prefix`). |
| `embed_documents` | `(documents=None, input=None)` | ChromaDB document embedding interface. |
| `embed_query` | `(text="", input="")` | ChromaDB query embedding interface (uses `query_prefix`). |

---

## `apps/backend-py/src/retrieval/retriever.py`

### `Retriever`

**Constructor**: `Retriever(vector_store, default_top_k=5, max_distance=None)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `transform` | `(query: str, methods: list[str] \| None = None, expansion_count: int = 3)` | `dict` | Apply multiple transformations. Returns dict with `original_query`, `expanded_queries`, and `hypothetical_document` fields. |

### Query Transformation Methods

| Method | Description | When to Use |
|---------|-------------|--------------|
| `expand` | Generate 2-3 paraphrases of the query via LLM | Queries with unclear phrasing, multiple valid interpretations |
| `hyde` | Hypothetical Document Embeddings - generate a hypothetical passage that would answer the query, then embed that passage instead of the query | Complex semantic queries where embedding alone may miss relevance |

---

## `apps/backend-py/src/knowledge/__init__.py`

Package initialization for knowledge extraction utilities.

Exports:
- `extract_backlinks`: Extract wikilinks from wikitext
- `WikiSummarizer`: Generate page-level summaries using LLM
- `SummaryStore`: Store and retrieve page summaries

---

## `apps/backend-py/src/knowledge/backlink_extractor.py`

Functions for extracting MediaWiki wikilinks.

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `extract_backlinks` | `(wikitext: str, source_page: str) -> list[str]` | Extract all wikilinks from wikitext, filtering out special namespaces and deduplicating. |
| `extract_link_target` | `(link_markup: str) -> str` | Extract the target page from wikilink markup ([[Target]] or [[Target|Display]]). |
| `is_valid_link` | `(link: str) -> bool` | Check if a link is a valid internal wikilink (filters out Category:, File:, Template:, etc.). |

---

## `apps/backend-py/src/knowledge/summarizer.py`

### `WikiSummarizer`

Generates dense, factual summaries of wiki pages using LLM.

**Constructor**: `WikiSummarizer(llm)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `llm` | `BaseLLM` | Required | LLM provider for generating summaries. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `summarize_page` | `(page_title: str, page_text: str, max_sentences: int = 5) -> str` | Generate a concise summary (3-5 sentences) of a single page. |
| `summarize_batch` | `(pages: list[dict], max_sentences: int = 5) -> list[dict]` | Generate summaries for multiple pages. Returns list with `title` and `summary` keys. |

**Summary Characteristics**:
- Dense, factual overviews suitable for page-level retrieval
- Low temperature (0.2) for consistency
- 3-5 sentences per summary
- Excludes lists, details, and minor information

---

## `apps/backend-py/src/knowledge/summary_store.py`

### `SummaryStore`

Stores and retrieves page-level summaries using ChromaDB.

**Constructor**: `SummaryStore(vector_store)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `vector_store` | `VectorStore` | Required | The vector store instance for storage. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `upsert_summaries` | `(wiki_id: str, summaries: list[dict]) -> int` | Store page summaries in a dedicated collection `{wiki_id}_summaries`. Each summary contains `title` and `summary`. |
| `search_summaries` | `(wiki_id: str, query: str, top_k: int = 5) -> list[dict]` | Search page summaries for a query. Returns results with `text`, `metadata`, and `distance`. |
| `delete_collection` | `(wiki_id: str) -> bool` | Delete the summary collection for a wiki. Returns `True` if collection existed and was deleted. |

**Two-Stage Retrieval**:
1. Search page summaries for broad topic matching
2. Retrieve detailed chunks from top-matching pages

This enables page-level overview before diving into chunk-level details.

---

## `apps/backend-py/src/knowledge/knowledge_graph.py`

### `KnowledgeGraph`

SQLite-backed knowledge graph for wiki page relationships. Stores backlinks between pages, page metadata, and supports graph traversal for multi-hop related page discovery.

**Constructor**: `KnowledgeGraph(db_path=None)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `db_path` | `Path` or `str` | `"data/knowledge_graph.db"` | Path to the SQLite database file. Parent directory is created automatically. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `upsert_backlinks` | `(wiki_id, source_page, backlinks, page_url=None, page_id=None, chunk_count=0)` | `int` | Insert or update backlinks for a page. Full replacement of existing backlinks. Auto-creates target page metadata. Returns count of upserted backlinks. |
| `get_backlink_count` | `(wiki_id, page_title)` | `int` | Count how many pages link to a given page. |
| `get_outlink_count` | `(wiki_id, page_title)` | `int` | Count how many pages a given page links to. |
| `get_backlinks` | `(wiki_id, page_title, limit=50)` | `list[str]` | Get all pages that link to a given page. |
| `get_outlinks` | `(wiki_id, page_title, limit=50)` | `list[str]` | Get all pages that a given page links to. |
| `get_related_pages` | `(wiki_id, page_title, depth=1, max_results=50)` | `list[dict]` | Discover related pages via shared backlinks. BFS traversal. Returns dicts with `page_title`, `backlink_count`, `shared_targets`, `depth`. |
| `get_page_metadata` | `(wiki_id, page_title)` | `dict or None` | Retrieve metadata for a single page. |
| `get_wiki_page_count` | `(wiki_id)` | `int` | Count pages stored for a wiki. |
| `delete_wiki` | `(wiki_id)` | `int` | Delete all data for a wiki. Returns count of deleted pages. |
| `close` | `()` | `None` | Close the database connection. |

### Database Schema

Three tables: `page_metadata` (composite PK: `wiki_id, page_title`), `backlinks` (composite PK: `wiki_id, source_page, target_page` with FK to `page_metadata`), and `concept_mentions` (composite PK: `wiki_id, page_title, concept` with FK to `page_metadata`). Uses WAL journal mode and foreign key enforcement with CASCADE deletes.

---

## `apps/backend-py/src/retrieval/bm25_index.py`

### `BM25Index`

Per-wiki sparse keyword retrieval index. Uses the `rank-bm25` library for BM25 scoring.

**Constructor**: `BM25Index(data_dir=None)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `build` | `(wiki_id: str, chunks: list[dict])` | `None` | Build and persist a BM25 index. Chunks must have `text` and `metadata` (with `page_title` and `chunk_index`). Persists to `data/bm25/{wiki_id}_bm25.json`. |
| `load` | `(wiki_id: str)` | `bool` | Load a persisted index from disk. Returns `True` if successful, `False` if no index exists. |
| `search` | `(wiki_id: str, query: str, top_k: int = 5)` | `list[dict]` | Search for chunks matching the query. Returns ranked results with `text`, `metadata`, `score` (BM25 score). Auto-loads index if not already in memory. |
| `delete` | `(wiki_id: str)` | `bool` | Delete index from memory and disk. Returns `True` if index existed. |

---

## `apps/backend-py/src/retrieval/rrf_merger.py`

### `reciprocal_rank_fusion`

Stateless function that merges multiple ranked result lists using RRF.

**Signature**: `reciprocal_rank_fusion(result_lists: list[list[dict]], k: int = 60, weights: list[float] | None = None) -> list[dict]`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `result_lists` | `list[list[dict]]` | Required | List of ranked result lists (one per retrieval system) |
| `k` | `int` | `60` | RRF smoothing constant. Higher values flatten rank differences |
| `weights` | `list[float] | None` | `None` | Per-list weights. Defaults to `1.0` for each list |

**Returns**: Merged result list sorted by `rrf_score` (descending). Duplicates (by `page_title::chunk_index`) are merged by summing RRF scores.

---

## `apps/backend-py/src/retrieval/hybrid_retriever.py`

### `HybridRetriever`

Combines vector and BM25 retrieval via RRF. Provides the same interface as `Retriever`.

**Constructor**: `HybridRetriever(vector_store, bm25_index, default_top_k=5, fetch_multiplier=3, rrf_k=60, vector_weight=1.0, bm25_weight=1.0)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `vector_store` | `VectorStore` | Required | Vector store for semantic retrieval |
| `bm25_index` | `BM25Index` | Required | BM25 index for keyword retrieval |
| `default_top_k` | `int` | `5` | Number of final results after fusion |
| `fetch_multiplier` | `int` | `3` | Fetch `top_k * multiplier` from each source before RRF |
| `rrf_k` | `int` | `60` | RRF smoothing constant |
| `vector_weight` | `float` | `1.0` | Weight for vector retrieval results |
| `bm25_weight` | `float` | `1.0` | Weight for BM25 retrieval results |
| `max_distance` | `float or None` | `None` | Maximum distance threshold for vector retrieval within hybrid. Passed to internal Retriever. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `retrieve` | `(wiki_id: str, query: str, top_k: int \| None = None)` | `list[dict]` | Hybrid search via vector + BM25 + RRF. Returns results with `rrf_score` (descending). |

---

## `apps/backend-py/src/retrieval/query_transformer.py`

### `QueryTransformer`

Transforms queries using LLM-powered expansion and HyDE to improve retrieval quality.

**Constructor**: `QueryTransformer(llm)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `llm` | `BaseLLM` | Required | LLM provider for generating transformations |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `expand` | `(query: str, count: int = 3)` | `list[str]` | Generate paraphrased queries via LLM. Returns original + paraphrases. |
| `hypothetical_document` | `(query: str)` | `str` | Generate hypothetical document for query (HyDE). Returns passage text. |
| `transform` | `(query: str, methods: list[str] \| None = None, expansion_count: int = 3)` | `dict` | Apply multiple transformations. Returns dict with `original_query`, `expanded_queries`, and `hypothetical_document` fields. |

### Query Transformation Methods

| Method | Description | When to Use |
|---------|-------------|--------------|
| `expand` | Generate 2-3 paraphrases of the query via LLM | Queries with unclear phrasing, multiple valid interpretations |
| `hyde` | Hypothetical Document Embeddings - generate a hypothetical passage that would answer the query, then embed that passage | Complex semantic queries where embedding alone may miss relevance |

---

## `apps/backend-py/src/retrieval/reranker.py`

### `LLMReranker`

Reranks retrieved chunks using LLM relevance scoring for improved precision.

**Constructor**: `LLMReranker(llm)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `llm` | `BaseLLM` | Required | LLM provider for relevance scoring |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `rerank` | `(query: str, candidates: list[dict], top_k: int = 5)` | `list[dict]` | Rerank candidates by LLM relevance scoring. Returns list with `rerank_score` field, sorted by score descending. |

### Reranking Process

1. Asks LLM to score each candidate's relevance to the query on a scale of 0-10
2. Parses LLM response (supports JSON array, comma-separated, and plain number formats)
3. Re-sorts candidates by score and returns top-k
4. Adds `rerank_score` field to each candidate

---

## `apps/backend-py/src/evaluation/`

### `EvalDataset`

Loads and validates JSONL ground-truth evaluation datasets.

**Constructor**: `EvalDataset(path: str | Path)`

Each line in the JSONL file must contain `query`, `expected_sources` (list of page titles), `difficulty` (`simple`, `medium`, or `complex`), and optionally `expected_answer`.

| Method / Property | Signature | Returns | Description |
|---------------------|-----------|---------|-------------|
| `__len__` | `()` | `int` | Number of examples in the dataset. |
| `__iter__` | `()` | `Iterator[dict]` | Iterate over dataset examples. |

---

### `RetrievalEvaluator`

Computes retrieval quality metrics by comparing retrieved chunk titles against expected source titles.

**Constructor**: `RetrievalEvaluator()`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `evaluate` | `(retrieved_titles: list[str], expected_titles: list[str])` | `dict` | Returns dict with `recall`, `precision`, `mrr`, `found` (list), `missing` (list). Title normalization (lowercase, whitespace collapse) is applied before matching. |

---

### `GenerationEvaluator`

Scores generated answers using an LLM judge across multiple quality dimensions.

**Constructor**: `GenerationEvaluator(judge: LLMJudge)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `judge` | `LLMJudge` | Required | LLM judge instance for scoring answers. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `evaluate` | `(query: str, answer: str, context: str, sources: list[dict])` | `dict` | Returns dict with `faithfulness`, `relevance`, `coherence`, `completeness` scores (0-1 scale). |

---

### `LLMJudge`

LLM-based scoring rubric for evaluating answer quality.

**Constructor**: `LLMJudge(llm: BaseLLM)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `llm` | `BaseLLM` | Required | LLM provider used for scoring. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `score_answer` | `(query: str, answer: str, context: str, rubric: str \| None = None)` | `dict` | Returns dict of dimension scores (faithfulness, relevance, coherence, completeness) on a 0-1 scale. Uses temperature 0.0 for deterministic scoring. |

---

### `PipelineEvaluator`

Orchestrates end-to-end evaluation runs against a dataset, coordinating retrieval and generation evaluation.

**Constructor**: `PipelineEvaluator(retrieval_evaluator: RetrievalEvaluator, generation_evaluator: GenerationEvaluator)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `retrieval_evaluator` | `RetrievalEvaluator` | Required | Evaluator for retrieval metrics. |
| `generation_evaluator` | `GenerationEvaluator` | Required | Evaluator for generation metrics. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `evaluate` | `(dataset: EvalDataset, wiki_id: str, pipeline_query_fn: Callable, mode: str = "full", top_k: int = 5)` | `EvalReport` | Run evaluation against the dataset. `mode` controls scope (`full`, `retrieval`, `generation`). Returns an `EvalReport` with aggregate and per-example metrics. |
| `save_results` | `(report: EvalReport, path: str)` (static) | `None` | Serialize an `EvalReport` to JSON at the given path. |

---

### `MLFlowTracker`

Logs evaluation results to an MLFlow tracking server for experiment comparison.

**Constructor**: `MLFlowTracker(experiment_name: str, tracking_uri: str)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `experiment_name` | `str` | Required | MLFlow experiment name. |
| `tracking_uri` | `str` | Required | MLFlow tracking server URI. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `log_run` | `(report: EvalReport)` | `str` | Log all metrics from an `EvalReport` to MLFlow. Returns the MLFlow run ID. |

---

### `PairedDataset`

Loads JSONL rows that pair a specific prompt with a vague prompt for the same information need.

**Constructor**: `PairedDataset(path: str | Path)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `for_wiki` | `(wiki_id: str)` | `list[PairedEvalSample]` | Return pairs whose `wiki_id` matches exactly. |

### `PairedQualityAnalyzer`

Runs both prompts in each pair against one wiki and reports retrieval metrics, optional generation metrics, and specific-minus-vague gaps.

**Constructor**: `PairedQualityAnalyzer(retrieval_evaluator=None, generation_evaluator=None)`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `analyze` | `(dataset, wiki_id, pipeline_query_fn, pipeline_mode="naive", mode="retrieval", model="unknown", judge_model="", top_k=5)` | `QualityAnalysisReport` | Score paired prompts for one wiki. |
| `save_results` | `(report: QualityAnalysisReport, output_path)` | `None` | Write the paired report as JSON. |

---

## `apps/backend-py/src/pipeline/rag_pipeline.py`

### `RAGPipeline`

**Constructor**: `RAGPipeline(llm, vector_store, default_top_k=5, max_distance=None, max_context_tokens=4000, retrieval_mode=None)`

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `llm` | `BaseLLM` | Required | LLM provider instance |
| `vector_store` | `VectorStore` | Required | Vector store for retrieval |
| `default_top_k` | `int` | `5` | Number of chunks to retrieve |
| `max_distance` | `float | None` | `None` | Maximum distance threshold for filtering |
| `max_context_tokens` | `int` | `4000` | Token budget for formatted context |
| `retrieval_mode` | `str` or `None` | `None` | Retrieval mode: `"vector"` or `"hybrid"`. `None` reads `retrieval.mode` from config. |
| `config` | `dict or None` | `None` | Configuration override dict. When provided, reads retrieval and advanced_retrieval settings from it instead of loading from file. |

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `query` | `(wiki_id: str, question: str, top_k: int \| None = None, max_tokens: int = 1024, temperature: float = 0.3)` | `dict` | End-to-end RAG query. Returns `{answer, sources, usage, evidence_quality}`. Empty retrieval returns an insufficiency answer without calling the generator. |

Parameters `retrieval_mode`, `top_k`, `max_distance`, and `max_context_tokens` are loaded from `config/model_config.yaml` under the `retrieval` section if not provided explicitly.

### Query Result Schema

```python
{
    "answer": "The max combat level in RuneScape is 138...",
    "sources": [
        {
            "page_title": "Combat level",
            "page_url": "https://runescape.wiki/wiki/Combat_level",
            "distance": 0.42,
            "chunk_preview": "The combat level is calculated from..."
        }
    ],
    "usage": {
        "input_tokens": 1024,
        "output_tokens": 87
    }
}
```

---

## `apps/backend-py/src/llm/base.py`

### `BaseLLM` (Abstract)

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `generate` | `(prompt, system_prompt=None, max_tokens=1024, temperature=0.3)` | `str` | Generate a text completion. |
| `generate_with_sources` | `(prompt, system_prompt=None, max_tokens=1024, temperature=0.3)` | `dict` | Generate with usage metadata. Returns `{response, usage}`. |

### `LLMError`

Raised on API failures. Attributes: `provider` (str), `status_code` (int or None).

---

## `apps/backend-py/src/llm/ollama_client.py`

### `OllamaClient(BaseLLM)`

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `model` | str | `"mistral"` | Ollama model tag |
| `base_url` | str | `"http://localhost:11434"` | Ollama server URL |
| `timeout` | int | `120` | Request timeout in seconds |
| `num_ctx` | int | `8192` | Context window size for the model |
| `repeat_penalty` | float | `1.15` | Penalty for repeating tokens |

Validates that Ollama is running and the model is available at init time.

---

## `apps/backend-py/src/llm/claude_client.py`

### `ClaudeClient(BaseLLM)`

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `model` | str | `"claude-sonnet-4-20250514"` | Claude model ID |
| `max_tokens` | int | `1024` | Default max response tokens |
| `temperature` | float | `0.3` | Default sampling temperature |
| `api_key` | str or None | From `ANTHROPIC_API_KEY` env var | Anthropic API key |

---

## `apps/backend-py/src/handlers/error_handler.py`

### `ErrorCategory` (Enum)

`NETWORK`, `API`, `VALIDATION`, `FILESYSTEM`, `LLM`, `UNKNOWN`

### `WikiRagError`

Base exception. Attributes: `category` (ErrorCategory), `context` (dict).

### Decorators

| Decorator | Description |
|-----------|-------------|
| `@handle_error(message, category, reraise)` | Catches exceptions, logs them, optionally re-raises as `WikiRagError`. |
| `@retry_with_backoff(max_retries, backoff_factor, retryable_exceptions)` | Retries with exponential backoff (`delay = factor * 2^attempt`). |

---

## `apps/backend-py/src/utils/rate_limiter.py`

### `RateLimiter`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `wait` | `(host: str)` | `float` | Block until a request to `host` is permitted. Returns seconds waited. |
| `reset` | `(host: str = None)` | `None` | Reset token bucket for a host, or all hosts if `None`. |

---

## `apps/backend-py/src/utils/token_counter.py`

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `count_tokens` | `(text: str)` | `int` | Count tokens using tiktoken (cl100k_base encoding). |
| `count_tokens_batch` | `(texts: list[str])` | `list[int]` | Count tokens for multiple strings. |

---

## `apps/backend-py/src/utils/cache.py`

### `DiskCache`

| Method | Signature | Returns | Description |
|--------|-----------|---------|-------------|
| `get` | `(url: str, params: dict = None)` | `Any \| None` | Retrieve cached response. Returns `None` on miss or expiry. |
| `set` | `(url: str, data: Any, params: dict = None)` | `None` | Store a response in cache. |
| `clear` | `()` | `int` | Delete all cached entries. Returns count deleted. |
| `size` | `()` | `int` | Number of cached entries. |

Default TTL: 24 hours. Default path: `data/cache/`.

---

## `apps/backend-py/src/utils/logger.py`

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `setup_logging` | `(config_path: Path = None)` | `None` | Configure logging from YAML. Falls back to basic console config. |
| `get_logger` | `(name: str)` | `logging.Logger` | Get a named logger instance. |
