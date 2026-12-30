# Architecture Overview

## System Purpose

wiki-rag is a multi-wiki RAG (Retrieval-Augmented Generation) pipeline. It registers MediaWiki-based wikis (Fandom and independent instances), ingests their content, indexes it into per-wiki vector collections, and answers natural language queries against any registered wiki using a local or cloud LLM.

The repository is a monorepo. Python retrieval, ingest, evaluation, the Click CLI, and the FastAPI health API live in `apps/backend-py`. The Next.js shell lives in `apps/frontend-ts` and calls the Python HTTP API only. Runtime wiki data stays in `data/` at the repository root.

## Monorepo Boot and Query Shell

`make dev` and `pnpm dev` repair a missing or broken root `.venv` and Node workspace, scan for free ports, then start both apps. Preferred ports are 8000 for the backend and 3000 for the frontend. If a preferred port is busy, boot scans the next 20 ports and prints the chosen URLs. The frontend receives `NEXT_PUBLIC_API_BASE_URL` for the selected backend port.

The current frontend is a placeholder shell. It requests `GET /health` and displays the result. Wiki register, index, query, and evaluation remain on the Click CLI until a later sprint adds those HTTP routes and console screens.

```mermaid
flowchart TD
    A["make dev / pnpm dev"] --> B[scripts/ensure-deps.sh]
    B --> C{Root .venv usable?}
    C -->|No| D[Create or repair .venv]
    C -->|Yes| E{Node workspace usable?}
    D --> E
    E -->|No| F[pnpm install]
    E -->|Yes| G[Scan ports]
    F --> G
    G --> H["Backend: prefer 8000, else next free in 20"]
    G --> I["Frontend: prefer 3000, else next free in 20"]
    H --> J["FastAPI GET /health"]
    I --> K["Next.js shell"]
    K -->|"NEXT_PUBLIC_API_BASE_URL"| J
    J --> L["data/ at repository root"]

    M["CLI: python apps/backend-py/main.py"] --> N[WikiRegistry / Ingestor / RAGPipeline]
    N --> L

    style A fill:#4a9eff,color:#fff
    style J fill:#f5a623,color:#fff
    style K fill:#2ecc71,color:#fff
```

Developer boot:

```bash
make dev
```

Equivalent pnpm boot:

```bash
pnpm dev
```

Health check against the preferred backend port:

```bash
curl http://localhost:8000/health
```

## High-Level Flow

```mermaid
flowchart TD
    A["CLI: apps/backend-py/main.py"] --> B[WikiRegistry]
    A --> C[Ingestor]
    A --> D[RAGPipeline]

    B -->|persists| E[data/registry.yaml]

    C --> F[MediaWikiClient]
    F -->|API calls| G[(MediaWiki API)]
    F -->|paginated| H[Page Titles]
    H --> I[fetch_pages_batch]
    I --> J[Wikitext Preprocessor]
    J --> K[Chunker]
    K --> L[VectorStore]
    L -->|embeds + stores| M[(ChromaDB)]

    D --> N[Retriever]
    N --> L
    D --> O[LLM Provider]
    O -->|default| P[OllamaClient]
    O -->|optional| Q[ClaudeClient]

    style A fill:#4a9eff,color:#fff
    style M fill:#f5a623,color:#fff
    style G fill:#d4edda,color:#333
```

## Data Flow: Ingestion

```mermaid
sequenceDiagram
    participant CLI
    participant Registry
    participant Ingestor
    participant MWClient as MediaWikiClient
    participant BacklinkExtractor
    participant Preprocessor
    participant Chunker
    participant Summarizer
    participant VectorStore

    CLI->>Registry: get_wiki(wiki_id)
    Registry-->>CLI: wiki entry (base_url)

    CLI->>Ingestor: ingest(wiki_id, with_summaries=false)
    Ingestor->>Registry: update_status(registered)

    Ingestor->>MWClient: fetch_all_page_titles()
    MWClient-->>Ingestor: page titles (batched via continue tokens)

    loop Batches of 50 titles
        Ingestor->>MWClient: fetch_pages_batch(batch_titles)
        MWClient-->>Ingestor: page dicts (up to 50 per call)
    end

    loop For each page
        Ingestor->>BacklinkExtractor: extract_backlinks(wikitext, title)
        BacklinkExtractor-->>Ingestor: linked page titles

        Ingestor->>Preprocessor: preprocess_wikitext(wikitext)
        Preprocessor-->>Ingestor: clean plain text
    end

    Ingestor->>Chunker: split_by_tokens(text)
    Chunker-->>Ingestor: chunk dicts with metadata (including backlinks)

    opt with_summaries=true
        alt Generate summaries
            Ingestor->>Summarizer: summarize_batch(pages[:100])
            Summarizer-->>Ingestor: page summaries

            Ingestor->>VectorStore: upsert_chunks(wiki_id, summaries, collection_name="{wiki_id}_summaries")
        VectorStore-->>Ingestor: summary count
    end

    Ingestor-->>CLI: {wiki_id, pages_fetched, chunks, summaries}
    CLI->>VectorStore: upsert_chunks(wiki_id, chunks)
    VectorStore-->>CLI: count of upserted chunks

    CLI->>Registry: update_status(indexed)
```

## Data Flow: Query

```mermaid
sequenceDiagram
    participant CLI
    participant Pipeline as RAGPipeline
    participant Rewriter as QueryRewriter
    participant Transformer as QueryTransformer
    participant Retriever
    participant Hybrid as HybridRetriever
    participant VectorStore
    participant BM25 as BM25Index
    participant RRF as RRFMerger
    participant Reranker as LLMReranker
    participant LLM as LLM Provider
    participant FeedbackLoop
    participant KG as KnowledgeGraph

    CLI->>Pipeline: query(wiki_id, question)
    alt Question is underspecified
        Pipeline->>Rewriter: rewrite(question)
        Rewriter-->>Pipeline: retrieval_query
    end
    Pipeline->>Retriever: retrieve(wiki_id, retrieval_query, top_k)
    alt Question is underspecified and chunks were retrieved
        Pipeline->>Retriever: retrieve(wiki_id, evidence titles, top_k)
        Retriever-->>Pipeline: title-expanded chunks
    end
    alt Retrieval is weak
        Pipeline->>Rewriter: rewrite(question)
        Pipeline->>Retriever: retrieve(wiki_id, rewritten_query, top_k)
    end
    opt Query expansion enabled
        Pipeline->>Transformer: expand(question, count)
        Transformer-->>Pipeline: expanded_queries
        Pipeline->>Retriever: retrieve each expansion and merge with RRF
    end
    opt HyDE enabled
        Pipeline->>Transformer: hypothetical_document(question)
        Transformer-->>Pipeline: hyde_doc
        Pipeline->>Retriever: retrieve(wiki_id, hyde_doc, top_k)
    end

    alt Vector-only retrieval
        Retriever->>VectorStore: query(wiki_id, query, top_k)
        VectorStore-->>Retriever: ranked chunks
        Retriever-->>Pipeline: results
    else Hybrid retrieval
        Pipeline->>Hybrid: retrieve(wiki_id, query, top_k)
        Hybrid->>Retriever: retrieve(wiki_id, query, fetch_n)
        Retriever->>VectorStore: query(wiki_id, query, fetch_n)
        VectorStore-->>Retriever: vector results
        Retriever-->>Hybrid: vector results

        Hybrid->>BM25: search(wiki_id, query, fetch_n)
        BM25-->>Hybrid: BM25 results

        Hybrid->>RRF: reciprocal_rank_fusion(vector, bm25)
        RRF-->>Hybrid: merged results
        Hybrid-->>Pipeline: merged results
    end

    alt Reranking enabled
        Pipeline->>Reranker: rerank(query, candidates, top_k)
        Reranker-->>Pipeline: reranked results
    else No reranking
        Pipeline->>Pipeline: use retrieved results directly
    end

    alt No chunks remain
        Pipeline-->>CLI: insufficiency answer, no generation
    else Chunks retrieved
        Pipeline->>Pipeline: format_context(chunks)
        Pipeline->>Pipeline: build_prompt(question, context, evidence_quality)
        Pipeline->>LLM: generate_with_sources(prompt, system_prompt)
        LLM-->>Pipeline: {response, usage}
    end

    opt Feedback loop enabled
        Pipeline->>FeedbackLoop: record_interaction(query, wiki_id, answer, sources)
        FeedbackLoop->>FeedbackLoop: append to feedback.jsonl
        FeedbackLoop->>LLM: extract concepts
        LLM-->>FeedbackLoop: concept list
        FeedbackLoop->>KnowledgeGraph: upsert_concept_mentions
    end

    Pipeline-->>CLI: {answer, sources, usage}
```

## Module Dependency Graph

```mermaid
graph TD
    main["apps/backend-py/main.py (CLI)"] --> registry["apps/backend-py/src/registry/"]
    main --> ingestor["apps/backend-py/src/ingestion/ingestor"]
    main --> pipeline["apps/backend-py/src/pipeline/rag_pipeline"]
    main --> llm_ollama["apps/backend-py/src/llm/ollama_client"]
    main --> llm_claude["apps/backend-py/src/llm/claude_client"]
    main --> vstore["apps/backend-py/src/indexing/vector_store"]

    pipeline --> retriever["apps/backend-py/src/retrieval/retriever"]
    pipeline --> hybrid["apps/backend-py/src/retrieval/hybrid_retriever"]
    pipeline --> vstore
    pipeline --> llm_base["apps/backend-py/src/llm/base"]
    pipeline --> transformer["apps/backend-py/src/retrieval/query_transformer"]
    pipeline --> reranker["apps/backend-py/src/retrieval/reranker"]
    pipeline --> feedback_loop_pl["apps/backend-py/src/knowledge/feedback_loop"]
    pipeline --> classifier["apps/backend-py/src/pipeline/query_classifier"]
    pipeline --> adaptive["apps/backend-py/src/pipeline/adaptive_pipeline"]
    pipeline --> agent["apps/backend-py/src/pipeline/agent"]
    pipeline --> edition["apps/backend-py/src/pipeline/edition_scope"]
    pipeline --> yearscope["apps/backend-py/src/pipeline/year_scope"]
    pipeline --> plainlanguage["apps/backend-py/src/pipeline/plain_language"]
    pipeline --> clarification["apps/backend-py/src/pipeline/clarification"]
    clarification --> seasoncatalog
    pipeline --> seasonscope["apps/backend-py/src/pipeline/season_scope"]
    seasonscope --> seasoncatalog["apps/backend-py/src/pipeline/season_catalog"]

    retriever --> vstore
    hybrid --> retriever
    hybrid --> bm25["apps/backend-py/src/retrieval/bm25_index"]
    hybrid --> rrf["apps/backend-py/src/retrieval/rrf_merger"]

    transformer --> llm_base
    reranker --> llm_base

    ingestor --> mwclient["apps/backend-py/src/ingestion/mediawiki_client"]
    ingestor --> preprocessor["apps/backend-py/src/ingestion/preprocessor"]
    ingestor --> backlink["apps/backend-py/src/knowledge/backlink_extractor"]
    ingestor --> registry
    ingestor --> token_counter["apps/backend-py/src/utils/token_counter"]

    backlink --> logger

    knowledge["apps/backend-py/src/knowledge/"]
    knowledge --> summarizer_k["apps/backend-py/src/knowledge/summarizer"]
    knowledge --> summary_store["apps/backend-py/src/knowledge/summary_store"]
    knowledge --> feedback_loop["apps/backend-py/src/knowledge/feedback_loop"]
    summarizer_k --> llm_base
    summary_store --> vstore
    feedback_loop --> llm_base
    feedback_loop --> knowledge_graph_kg["apps/backend-py/src/knowledge/knowledge_graph"]

    mwclient --> rate_limiter["apps/backend-py/src/utils/rate_limiter"]
    mwclient --> cache["apps/backend-py/src/utils/cache"]

    vstore --> ollama_embed["apps/backend-py/src/indexing/ollama_embedder"]

    llm_ollama --> llm_base
    llm_claude --> llm_base

    subgraph Cross-cutting
        error_handler["apps/backend-py/src/handlers/error_handler"]
        logger["apps/backend-py/src/utils/logger"]
    end

    style main fill:#4a9eff,color:#fff
    style error_handler fill:#e74c3c,color:#fff
    style logger fill:#e74c3c,color:#fff
    style hybrid fill:#f39c12,color:#fff
    style bm25 fill:#f39c12,color:#fff
    style rrf fill:#f39c12,color:#fff
    style transformer fill:#9b59b6,color:#fff
    style reranker fill:#9b59b6,color:#fff
    style knowledge fill:#2ecc71,color:#fff
    style backlink fill:#2ecc71,color:#fff
    style summarizer_k fill:#2ecc71,color:#fff
    style summary_store fill:#2ecc71,color:#fff
    style feedback_loop fill:#2ecc71,color:#fff
    style feedback_loop_pl fill:#2ecc71,color:#fff
    style knowledge_graph_kg fill:#2ecc71,color:#fff
    style classifier fill:#9b59b6,color:#fff
    style adaptive fill:#9b59b6,color:#fff
    style agent fill:#9b59b6,color:#fff
```

## Per-Wiki Isolation

Each registered wiki is isolated at two levels:

1. **Registry**: Each wiki is a unique key in `data/registry.yaml`, identified by its slug (`wiki_id`).
2. **Vector Store**: Each wiki gets its own ChromaDB collection, named after the sanitised `wiki_id`. Collections are independent -- querying one wiki never returns chunks from another.

```mermaid
graph LR
    subgraph "ChromaDB"
        C1["collection: runescape"]
        C2["collection: squid_game"]
        C3["collection: minecraft"]
    end

    subgraph "Registry"
        W1["runescape"]
        W2["squid-game"]
        W3["minecraft"]
    end

    W1 --- C1
    W2 --- C2
    W3 --- C3
```

## LLM Provider Abstraction

```mermaid
classDiagram
    class BaseLLM {
        <<abstract>>
        +generate(prompt, system_prompt, max_tokens, temperature) str
        +generate_with_sources(prompt, system_prompt, ...) dict
    }

    class OllamaClient {
        -model: str
        -base_url: str
        -timeout: int
        -num_ctx: int
        -repeat_penalty: float
        +generate() str
        +generate_with_sources() dict
    }

    class ClaudeClient {
        -model: str
        -max_tokens: int
        -temperature: float
        -api_key: str
        +generate() str
        +generate_with_sources() dict
    }

    BaseLLM <|-- OllamaClient
    BaseLLM <|-- ClaudeClient
```

## Embedding Provider Options

| Provider | Class | Default Model | Requires API Key | Vector Dimension |
|----------|-------|---------------|------------------|-----------------|
| ChromaDB built-in | `DefaultEmbeddingFunction` | `all-MiniLM-L6-v2` | No | 384 |
| Ollama | `OllamaEmbeddingFunction` | `nomic-embed-text` | No (local) | 768 |

The embedding provider is configured in `apps/backend-py/config/model_config.yaml` under `vector_store.embedding_provider`. The `VectorStore` class lazy-imports the appropriate embedding function at initialisation time.

The `OllamaEmbeddingFunction` supports optional `query_prefix` and `document_prefix` parameters (disabled by default) for models that benefit from task-specific prefix instructions (e.g. `search_query:` / `search_document:` for nomic-embed-text v1.5+).

## Hybrid Retrieval (Vector + BM25)

The system supports hybrid retrieval that combines semantic vector search with sparse BM25 keyword matching using Reciprocal Rank Fusion (RRF).

### Retrieval Modes

Configure the retrieval mode in `apps/backend-py/config/model_config.yaml` under `retrieval.mode`:

- `vector` (global default): Semantic vector search only via ChromaDB
- `hybrid`: Combined vector + BM25 search merged via RRF

The default CLI query path honors `retrieval.mode` from the merged wiki config. A per-wiki override such as squid-game `hybrid` is used even when `--mode` is omitted or set to `naive`. `--mode hybrid` still forces hybrid retrieval.

### Hybrid Retrieval Flow

```mermaid
flowchart TD
    A[Query] --> B[Vector Retriever]
    A --> C[BM25 Index]

    B -->|fetch_n results| D[Ranked by distance]
    C -->|fetch_n results| E[Ranked by BM25 score]

    D --> F[RRF Merger]
    E --> F

    F -->|merged + deduplicated| G[Top-k results]
    F -->|rrf_score| H[Merged metadata]

    style B fill:#4a9eff,color:#fff
    style C fill:#f39c12,color:#fff
    style F fill:#9b59b6,color:#fff
```

### Reciprocal Rank Fusion (RRF)

RRF combines multiple ranked lists using the formula:

```
RRF(d) = sum(weight_i / (k + rank_i(d)))
```

Where:
- `k` is a smoothing constant (default: 60)
- `rank_i(d)` is the rank of document `d` in list `i`
- `weight_i` is the weight for list `i` (default: 1.0 for each)

Results are deduplicated by a synthetic key composed of `page_title::chunk_index` from metadata.

### Configuration

```yaml
retrieval:
  mode: "hybrid"          # "vector" or "hybrid"
  top_k: 5
  max_distance: null
  max_context_tokens: 4000
  hybrid:
    fetch_multiplier: 3   # Fetch 3x top_k from each source
    rrf_k: 60             # RRF smoothing constant
    vector_weight: 1.0     # Weight for vector results
    bm25_weight: 1.0       # Weight for BM25 results
```

### Query rewrite and weak-evidence retry

Underspecified questions are rewritten for retrieval only. Questions that already name a person or title, such as `Who is Seong Gi-hun?`, keep the original wording and are not rewritten. Rewrite output that contains quotes, JSON fragments, placeholders such as `[Title of Work]`, or empty text is discarded and the original question is used. When an underspecified question matches a deterministic wiki-searchable expansion, such as `protagonist` for `main character` or `Front Man` for `masked guy`, retrieval uses those expansion terms instead of the original vague wording and skips LLM paraphrase for that pass. After retrieval, `/History` and `/Relationships` hits can promote the parent article on the same `wiki_id` when the subpage contains the expansion phrase. An underspecified question is then expanded with overlapping page titles from the same `wiki_id` and a constrained rewrite that may use those titles. The user does not need to type the exact page title. The original question is kept for generation. If the first retrieval pass is empty or lexically unrelated to the question and its expansions, the pipeline rewrites an underspecified question and retrieves once more. Empty evidence after that retry returns an insufficiency statement and does not call the generator. Weak remaining evidence is marked in the prompt so the model answers only supported facts and names the gaps.

When a question is about a named ordinal edition such as `33rd` or `37th`, retrieval adds a wiki-attested query built from that edition, such as `33rd Squid Game competition`, and prefers the matching edition pages on the same `wiki_id`. The bare title query is not used on its own because player and disambiguation pages can outrank the edition article. Character questions that only mention an edition keep the named person as the retrieval target. The pipeline does not inject a default edition that the user did not name. A comparison question that names two editions retrieves both edition pages. If the question says `that year` and names neither an ordinal edition nor a calendar year, the pipeline returns a clarifying insufficiency answer and does not guess which edition was meant.

```mermaid
flowchart TD
    A[User question] --> A1{Names that year with no edition or year?}
    A1 -->|Yes| H[Return clarifying insufficiency answer]
    A1 -->|No| B{Underspecified?}
    B -->|Yes| C{Lexical expansion available?}
    C -->|Yes| C1[Retrieve expansion terms]
    C -->|No| C2[Rewrite for retrieval]
    B -->|No| D[Retrieve wiki chunks]
    C1 --> D
    C2 --> D
    D --> D1{Question names an edition?}
    D1 -->|Yes| D2[Retrieve named edition pages and prefer them]
    D1 -->|No| E{Evidence weak?}
    D2 --> E
    E -->|Yes| F[Rewrite and retry once]
    E -->|No| G{Any chunks?}
    F --> G
    G -->|No| H
    G -->|Yes| K{Underspecified?}
    K -->|Yes| L[Promote parent pages and expand titles]
    K -->|No| I[Generate from context with evidence note]
    L --> I
    H --> J[Answer stays wiki-scoped by wiki_id]
    I --> J

    style H fill:#e74c3c,color:#fff
    style I fill:#2ecc71,color:#fff
```

### When to Use Hybrid Retrieval

Hybrid retrieval is beneficial for:
- **Proper noun queries**: BM25 excels at exact keyword matching for names, titles, and specific terms
- **Domain-specific terminology**: Keywords that may not have strong semantic embeddings
- **Improving recall**: Fetching more candidates (via `fetch_multiplier`) and fusing reduces the risk of missing relevant chunks

Vector-only retrieval remains effective for semantic queries where meaning matters more than exact terms (e.g., "How do I defeat the final boss?").

## Knowledge Extraction (Summaries & Backlinks)

The `apps/backend-py/src/knowledge/` module provides page-level summarization, backlink extraction, and a SQLite-backed knowledge graph for enriched retrieval and graph traversal.

### Backlink Extraction

During ingestion, the `BacklinkExtractor` parses raw wikitext for `[[Target]]` and `[[Target|Display]]` wikilink markup. Extracted backlinks are stored in chunk metadata and in the `KnowledgeGraph` SQLite database, enabling cross-page context in retrieval results and graph-based page discovery.

```mermaid
flowchart LR
    A[Raw Wikitext] --> B[Regex: wikilink pattern]
    B --> C{Valid internal link?}
    C -->|Yes| D[Extract target page]
    C -->|No| E[Discard]
    D --> F[Deduplicate]
    F --> G[Store in chunk metadata]
    F --> H[Store in KnowledgeGraph]
    E --> B
```

### Knowledge Graph

The `KnowledgeGraph` stores page relationships in SQLite at `data/knowledge_graph.db`. It supports multi-hop related page discovery via shared backlinks.

```mermaid
erDiagram
    page_metadata {
        TEXT wiki_id PK
        TEXT page_title PK
        TEXT page_url
        INTEGER page_id
        INTEGER chunk_count
        TEXT summary
    }
    backlinks {
        TEXT wiki_id PK
        TEXT source_page PK
        TEXT target_page PK
        INTEGER link_count
    }
    concept_mentions {
        TEXT wiki_id PK
        TEXT page_title PK
        TEXT concept PK
        INTEGER mention_count
    }
    page_metadata ||--o{ backlinks : "source links to"
    page_metadata ||--o{ backlinks : "target linked from"
    page_metadata ||--o{ concept_mentions : "mentions"
```

### Related Page Discovery

The `get_related_pages()` method performs breadth-first graph traversal to find pages that share backlinks:

```mermaid
flowchart TD
    A["Page: Dragon claws"] -->|"links to"| B["Combat"]
    A -->|"links to"| C["Melee"]
    D["Page: Bandos godsword"] -->|"links to"| B
    D -->|"links to"| C
    D -->|"links to"| E["God Wars Dungeon"]
    F["get_related_pages(Dragon claws, depth=1)"] --> G["Bandos godsword (shared: 2)"]
    F --> H["God Wars Dungeon (shared: 0 via depth 2)"]

    style G fill:#2ecc71,color:#fff
```

### Page Summarization

When `--with-summaries` is passed to the `index` command, the `WikiSummarizer` generates 3-5 sentence dense summaries for up to 100 pages using the configured LLM. Summaries are stored in a dedicated `{wiki_id}_summaries` ChromaDB collection, enabling two-stage retrieval: broad topic matching via summaries, then detailed chunk retrieval.

```mermaid
flowchart TD
    A[Preprocessed Page Text] --> B[WikiSummarizer]
    B --> C[LLM: low temp 0.2]
    C --> D[3-5 Sentence Summary]
    D --> E[SummaryStore]
    E -->|upsert_summaries| F["{wiki_id}_summaries collection"]

    style F fill:#2ecc71,color:#fff
```

### Per-Wiki Summary Collections

```mermaid
graph LR
    subgraph "ChromaDB"
        C1["collection: runescape"]
        C2["collection: runescape_summaries"]
        C3["collection: squid_game"]
        C4["collection: squid_game_summaries"]
    end

    C1 --- C2
    C3 --- C4
```

## Feedback Loop

The `FeedbackLoop` captures every query-answer interaction for offline analysis and enriches the knowledge graph with extracted concepts.

### Interaction Recording

After each RAG query, the pipeline appends a JSONL record to `data/feedback/feedback.jsonl` containing the query, wiki ID, answer, source titles, and a UTC timestamp.

```mermaid
flowchart LR
    A[RAGPipeline.query] --> B{feedback_loop set?}
    B -->|Yes| C[FeedbackLoop.record_interaction]
    B -->|No| D[Return result]
    C --> E[Append JSONL record]
    C --> F{LLM available?}
    F -->|Yes| G[Extract concepts via LLM]
    F -->|No| H[Skip extraction]
    G --> I{KnowledgeGraph set?}
    I -->|Yes| J[Store concepts in concept_mentions]
    I -->|No| K[Skip storage]
    J --> D
    H --> D
    K --> D
    E --> D
```

### Concept Extraction

When an LLM is available, the feedback loop extracts key entities and topics from the combined query and answer text. Extracted concepts are stored in the `concept_mentions` table of the knowledge graph, linked to the source pages that contributed to the answer. Repeated mentions of the same concept increment the `mention_count`, surfacing frequently discussed topics over time.

### JSONL Record Format

Each line in `data/feedback/feedback.jsonl` is a JSON object:

```json
{
  "timestamp": "2026-04-08T12:00:00+00:00",
  "wiki_id": "squid-game",
  "query": "Who is Seong Gi-hun?",
  "answer": "Seong Gi-hun is the protagonist of Squid Game...",
  "source_titles": ["Seong Gi-hun", "Squid Game"],
  "source_count": 2
}
```

## Per-Wiki Configuration

Each registered wiki can override global settings from `apps/backend-py/config/model_config.yaml` via the `wikis:` top-level key. This allows different wikis to use different retrieval modes, hybrid weights, query expansion settings, or any other configurable parameter without duplicating the entire config file.

### Deep Merge Behaviour

Override values are deep-merged onto the global configuration:

- **Override wins**: If a key exists in both the global config and the per-wiki override, the per-wiki value takes precedence.
- **Unset keys fall through**: Keys not present in the per-wiki override inherit their values from the global defaults.

This means a wiki only needs to specify the keys it wants to change. All other settings propagate from the global config automatically.

### Use Cases

- A wiki heavy on proper nouns may benefit from BM25-heavy hybrid weights.
- A wiki with short, factual pages may work best with vector-only retrieval and no query expansion.
- A wiki with long, detailed pages may need query expansion and reranking enabled.

See the [Configuration Reference](configuration.md#per-wiki-configuration-overrides) for the full list of overridable keys and example YAML.

## Evaluation Framework

The evaluation framework provides automated quality assessment of the RAG pipeline against ground-truth datasets. It measures both retrieval accuracy and generation quality, with per-difficulty breakdowns and MLFlow integration for tracking experiments over time.

### Components

| Component | Module | Purpose |
|-----------|--------|---------|
| `EvalDataset` | `apps/backend-py/src/evaluation/` | Loads and validates JSONL ground-truth datasets |
| `RetrievalEvaluator` | `apps/backend-py/src/evaluation/` | Computes retrieval metrics (recall, precision, MRR) |
| `GenerationEvaluator` | `apps/backend-py/src/evaluation/` | Scores generated answers via LLM judge |
| `LLMJudge` | `apps/backend-py/src/evaluation/` | LLM-based scoring for faithfulness, relevance, coherence |
| `PipelineEvaluator` | `apps/backend-py/src/evaluation/` | Orchestrates end-to-end evaluation runs |
| `MLFlowTracker` | `apps/backend-py/src/evaluation/` | Logs evaluation results to MLFlow |
| `PairedDataset` | `apps/backend-py/src/evaluation/` | Loads specific/vague prompt pairs for one information need |
| `NewcomerDataset` | `apps/backend-py/src/evaluation/` | Loads newcomer questions split into `tune` and `holdout` |
| `analyze_newcomers` | `apps/backend-py/src/evaluation/` | Scores newcomer answers without an LLM judge |
| `PairedQualityAnalyzer` | `apps/backend-py/src/evaluation/` | Compares retrieval and answer quality across paired prompts |
| `model_fit` helper | `apps/backend-py/src/evaluation/` | Optional host `llmfit` wrapper for hardware suitability only |

### Evaluation Flow

```mermaid
flowchart TD
    A[EvalDataset] --> B[PipelineEvaluator]
    B --> C{Mode?}
    C -->|retrieval or full| D[RetrievalEvaluator]
    C -->|generation or full| E[GenerationEvaluator]
    D --> F[Retrieval Metrics]
    E --> G[LLMJudge]
    G --> H[Generation Metrics]
    F --> I[EvalReport]
    H --> I
    I --> J[MLFlowTracker]
    J --> K[(MLFlow Server)]

    style A fill:#4a9eff,color:#fff
    style I fill:#2ecc71,color:#fff
    style J fill:#f39c12,color:#fff
    style K fill:#d4edda,color:#333
```

### Retrieval Metrics

Retrieval evaluation compares the titles of retrieved chunks against expected source titles from the ground-truth dataset. Title normalization (lowercase, whitespace collapse) ensures fair matching.

| Metric | Description |
|--------|-------------|
| **Recall** | Fraction of expected sources found in retrieved results |
| **Precision** | Fraction of retrieved results that match expected sources |
| **MRR** | Mean Reciprocal Rank -- inverse rank of the first correct result |
| **Found** | List of expected sources that were retrieved |
| **Missing** | List of expected sources that were not retrieved |

### Generation Metrics

Generation evaluation uses an LLM judge to score the quality of generated answers on a 0-1 scale across four dimensions:

| Metric | Description |
|--------|-------------|
| **Faithfulness** | Whether the answer is grounded in the provided context (no hallucination) |
| **Relevance** | Whether the answer addresses the question asked |
| **Coherence** | Whether the answer is logically structured and well-formed |
| **Completeness** | Whether the answer covers all aspects of the question |

### Per-Difficulty Breakdowns

Metrics are computed both as overall aggregates and broken down by query difficulty level:

- **Simple**: Direct factual lookups
- **Medium**: Queries requiring synthesis across chunks
- **Complex**: Multi-hop reasoning and aggregation

This allows identifying whether the pipeline struggles with particular complexity levels and tuning retrieval or generation strategies accordingly.

### CLI Usage

Full evaluation (retrieval and generation):

```bash
python apps/backend-py/main.py eval squid-game --mode full
```

Retrieval-only evaluation:

```bash
python apps/backend-py/main.py eval squid-game --mode retrieval
```

Generation-only evaluation with a specific pipeline mode:

```bash
python apps/backend-py/main.py eval squid-game --mode generation --pipeline-mode hybrid
```

Disable MLFlow logging:

```bash
python apps/backend-py/main.py eval squid-game --mode full --no-mlflow
```

### What existing evaluation measures

The current `eval` command scores one question at a time against a ground-truth JSONL file. Retrieval metrics are source recall, precision, and MRR. Generation metrics are LLM-judge faithfulness, relevance, completeness, and entity accuracy, plus deterministic key-fact coverage and entity exact match. Scores can be broken down by difficulty.

### What existing evaluation misses

The unpaired dataset does not compare two phrasings of the same information need. A detailed prompt and a vague prompt can retrieve different pages and produce different answers, but the standard report averages them as independent samples. There is also no per-pair gap, so a regression that only hurts underspecified questions can be hidden by stronger scores on detailed questions.

Paired quality analysis fills that gap. Each row stores `specific_question`, `vague_question`, and shared `expected_sources`. The analyser queries the same `wiki_id` twice and reports retrieval metrics, optional generation metrics, and `specific - vague` deltas.

```mermaid
flowchart TD
    A[Paired JSONL] --> B[PairedDataset]
    B --> C{wiki_id match?}
    C -->|Yes| D[PairedQualityAnalyzer]
    C -->|No| E[Skip pair]
    D --> F[Query specific prompt]
    D --> G[Query vague prompt]
    F --> H[RetrievalEvaluator]
    G --> H
    F --> I{Generation requested?}
    G --> I
    I -->|Yes| J[GenerationEvaluator]
    H --> K[Gap report JSON]
    J --> K

    style A fill:#4a9eff,color:#fff
    style K fill:#2ecc71,color:#fff
```

Paired retrieval analysis:

```bash
python apps/backend-py/main.py analyze-quality squid-game --mode retrieval
```

Paired retrieval and generation analysis:

```bash
python apps/backend-py/main.py analyze-quality squid-game --mode full
```

### Season scoping

Newcomers ask about seasons, while a wiki may describe events by another name. `SeasonCatalog` reads the season mapping from the `series` section of the per-wiki configuration. Wikis without that section are unaffected.

```mermaid
flowchart TD
    Q[Question] --> SP{Names a spin-off?}
    SP -->|Yes| N[Normal retrieval, all pages]
    SP -->|No| F[Leave out spin-off pages]
    F --> S{Names a season?}
    S -->|No| V[Existing edition, year and vague handling]
    S -->|Yes| K[Keep the season in every retrieval query]
    K --> P[Put the opening of each configured season page first]
    P --> G[Add the season note to the prompt]
    G --> A[Generate answer]
    V --> A
    N --> A
```

- A season number that does not exist uses the latest season's pages.
- A question that names an edition is handled by edition scoping instead. An ordinal that counts seasons, such as "2nd season", "1st and 2nd seasons" or "2nd Squid Game season", is not an edition. Only the first to ninth are read this way, so "33rd season" still means the 33rd edition. Before the singular "season", a comma joins ordinals only in a list that ends in "and", as in "1st, 2nd and 3rd season". "Which came first, the second season or the third season?" therefore names seasons 2 and 3.
- When a question names a season, an ordinal from 1st to 9th is used as an edition only if some ordinal in the question is followed by an event word, as in "33rd Squid Game". In "the 2nd player to die in season 1", the season is used. Larger ordinals are always editions, so "How does season 2 differ from the 33rd?" uses edition scoping.
- How ordinals are read does not depend on the `series` section, so these two rules apply to every wiki.
- `ends_before_winner` stops the winner of a competition being reported as the winner of an earlier season.

### Clarifying questions

A question that points at an event without naming it, such as "Who won the first one?", gets a question back that lists the configured seasons. No retrieval or model call is made, and the result has `needs_clarification` set to `True`.

```mermaid
flowchart TD
    Q[Question] --> N{Names a season, edition or year?}
    N -->|Yes| A[Answer normally]
    N -->|No| U{Points at an unnamed event?}
    U -->|No| A
    U -->|Yes| O{At least two seasons configured and no spin-off named?}
    O -->|Yes| C[Ask which one, listing the seasons]
    O -->|No| Y{Uses a phrase such as that year?}
    Y -->|Yes| G[General message asking for the edition or year]
    Y -->|No| A
```

- Detection uses wording rules. Phrases such as "the first game" and "the last one alive" are answered normally.
- The system does not remember earlier questions, so the reply asks the user to repeat the question with the season.
- The retrieval agent does not use clarifying questions or season scoping.

### Plain-language answers

```mermaid
flowchart TD
    Q[Question] --> L{Asks for a list of people?}
    L -->|Yes| N[Add a note: name everyone supported, say others may be missing]
    L -->|No| G[Generate answer]
    N --> G
    G --> T{Answer uses a glossary term the user did not write?}
    T -->|Yes| E[Add the explanation below the answer]
    T -->|No| R[Return answer]
    E --> R
```

Explanations come from the per-wiki `glossary` and are added after generation. This way they cannot distract the model, and they appear every time a term is used.

### Evaluation and expansion lessons

- Phrase rules can pass a wrong answer that hedges, such as "Player 222 won, but the games are unfinished". Read a sample of passing answers before trusting a score.
- Hold back some evaluation questions and never tune against them. Expansion phrases chosen from the evaluation questions raise scores without improving unseen wording.
- Query expansion must keep qualifiers such as season, edition and year. Replacing the whole question with an expansion term can retrieve a confident answer about the wrong series.

### Hardware suitability versus RAG quality

Hardware suitability and RAG quality are separate checks. `llmfit` estimates whether a model fits local RAM, VRAM, context, and generation speed. `eval` and `analyze-quality` measure retrieval and wiki-grounded answers. A Perfect llmfit rating does not mean the model answers squid-game questions well.

```mermaid
flowchart LR
    A[Candidate model] --> B[llmfit suitability]
    B --> C{Fits this machine?}
    C -->|No| D[Do not use locally]
    C -->|Yes| E[RAG eval / analyze-quality]
    E --> F[Keep or reject on answer quality]

    style B fill:#4a9eff,color:#fff
    style E fill:#2ecc71,color:#fff
```

Check hardware suitability for named models:

```bash
python apps/backend-py/main.py model-fit mistral qwen2.5:7b
```

## Adaptive RAG Pipeline

The `AdaptiveRAGPipeline` classifies incoming queries by complexity and routes them to the optimal retrieval strategy, avoiding unnecessary computation for simple questions while enabling multi-step reasoning for complex ones.

### Query Classification

The `QueryClassifier` uses a single LLM call to categorise queries into three complexity levels:

| Complexity | Description | Strategy |
|---|---|---|
| `SIMPLE` | Direct factual lookup, single entity, short answer | Standard RAG pipeline |
| `MEDIUM` | Requires retrieval and some synthesis | Standard RAG pipeline |
| `COMPLEX` | Multi-hop reasoning, aggregation across sources | Retrieval agent |

Classification uses temperature 0.0 for deterministic results and falls back to `MEDIUM` on any parse failure.

### Routing Flow

```mermaid
flowchart TD
    A[User Query] --> B[QueryClassifier.classify]
    B --> C{Complexity?}
    C -->|SIMPLE| E[RAGPipeline.query]
    C -->|MEDIUM| E
    C -->|COMPLEX| F{Agent available?}
    F -->|Yes| G[RetrievalAgent.run]
    F -->|No| E
    E --> H[Return answer + routing_decision]
    G --> H

    style D fill:#4a9eff,color:#fff
    style E fill:#f39c12,color:#fff
    style G fill:#9b59b6,color:#fff
```

### Retrieval Agent

The `RetrievalAgent` uses a ReAct-style loop where the LLM selects from four tools:

| Tool | Purpose | Signature |
|---|---|---|
| `search` | Find relevant pages via vector retrieval | `search(query: str)` |
| `lookup` | Get detailed content for a specific page | `lookup(page_title: str)` |
| `summarize` | Summarize information about a topic | `summarize(topic: str, context: str)` |
| `finish` | Provide the final answer | `finish(answer: str)` |

Tool calls are parsed from plain-text LLM responses via regex (`TOOL_NAME(arg="value")`), which works with both Ollama and Claude without requiring structured output support. On parse failure, the agent retries up to 3 times before falling back to direct vector-only retrieval.

### Agent Loop

```mermaid
sequenceDiagram
    participant User
    participant Adaptive as AdaptiveRAGPipeline
    participant Classifier as QueryClassifier
    participant Agent as RetrievalAgent
    participant LLM
    participant Retriever

    User->>Adaptive: query(wiki_id, question)
    Adaptive->>Classifier: classify(question)
    Classifier-->>Adaptive: COMPLEX

    Adaptive->>Agent: run(wiki_id, question)
    
    loop Up to max_iterations (default: 5)
        Agent->>LLM: generate(context + question)
        LLM-->>Agent: tool_call(response)
        Agent->>Agent: parse_tool_call(response)
        
        alt search tool
            Agent->>Retriever: retrieve(wiki_id, query)
            Retriever-->>Agent: results
        else lookup tool
            Agent->>Retriever: retrieve(wiki_id, page_title)
            Retriever-->>Agent: page content
        else summarize tool
            Agent->>LLM: generate(summary_prompt)
            LLM-->>Agent: summary
        else finish tool
            Agent-->>Adaptive: {answer, sources, tool_trace}
        end
    end

    alt Max iterations reached
        Agent->>Agent: compose_fallback_answer()
        Agent-->>Adaptive: {answer, sources, tool_trace}
    else Parse failure (3 retries)
        Agent->>Retriever: retrieve(wiki_id, question)
        Agent-->>Adaptive: {answer, sources, tool_trace}
    end

    Adaptive-->>User: {answer, sources, routing_decision}
```

### CLI Modes

The `query` command supports four modes via the `--mode` flag.

Naive mode:

```bash
python apps/backend-py/main.py query squid-game "Who is Gi-hun?" --mode naive
```

Hybrid mode:

```bash
python apps/backend-py/main.py query squid-game "Compare VIPs and guards" --mode hybrid
```

Adaptive mode:

```bash
python apps/backend-py/main.py query squid-game "How do the games relate to the debt crisis?" --mode adaptive
```

Agent mode:

```bash
python apps/backend-py/main.py query squid-game "List all games and their rules" --mode agent
```

The default mode is read from `apps/backend-py/config/model_config.yaml` under `adaptive.default_mode`.

### Result Shape

All modes return the same base dict, with additional fields depending on the mode:

```json
{
  "answer": "The answer text",
  "sources": [{"page_title": "...", "page_url": "..."}],
  "usage": {"input_tokens": 100, "output_tokens": 50},
  "routing_decision": "COMPLEX -> agent",
  "tool_trace": [{"iteration": 1, "tool": "search", "args": {"query": "..."}}],
  "iterations": 3
}
```
