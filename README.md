## Project Overview

A RAG pipeline that ingests and indexes content from multiple wiki sources into a single unified system. Compatible with any MediaWiki-based wiki -- including Fandom wikis and independent instances like runescape.wiki. Wikis are registered by slug and URL, each gets its own isolated vector collection, and you can query any registered wiki with natural language questions backed by a local LLM (Ollama by default) or Claude.

## Project Structure

```
wiki-rag/
  config/          Model, embedding, logging, and prompt configuration
  src/
    registry/      Wiki registry (CRUD, YAML persistence)
    ingestion/     MediaWiki API client, wikitext preprocessor, ingestor
    indexing/      Vector store (ChromaDB), Ollama embedder
    retrieval/     Per-wiki semantic retriever
    pipeline/      End-to-end RAG pipeline (retrieve, prompt, LLM)
    llm/           LLM providers (Ollama, Claude) with abstract base
    handlers/      Error handling, retry logic, error classification
    utils/         Rate limiter, token counter, disk cache, logger
  data/            Registry state, vector store, cache, logs
  docs/            Architecture, configuration, ingestion, and API reference
  notebooks/       Demo notebook (multi-wiki)
  tasks/           Project todo and lessons learned
```

## Getting Started

```bash
# 1. Clone the repository
git clone <repo-url> && cd wiki-rag

# 2. Set up the environment
bash setup.sh
source .venv/bin/activate

# 3. Pull Ollama models (one-time)
ollama serve
ollama pull mistral
ollama pull nomic-embed-text

# 4. Register a wiki
python main.py register squid-game "Squid Game Wiki" https://squid-game.fandom.com

# 5. Index it
python main.py index squid-game

# 6. Query it
python main.py query squid-game "Who is Seong Gi-hun?"
```

### Using Claude (optional)

```bash
# Set your API key
cp .env.example .env
# Edit .env and set:
#   LLM_PROVIDER=claude
#   ANTHROPIC_API_KEY=sk-ant-...

# Query with Claude
python main.py query squid-game "Who is Seong Gi-hun?" --provider claude
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `register <id> <name> <url>` | Add a wiki to the registry |
| `list` | Show all registered wikis and their status |
| `index <id>` | Ingest and index a registered wiki |
| `query <id> "<question>"` | Query a specific wiki |
| `remove <id>` | Remove a wiki and its vector collection |

## Documentation

| Document | Description |
|----------|-------------|
| [Architecture](docs/architecture.md) | System design, data flows, module dependencies, and class diagrams |
| [Configuration](docs/configuration.md) | All config files, environment variables, and provider switching |
| [Ingestion Pipeline](docs/ingestion.md) | MediaWiki fetching, wikitext preprocessing, and chunking algorithm |
| [API Reference](docs/api-reference.md) | Full module, class, and method reference |

## Core Files

| File | Description |
|------|-------------|
| `requirements.txt` | Package dependencies |
| `main.py` | CLI entry point |
| `config/model_config.yaml` | LLM, chunking, vector store, and retrieval settings |
| `config/prompt_templates.yaml` | RAG prompt templates |
| `config/logging_config.yaml` | Logging levels and handlers |
| `dockerfile` / `docker-compose.yaml` | Containerization setup |
| `setup.sh` | Environment setup script |
