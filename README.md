## Project Overview

A RAG pipeline that ingests and indexes content from multiple wiki sources into a single unified system. Compatible with any MediaWiki-based wiki -- including Fandom wikis and independent instances like runescape.wiki. Wikis are registered by slug and URL, each gets its own isolated vector collection, and you can query any registered wiki with natural language questions backed by a local LLM (Ollama by default) or Claude.

## Project Structure

```
wiki-rag/
├── main.py                          CLI entry point
├── requirements.txt                 Package dependencies
├── setup.sh                         Environment setup script
├── setup.py                         Package configuration
├── dockerfile                       Container image
├── docker-compose.yaml              Container orchestration
├── pytest.ini                       Test runner configuration
├── ruff.toml                        Linter configuration
│
├── config/
│   ├── model_config.yaml            LLM, chunking, vector store, retrieval settings
│   ├── prompt_templates.yaml        RAG prompt templates
│   ├── logging_config.yaml          Logging levels and handlers
│   └── demo_wikis.yaml              Demo notebook wiki definitions
│
├── src/
│   ├── registry/                    Wiki registry (CRUD, YAML persistence)
│   │   └── registry.py
│   ├── ingestion/                   MediaWiki API client, wikitext preprocessor, ingestor
│   │   ├── mediawiki_client.py
│   │   ├── preprocessor.py
│   │   └── ingestor.py
│   ├── indexing/                    Vector store (ChromaDB), Ollama embedder
│   │   ├── vector_store.py
│   │   └── ollama_embedder.py
│   ├── retrieval/                   Retrieval strategies
│   │   ├── retriever.py             Per-wiki semantic retriever
│   │   ├── bm25_index.py            BM25 keyword index
│   │   ├── hybrid_retriever.py      Vector + BM25 with RRF fusion
│   │   ├── rrf_merger.py            Reciprocal rank fusion
│   │   ├── query_transformer.py     Query expansion and HyDE
│   │   └── reranker.py              LLM-based reranking
│   ├── pipeline/                    Query pipelines
│   │   ├── rag_pipeline.py          End-to-end RAG (retrieve, prompt, LLM)
│   │   ├── adaptive_pipeline.py     Complexity-routed adaptive pipeline
│   │   ├── query_classifier.py      SIMPLE / MEDIUM / COMPLEX classification
│   │   └── agent.py                 Multi-step retrieval agent
│   ├── knowledge/                   Knowledge enrichment
│   │   ├── summarizer.py            Page-level LLM summarization
│   │   ├── summary_store.py         Summary vector collection
│   │   ├── backlink_extractor.py    Wikilink graph extraction
│   │   ├── knowledge_graph.py       SQLite-backed page relationship graph
│   │   └── feedback_loop.py         Q&A logging and concept extraction
│   ├── evaluation/                  Evaluation framework
│   │   ├── dataset.py               JSONL dataset loader
│   │   ├── retrieval_evaluator.py   Source recall, precision, MRR
│   │   ├── generation_evaluator.py  Answer quality scoring
│   │   ├── judge.py                 LLM-as-judge scoring
│   │   ├── rubrics.py               Scoring rubric definitions
│   │   ├── pipeline_evaluator.py    Full pipeline evaluation orchestrator
│   │   └── mlflow_tracker.py        MLFlow experiment tracking
│   ├── llm/                         LLM providers
│   │   ├── base.py                  Abstract base class
│   │   ├── ollama_client.py         Ollama implementation
│   │   └── claude_client.py         Anthropic Claude implementation
│   ├── handlers/                    Error handling and retry logic
│   │   └── error_handler.py
│   └── utils/                       Cross-cutting utilities
│       ├── logger.py                Structured logger
│       ├── rate_limiter.py          Per-host rate limiting
│       ├── token_counter.py         Token counting (tiktoken)
│       └── cache.py                 Local disk cache
│
├── data/                            Runtime data (gitignored)
│   ├── chroma/                      Vector store persistence
│   ├── bm25/                        BM25 index files
│   ├── eval/                        Evaluation datasets and results
│   └── registry.yaml                Wiki registry state
│
├── docs/                            Documentation
│   ├── architecture.md              System design, data flows, class diagrams
│   ├── configuration.md             Config files, env vars, provider switching
│   ├── ingestion.md                 MediaWiki fetching, preprocessing, chunking
│   └── api-reference.md             Full module, class, and method reference
│
├── notebooks/
│   └── demo.ipynb                   Multi-wiki demo walkthrough
│
└── scripts/
    └── check.py                     CI helper script
```

## Getting Started

```bash
# Clone the repository
git clone <repo-url> && cd wiki-rag

# Set up the environment
bash setup.sh
source .venv/bin/activate

# Pull Ollama models (one-time)
ollama serve
ollama pull mistral
ollama pull nomic-embed-text
```

## CLI Commands

### Register a wiki

Add a MediaWiki-based wiki to the registry. The `wiki_id` is a slug used to reference the wiki in all other commands.

```bash
python main.py register squid-game "Squid Game Wiki" https://squid-game.fandom.com
```

### List registered wikis

Show all wikis in the registry with their current status and last indexed timestamp.

```bash
python main.py list
```

### Index a wiki

Fetch all pages from the wiki, preprocess wikitext, chunk into segments, and index into the vector store.

```bash
python main.py index squid-game
```

Generate page-level summaries alongside chunks (requires additional LLM calls):

```bash
python main.py index squid-game --with-summaries
```

### Query a wiki

Ask a natural language question against an indexed wiki.

```bash
python main.py query squid-game "Who is Seong Gi-hun?"
```

Specify the number of chunks to retrieve:

```bash
python main.py query squid-game "Who is Seong Gi-hun?" --top-k 10
```

Choose a retrieval mode:

```bash
# Vector-only (default)
python main.py query squid-game "Who are the VIPs?" --mode naive

# Hybrid vector + BM25
python main.py query squid-game "Who are the VIPs?" --mode hybrid

# Complexity-routed (SIMPLE -> LLM-only, MEDIUM -> RAG, COMPLEX -> agent)
python main.py query squid-game "Compare the final game across seasons" --mode adaptive

# Always use the multi-step retrieval agent
python main.py query squid-game "Which characters survive all six games?" --mode agent
```

Switch LLM provider per query:

```bash
# Use Ollama (default)
python main.py query squid-game "Who is Seong Gi-hun?" --provider ollama

# Use Anthropic Claude (requires ANTHROPIC_API_KEY)
python main.py query squid-game "Who is Seong Gi-hun?" --provider claude
```

### Evaluate pipeline quality

Run retrieval and/or generation evaluation against a ground-truth dataset.

```bash
# Full evaluation (retrieval + generation)
python main.py eval squid-game

# Retrieval only
python main.py eval squid-game --mode retrieval

# Generation only
python main.py eval squid-game --mode generation

# Specify pipeline mode and top-k
python main.py eval squid-game --pipeline-mode hybrid --top-k 10

# Use a custom dataset path
python main.py eval squid-game --dataset path/to/custom_eval.jsonl

# Write results to a specific file
python main.py eval squid-game --output results.json

# Use Claude for the judge, Ollama for RAG
python main.py eval squid-game --provider ollama --judge-provider claude

# Disable MLFlow logging
python main.py eval squid-game --no-mlflow
```

### Remove a wiki

Remove a wiki from the registry and delete its vector collection, summaries, and BM25 index.

```bash
python main.py remove squid-game
```

## Documentation

| Document | Description |
|----------|-------------|
| [Architecture](docs/architecture.md) | System design, data flows, module dependencies, and class diagrams |
| [Configuration](docs/configuration.md) | All config files, environment variables, and provider switching |
| [Ingestion Pipeline](docs/ingestion.md) | MediaWiki fetching, wikitext preprocessing, and chunking algorithm |
| [API Reference](docs/api-reference.md) | Full module, class, and method reference |
