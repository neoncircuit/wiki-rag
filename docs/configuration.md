# Configuration Reference

## Configuration Files

All configuration lives under `config/` at the project root. Environment variables are loaded from `.env` (see `.env.example` for the template).

```mermaid
graph TD
    ENV[".env"] -->|"loaded by dotenv"| MAIN["main.py"]
    MC["config/model_config.yaml"] -->|"LLM, embeddings, chunking, vector store, retrieval"| MAIN
    LC["config/logging_config.yaml"] -->|"logging levels, handlers"| LOGGER["src/utils/logger.py"]
    PT["config/prompt_templates.yaml"] -->|"RAG system/user prompts"| PIPELINE["src/pipeline/rag_pipeline.py"]
    DW["config/demo_wikis.yaml"] -->|"wiki definitions"| NB["notebooks/demo.ipynb"]
```

---

## model_config.yaml

Path: `config/model_config.yaml`

### llm

Controls which LLM provider the CLI uses by default.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `provider` | string | `"ollama"` | LLM provider: `"ollama"` or `"claude"` |
| `model` | string | `"mistral"` | Model name (Ollama tag or Claude model ID) |
| `base_url` | string | `"http://localhost:11434"` | Ollama server URL (ignored for Claude) |
| `max_tokens` | int | `1024` | Maximum tokens in the LLM response |
| `temperature` | float | `0.3` | Sampling temperature (0.0 = deterministic) |
| `num_ctx` | int | `8192` | Context window size for the Ollama model |
| `repeat_penalty` | float | `1.15` | Penalty for repeating tokens (1.0 = disabled) |

### chunking

Controls how wikitext is split into RAG-friendly segments.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `chunk_size_tokens` | int | `512` | Target chunk size in tokens |
| `chunk_overlap_tokens` | int | `64` | Overlap between consecutive chunks |

### vector_store

Controls ChromaDB persistence, embedding function selection, and distance metric.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `provider` | string | `"chromadb"` | Vector database provider (only ChromaDB supported currently) |
| `persist_directory` | string | `"data/chroma"` | Directory where ChromaDB stores its data |
| `embedding_provider` | string | `"ollama"` | Which embedding function to use inside ChromaDB |
| `distance_metric` | string | `"l2"` | ChromaDB distance metric (`"l2"`, `"cosine"`, or `"ip"`) |
| `ollama.embedding_model` | string | `"nomic-embed-text"` | Ollama model for embeddings |
| `ollama.base_url` | string | `"http://localhost:11434"` | Ollama server URL |
| `ollama.query_prefix` | string | `""` | Prefix prepended to query texts during retrieval |
| `ollama.document_prefix` | string | `""` | Prefix prepended to document texts during indexing |

**Important**: Changing `embedding_provider`, `embedding_model`, `distance_metric`, or the embedding prefixes after data has been indexed will produce incompatible embeddings. Delete the existing collection and re-index if you switch providers.

### retrieval

Controls RAG pipeline retrieval behaviour.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `mode` | string | `"vector"` | Retrieval mode: `"vector"` (semantic search only) or `"hybrid"` (vector + BM25 combined via RRF) |
| `top_k` | int | `5` | Default number of chunks to retrieve per query |
| `max_distance` | float or null | `null` | Maximum distance threshold for retrieved chunks. Results exceeding this are filtered out. `null` disables filtering (recommended for L2 distance). |
| `max_context_tokens` | int | `4000` | Token budget for the formatted context block passed to the LLM. Chunks that would exceed this budget are dropped from the end of the list. |

#### retrieval.hybrid

Configuration for hybrid retrieval (vector + BM25). Only used when `retrieval.mode` is `"hybrid"`.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `fetch_multiplier` | int | `3` | Fetch `top_k * multiplier` candidates from each retriever (vector and BM25) before RRF fusion. Higher values improve recall at the cost of latency. |
| `rrf_k` | int | `60` | RRF (Reciprocal Rank Fusion) smoothing constant. Higher values flatten the differences between ranks. |
| `vector_weight` | float | `1.0` | Weight applied to vector retrieval results in RRF. |
| `bm25_weight` | float | `1.0` | Weight applied to BM25 retrieval results in RRF. |

---

## logging_config.yaml

Path: `config/logging_config.yaml`

Standard Python `logging.config.dictConfig` format. Key settings:

| Section | Default | Description |
|---------|---------|-------------|
| `root.level` | `INFO` | Global minimum log level |
| `handlers.console.level` | `INFO` | Console output level |
| `handlers.file.level` | `DEBUG` | File output level |
| `handlers.file.filename` | `data/logs/wiki-rag.log` | Log file path |
| `handlers.file.maxBytes` | `10485760` (10 MB) | Max file size before rotation |
| `handlers.file.backupCount` | `5` | Number of rotated files to keep |

The `src` namespace logger is set to `DEBUG` to capture detailed pipeline logs during development.

---

## prompt_templates.yaml

Path: `config/prompt_templates.yaml`

### rag_system_prompt

System-level instruction sent to the LLM for every RAG query. Instructs the model to answer only from the provided context, combine information from multiple sources, handle partial information, and cite sources.

### rag_user_prompt

User prompt template with two placeholders:

| Placeholder | Replaced With |
|-------------|---------------|
| `{{context}}` | Formatted retrieved chunks with source metadata |
| `{{question}}` | The user's natural language question |

The template also includes a post-question instruction asking the model to identify relevant sources before providing its answer.

---

## .env

Path: `.env` (not committed -- see `.env.example` for the template)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `LLM_PROVIDER` | No | `ollama` | Override the LLM provider from config |
| `OLLAMA_BASE_URL` | No | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_LLM_MODEL` | No | `mistral` | Default Ollama LLM model |
| `OLLAMA_EMBEDDING_MODEL` | No | `nomic-embed-text` | Default Ollama embedding model |
| `ANTHROPIC_API_KEY` | Only for Claude | -- | Anthropic API key (set `LLM_PROVIDER=claude` to use) |
| `CHROMA_PERSIST_DIR` | No | `data/chroma` | Override ChromaDB persistence directory |
| `API_REQUEST_TIMEOUT` | No | `30` | MediaWiki API timeout in seconds |
| `API_RATE_LIMIT_REQUESTS_PER_SECOND` | No | `2` | Max API requests per second per host |
| `API_MAX_RETRIES` | No | `3` | Max retry attempts for failed API calls |
| `API_RETRY_BACKOFF_FACTOR` | No | `1.0` | Base delay (seconds) for exponential backoff |
| `LOG_LEVEL` | No | `INFO` | Override root logging level |

---

## Switching Between Ollama and Claude

### Using Ollama (default, no API key)

```bash
# Ensure Ollama is running and models are pulled
ollama serve
ollama pull mistral
ollama pull nomic-embed-text

# Query with Ollama (default)
python main.py query runescape "What is the max combat level?"
```

### Switching to Claude

```bash
# Set your API key in .env
echo 'ANTHROPIC_API_KEY=sk-ant-...' >> .env
echo 'LLM_PROVIDER=claude' >> .env

# Or use the CLI flag
python main.py query runescape "What is the max combat level?" --provider claude
```

### Switching Embedding Providers

Edit `config/model_config.yaml`:

```yaml
vector_store:
  embedding_provider: "ollama"  # or remove to use ChromaDB's built-in
  ollama:
    embedding_model: "nomic-embed-text"
```

After switching, delete existing collections and re-index:

```bash
python main.py remove runescape
python main.py index runescape
```

---

## advanced_retrieval

Configuration for advanced retrieval features (query transformation and reranking).

### advanced_retrieval.query_transformation

Controls query transformation methods that improve retrieval recall.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `false` | Enable query transformation. Set to `true` to use expansion or HyDE. |
| `hyde_enabled` | boolean | `false` | Enable HyDE (Hypothetical Document Embeddings). Disabled by default due to latency. |
| `mode` | string | `"expand"` | Transformation mode: `"expand"` for query paraphrasing. |
| `expansion_count` | int | `3` | Number of paraphrases to generate for each query. |

### advanced_retrieval.reranking

Controls LLM-based reranking of retrieved results.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `false` | Enable LLM reranking. Adds a scoring step after retrieval. |
| `mode` | string | `"llm"` | Reranking mode (only LLM-based reranking supported). |
| `top_k_after_rerank` | int | `5` | Number of results to return after reranking. |

### When to Use Advanced Retrieval

**Query Expansion** (`query_transformation.enabled`):
- Effective for queries with ambiguous phrasing
- Helpful when multiple valid interpretations exist
- Example: "boss fight strategy" might also be "how to defeat boss"

**HyDE** (`query_transformation.hyde_enabled`):
- Effective for complex semantic queries
- Generates hypothetical answer passage, then embeds that passage
- Trade-off: Additional LLM call per query increases latency

**Reranking** (`reranking.enabled`):
- Effective for improving precision
- LLM scores candidates by relevance on 0-10 scale
- Trade-off: Additional LLM call and latency for better final ranking
- Example: Query "dragon claws stats" might retrieve gameplay tips, weapon info, and history; reranking promotes the weapon stats

**Note**: These features add LLM calls to each query, increasing latency. Use selectively based on your use case.

---

## knowledge

Configuration for knowledge extraction features (backlinks and page summaries).

### knowledge.summaries

Controls page-level summary generation during indexing.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `false` | Enable summary generation during indexing. Controlled via the `--with-summaries` CLI flag. |
| `max_pages` | int | `100` | Maximum number of pages to summarize per wiki. |
| `max_sentences` | int | `5` | Maximum sentences per summary. |
| `temperature` | float | `0.2` | LLM sampling temperature for summary generation. Low for factual consistency. |
| `max_tokens` | int | `256` | Maximum tokens in the LLM summary response. |

### knowledge.backlinks

Controls backlink extraction during ingestion.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `true` | Extract wikilinks from wikitext during ingestion. Always enabled. |

### knowledge.knowledge_graph

Controls the SQLite-backed knowledge graph for page relationships.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `db_path` | string | `"data/knowledge_graph.db"` | Path to the SQLite database file. |
| `related_pages_max_depth` | int | `1` | Default depth for `get_related_pages()` traversal. |
| `related_pages_max_results` | int | `50` | Maximum results returned by `get_related_pages()`. |

### When to Use Knowledge Extraction

**Backlinks** (always enabled):
- Builds a link graph for knowledge graph traversal (Phase 10b)
- Enriches chunk metadata with cross-page references
- Supports future multi-hop query capabilities

**Summaries** (`--with-summaries` flag):
- Valuable for wikis with long, detailed pages
- Enables two-stage retrieval: page summaries first, then chunks
- Adds significant processing time due to LLM calls
- Limited to 100 pages per wiki by default

### CLI Usage

```bash
# Index with summaries
python main.py index runescape --with-summaries

# Index without summaries (default)
python main.py index runescape
```

### Summary Collection Cleanup

Summary collections are cleaned up when a wiki is removed:

```bash
python main.py remove runescape
```

This deletes both the main chunk collection and the `{wiki_id}_summaries` collection.

---

## feedback_loop

Configuration for the feedback loop that records query-answer interactions and extracts concepts.

### feedback_loop.recording

Controls JSONL interaction recording.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `false` | Enable recording query-answer interactions to JSONL. |
| `file_path` | string | `"data/feedback/feedback.jsonl"` | Path to the JSONL feedback file. |

### feedback_loop.concept_extraction

Controls automatic concept extraction from interactions.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `false` | Enable concept extraction from answers via LLM. |
| `temperature` | float | `0.0` | LLM temperature for concept extraction (deterministic). |
| `max_tokens` | int | `256` | Maximum tokens in the concept extraction response. |

### When to Use the Feedback Loop

**Interaction Recording** (`feedback_loop.recording.enabled`):
- Useful for tracking what users ask and how the system answers
- Enables offline analysis of query patterns and answer quality
- Low overhead -- just appends a JSON line per query

**Concept Extraction** (`feedback_loop.concept_extraction.enabled`):
- Enriches the knowledge graph with entities extracted from answers
- Builds a concept mention frequency table over time
- Requires an LLM call per query (adds latency)
- Most valuable for wikis where entity relationships matter

### Feedback Data

Recorded interactions are stored in `data/feedback/feedback.jsonl`. Each line is a JSON object with `timestamp`, `wiki_id`, `query`, `answer`, `source_titles`, and `source_count` fields.

---

## adaptive

Configuration for the adaptive RAG pipeline that routes queries by complexity.

### adaptive.routing

Controls query classification and routing behaviour.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `false` | Enable adaptive routing. When `false`, the `--mode` flag is still available but the default mode is `naive`. |
| `default_mode` | string | `"naive"` | Default query mode when `--mode` is not specified. Options: `naive`, `hybrid`, `adaptive`, `agent`. |
| `classification_temperature` | float | `0.0` | LLM temperature for query classification (deterministic). |

### adaptive.agent

Controls the retrieval agent used for complex queries.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `max_iterations` | int | `5` | Maximum tool-call iterations before the agent forces a fallback answer. |

### When to Use Adaptive RAG

**Naive mode** (`--mode naive`):
- Standard vector-only retrieval via RAG pipeline
- Lowest latency, suitable for most queries
- Default mode for backward compatibility

**Hybrid mode** (`--mode hybrid`):
- Vector + BM25 retrieval merged via RRF
- Better for keyword-heavy or proper noun queries
- Slightly higher latency than naive

**Adaptive mode** (`--mode adaptive`):
- Classifies query complexity and routes to the optimal strategy
- SIMPLE queries skip retrieval entirely (fastest for factual lookups)
- COMPLEX queries use the multi-step retrieval agent
- Adds one LLM call for classification per query

**Agent mode** (`--mode agent`):
- Always uses the multi-step retrieval agent
- Best for multi-hop questions requiring multiple retrieval steps
- Highest latency due to iterative tool calls

### CLI Usage

```bash
# Default mode (from config)
python main.py query squid-game "Who is Gi-hun?"

# Explicit modes
python main.py query squid-game "Who is Gi-hun?" --mode naive
python main.py query squid-game "Compare VIPs and guards" --mode hybrid
python main.py query squid-game "How do games relate to player debt?" --mode adaptive
python main.py query squid-game "List all games with their survival rules" --mode agent
```

---

## evaluation

Configuration for the automated RAG pipeline evaluation framework.

### evaluation Keys

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `judge_provider` | string | `"ollama"` | LLM provider for the evaluation judge. |
| `judge_model` | string | `"mistral"` | Model name used by the judge for scoring answers. |
| `judge_temperature` | float | `0.0` | Sampling temperature for judge LLM calls. Use 0.0 for deterministic scoring. |
| `dataset_dir` | string | `"data/eval"` | Directory containing evaluation dataset JSONL files. |
| `results_dir` | string | `"data/eval/results"` | Directory where evaluation result JSON files are written. |
| `mlflow_experiment` | string | `"wiki-rag-evaluation"` | MLFlow experiment name for tracking evaluation runs. |
| `mlflow_tracking_uri` | string | `"http://localhost:5000"` | MLFlow tracking server URI. |

### Example Configuration

```yaml
evaluation:
  judge_provider: "ollama"
  judge_model: "mistral"
  judge_temperature: 0.0
  dataset_dir: "data/eval"
  results_dir: "data/eval/results"
  mlflow_experiment: "wiki-rag-evaluation"
  mlflow_tracking_uri: "http://localhost:5000"
```

### When to Run Evaluations

**After changing retrieval settings**:
- Compare recall and MRR before and after tuning hybrid weights, top_k, or distance thresholds.

**After switching LLM models**:
- Verify that faithfulness, relevance, and coherence scores remain acceptable.

**After indexing new content**:
- Ensure retrieval metrics are not degraded by the expanded corpus.

### CLI Usage

```bash
# Full evaluation with default settings
python main.py eval squid-game

# Retrieval-only, hybrid mode, write results to a specific path
python main.py eval squid-game --mode retrieval --pipeline-mode hybrid --output results/run1.json

# Skip MLFlow logging
python main.py eval squid-game --no-mlflow
```

---

## Per-Wiki Configuration Overrides

Per-wiki overrides allow individual wikis to diverge from the global configuration without duplicating the entire `model_config.yaml`. This is useful when different wikis benefit from different retrieval strategies, hybrid weights, or query expansion settings.

### Configuration Key

Overrides are specified under the `wikis:` top-level key in `config/model_config.yaml`. Keys are wiki_id slugs, and each value is a dict that deep-merges onto the global configuration.

### Deep Merge Behaviour

- **Override wins**: If a key exists in both the global config and the per-wiki override, the per-wiki value takes precedence.
- **Unset keys fall through**: Keys not present in the per-wiki override inherit their values from the global defaults.

A wiki only needs to specify the settings it wants to change. Everything else propagates from the global config automatically.

### Example: squid-game

The squid-game wiki has many proper nouns (character names, episode titles) that benefit from BM25-heavy hybrid retrieval and query expansion, but does not need reranking:

```yaml
wikis:
  squid-game:
    retrieval:
      mode: "hybrid"
      top_k: 5
      hybrid:
        vector_weight: 0.7
        bm25_weight: 1.3
    advanced_retrieval:
      query_transformation:
        enabled: true
        mode: "expand"
        expansion_count: 3
      reranking:
        enabled: false
```

In this example:
- `retrieval.mode` is overridden to `"hybrid"` for squid-game, even if the global default is `"vector"`.
- `hybrid.bm25_weight` is increased to 1.3 to prioritize keyword matching for proper nouns.
- `hybrid.vector_weight` is decreased to 0.7 to complement the BM25 boost.
- Query expansion is enabled with 3 paraphrases to capture alternative phrasings.
- Reranking is explicitly disabled, even if enabled globally.

All other settings (LLM provider, chunking, vector store, etc.) fall through from the global config.

### Overridable Keys

Any key from the global `model_config.yaml` can be overridden, including:

- `retrieval` (mode, top_k, max_distance, hybrid weights)
- `advanced_retrieval` (query transformation, reranking)
- `llm` (provider, model, temperature for per-wiki LLM selection)
- `vector_store` (embedding provider, distance metric -- requires re-indexing)
- `chunking` (chunk size, overlap -- requires re-indexing)
- `knowledge` (summaries, backlinks)
- `feedback_loop` (recording, concept extraction)
- `adaptive` (routing, agent settings)
- `evaluation` (judge settings, MLFlow)

---

## demo_wikis.yaml

Path: `config/demo_wikis.yaml`

Defines which wikis the demo notebook registers. This file is the single source of truth for the notebook -- users edit it instead of modifying notebook cells.

### Format

```yaml
wikis:
  - id: squid-game
    name: Squid Game Wiki
    url: https://squid-game.fandom.com
```

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `wikis` | list | Yes | List of wiki definitions. Empty list or commented-out entries are skipped. |
| `wikis[].id` | string | Yes | Unique slug identifier (lowercase, hyphens ok). Must match the `WikiRegistry` validation rules. |
| `wikis[].name` | string | Yes | Human-readable display name. |
| `wikis[].url` | string | Yes | MediaWiki root URL (Fandom or independent instance). |

### Duplicate Handling

The notebook checks each entry against the existing registry before calling `register()`. Already-registered wiki IDs are skipped with a `[SKIP]` label. This means:

- Re-running the registration cell is always safe -- it only adds new wikis.
- Removing a wiki from this file does not unregister it from the registry. Use the cleanup cell or `python main.py remove <wiki_id>` for that.

### When to Edit

Edit `config/demo_wikis.yaml` when you want to:

- Add a new wiki to the demo (uncomment an existing entry or add a new one)
- Remove a wiki from future demo runs (comment it out)
- Change a wiki's display name or URL (update the relevant fields, then re-register after removing the old entry)
