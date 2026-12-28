# wiki-rag

## Project Overview

A RAG pipeline that ingests and indexes content from multiple wiki sources into a single unified system. Compatible with any MediaWiki-based wiki -- including Fandom wikis and independent instances like runescape.wiki. Wikis are registered by slug and URL, each gets its own isolated vector collection, and you can query any registered wiki with natural language questions backed by a local LLM (Ollama by default) or Claude.

The repository is a small monorepo. The Python backend lives in `apps/backend-py`. The Next.js shell lives in `apps/frontend-ts` and talks to the Python HTTP API only. Runtime wiki data stays in `data/` at the repository root.

## Project Structure

```
wiki-rag/
├── apps/
│   ├── backend-py/                  Python RAG pipeline, CLI, tests, and health API
│   │   ├── main.py                  CLI entry point
│   │   ├── api.py                   FastAPI entry point
│   │   ├── requirements.txt         Package dependencies
│   │   ├── pytest.ini               Test runner configuration
│   │   ├── ruff.toml                Linter configuration
│   │   ├── setup.py                 Package configuration
│   │   ├── config/
│   │   │   ├── model_config.yaml    LLM, chunking, vector store, retrieval settings
│   │   │   ├── prompt_templates.yaml RAG prompt templates
│   │   │   ├── logging_config.yaml  Logging levels and handlers
│   │   │   └── demo_wikis.yaml      Demo notebook wiki definitions
│   │   ├── src/
│   │   │   ├── api/                 FastAPI application and GET /health
│   │   │   ├── registry/            Wiki registry (CRUD, YAML persistence)
│   │   │   ├── ingestion/           MediaWiki API client, wikitext preprocessor, ingestor
│   │   │   ├── indexing/            Vector store (ChromaDB), Ollama embedder
│   │   │   ├── retrieval/           Retrieval strategies
│   │   │   ├── pipeline/            Query pipelines
│   │   │   ├── knowledge/           Knowledge enrichment
│   │   │   ├── evaluation/          Evaluation framework
│   │   │   ├── llm/                 LLM providers
│   │   │   ├── handlers/            Error handling and retry logic
│   │   │   └── utils/               Cross-cutting utilities, including repo path helpers
│   │   ├── tests/                   Offline unit tests
│   │   ├── notebooks/
│   │   │   └── demo.ipynb           Multi-wiki demo walkthrough
│   │   └── scripts/
│   │       └── check.py             Local pre-push check script
│   └── frontend-ts/                 Next.js TypeScript shell
│
├── data/                            Runtime data at repo root (gitignored contents)
│   ├── chroma/                      Vector store persistence
│   ├── bm25/                        BM25 index files
│   ├── eval/                        Evaluation datasets and results
│   └── registry.yaml                Wiki registry state
│
├── docs/                            Documentation
│   ├── architecture.md              System design, data flows, class diagrams
│   ├── configuration.md             Config files, env vars, provider switching
│   ├── ingestion.md                 MediaWiki fetching, preprocessing, chunking
│   └── api-reference.md             HTTP health API, CLI, and module reference
│
├── scripts/
│   ├── ensure-deps.sh               Repair missing or broken .venv and Node dependencies
│   └── dev.sh                       Start backend and frontend with port scan
│
├── Makefile                         make setup, make dev, make test, make lint, make model-fit
├── package.json                     Root pnpm scripts, including pnpm dev
├── pnpm-workspace.yaml              Workspace membership for apps/frontend-ts
├── setup.sh                         Environment setup script
├── dockerfile                       Backend container image
└── docker-compose.yaml              Backend compose service
```

## Getting Started

Clone the repository:

```bash
git clone <repo-url> && cd wiki-rag
```

Create or repair the Python virtual environment and install workspace dependencies:

```bash
make setup
```

Equivalent setup script:

```bash
bash setup.sh
```

Activate the virtual environment if your shell does not do so automatically:

```bash
source .venv/bin/activate
```

Copy the environment template if setup did not already create `.env`, then review the values. Do not commit `.env`.

```bash
cp .env.example .env
```

Start Ollama (one-time model pull):

```bash
ollama serve
```

Pull the default chat model:

```bash
ollama pull mistral
```

Pull the default embedding model:

```bash
ollama pull nomic-embed-text
```

Start the backend health API and the Next.js shell. `make dev` repairs a missing or broken `.venv` or `node_modules` before boot:

```bash
make dev
```

Equivalent pnpm boot:

```bash
pnpm dev
```

Preferred ports are 8000 for the backend and 3000 for the frontend. If a preferred port is busy, boot scans the next 20 ports and prints the chosen URLs. The frontend receives `NEXT_PUBLIC_API_BASE_URL` for the selected backend port.

Backend health check on the preferred port:

```bash
curl http://localhost:8000/health
```

The response body is `{"status":"ok"}`. Open the frontend URL printed by `make dev` (preferred `http://localhost:3000`) to load the placeholder shell.

```mermaid
flowchart TD
    A[Clone repository] --> B["make setup / bash setup.sh"]
    B --> C["make dev / pnpm dev"]
    C --> D[Repair .venv and Node deps if needed]
    D --> E[Scan ports: backend 8000, frontend 3000]
    E --> F["FastAPI GET /health"]
    E --> G[Next.js placeholder shell]
    G -->|NEXT_PUBLIC_API_BASE_URL| F
    H["python apps/backend-py/main.py"] --> I[Register / index / query / eval]
    I --> J["data/ at repository root"]
    F --> J
```

## Developer Checks

Run offline unit tests:

```bash
make test
```

Run backend and frontend linters:

```bash
make lint
```

Typecheck the frontend:

```bash
pnpm --filter frontend-ts typecheck
```

## Docker

Build and start the backend health API. Repo-root `data/` is mounted at `/app/data`:

```bash
docker compose up --build
```

Run a CLI command in the backend image:

```bash
docker compose run --rm wiki-rag python apps/backend-py/main.py list
```

## CLI Commands

Run CLI commands from the repository root after activating `.venv`.

### Register a wiki

Add a MediaWiki-based wiki to the registry. The `wiki_id` is a slug used to reference the wiki in all other commands.

```bash
python apps/backend-py/main.py register squid-game "Squid Game Wiki" https://squid-game.fandom.com
```

### List registered wikis

Show all wikis in the registry with their current status and last indexed timestamp.

```bash
python apps/backend-py/main.py list
```

### Index a wiki

Fetch all pages from the wiki, preprocess wikitext, chunk into segments, and index into the vector store.

```bash
python apps/backend-py/main.py index squid-game
```

Generate page-level summaries alongside chunks (requires additional LLM calls):

```bash
python apps/backend-py/main.py index squid-game --with-summaries
```

### Query a wiki

Ask a natural language question against an indexed wiki.

```bash
python apps/backend-py/main.py query squid-game "Who is Seong Gi-hun?"
```

Specify the number of chunks to retrieve:

```bash
python apps/backend-py/main.py query squid-game "Who is Seong Gi-hun?" --top-k 10
```

Vector-only retrieval:

```bash
python apps/backend-py/main.py query squid-game "Who are the VIPs?" --mode naive
```

Hybrid vector plus BM25 retrieval:

```bash
python apps/backend-py/main.py query squid-game "Who are the VIPs?" --mode hybrid
```

Complexity-routed retrieval (`SIMPLE` uses the LLM only, `MEDIUM` uses RAG, `COMPLEX` uses the agent):

```bash
python apps/backend-py/main.py query squid-game "Compare the final game across seasons" --mode adaptive
```

Always use the multi-step retrieval agent:

```bash
python apps/backend-py/main.py query squid-game "Which characters survive all six games?" --mode agent
```

Query with Ollama (default):

```bash
python apps/backend-py/main.py query squid-game "Who is Seong Gi-hun?" --provider ollama
```

Query with Anthropic Claude (requires `ANTHROPIC_API_KEY`):

```bash
python apps/backend-py/main.py query squid-game "Who is Seong Gi-hun?" --provider claude
```

### Evaluate pipeline quality

Run retrieval and generation evaluation against a ground-truth dataset.

```bash
python apps/backend-py/main.py eval squid-game
```

Retrieval only:

```bash
python apps/backend-py/main.py eval squid-game --mode retrieval
```

Generation only:

```bash
python apps/backend-py/main.py eval squid-game --mode generation
```

Specify pipeline mode and top-k:

```bash
python apps/backend-py/main.py eval squid-game --pipeline-mode hybrid --top-k 10
```

Use a custom dataset path:

```bash
python apps/backend-py/main.py eval squid-game --dataset path/to/custom_eval.jsonl
```

Write results to a specific file:

```bash
python apps/backend-py/main.py eval squid-game --output results.json
```

Use Claude for the judge and Ollama for RAG:

```bash
python apps/backend-py/main.py eval squid-game --provider ollama --judge-provider claude
```

Disable MLFlow logging:

```bash
python apps/backend-py/main.py eval squid-game --no-mlflow
```

### Analyse specific versus vague prompt quality

Compare paired prompts that ask for the same information with different amounts of detail.

Retrieval-only paired analysis:

```bash
python apps/backend-py/main.py analyze-quality squid-game --mode retrieval
```

Retrieval and generation paired analysis:

```bash
python apps/backend-py/main.py analyze-quality squid-game --mode full
```

Write the paired report to a specific file:

```bash
python apps/backend-py/main.py analyze-quality squid-game --mode retrieval --output data/eval/results/paired.json
```

### Check whether a model fits this machine

`llmfit` is an optional host tool. It estimates hardware suitability only. It does not score wiki answers.

Show the ranked fit table when `llmfit` is on `PATH`:

```bash
make model-fit
```

Check named models through the project wrapper:

```bash
python apps/backend-py/main.py model-fit mistral qwen2.5:7b
```

After a model fits, compare RAG quality with `analyze-quality` or `eval`.

### Remove a wiki

Remove a wiki from the registry and delete its vector collection, summaries, and BM25 index.

```bash
python apps/backend-py/main.py remove squid-game
```

## Documentation

| Document | Description |
|----------|-------------|
| [Architecture](docs/architecture.md) | System design, data flows, module dependencies, and class diagrams |
| [Configuration](docs/configuration.md) | All config files, environment variables, and provider switching |
| [Ingestion Pipeline](docs/ingestion.md) | MediaWiki fetching, wikitext preprocessing, and chunking algorithm |
| [API Reference](docs/api-reference.md) | HTTP health API, CLI, module, class, and method reference |
