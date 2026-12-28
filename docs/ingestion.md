# Ingestion Pipeline

## Overview

The ingestion pipeline fetches all main-namespace pages from a registered MediaWiki wiki, preprocesses the raw wikitext into clean plain text, splits it into token-sized chunks with overlap, and produces chunk dicts ready for the vector store and BM25 index.

```mermaid
flowchart LR
    A[WikiRegistry] -->|base_url| B[MediaWikiClient]
    B -->|page titles| C[fetch_all_page_titles]
    C -->|paginated| D[fetch_pages_batch]
    D -->|raw wikitext| E[BacklinkExtractor]
    E -->|linked page titles| F[Preprocessor]
    F -->|clean text| G[Chunker]
    G -->|chunk dicts + backlinks| H[VectorStore]
    G -->|chunk dicts| I[BM25Index]

    opt --with-summaries
        D -->|preprocessed text| J[WikiSummarizer]
        J -->|summaries| K[SummaryStore]
        K -->|upsert| L["{wiki_id}_summaries"]
    end
```

---

## Step 1: Fetch Page Titles

**Module**: `apps/backend-py/src/ingestion/mediawiki_client.py` -- `MediaWikiClient.fetch_all_page_titles()`

The client queries the MediaWiki `action=query&list=allpages` endpoint with these constraints:

| Parameter | Value | Purpose |
|-----------|-------|---------|
| `apnamespace` | `0` | Main content namespace only (excludes Talk, User, Template, etc.) |
| `apfilterredir` | `nonredirects` | Skip redirect pages |
| `aplimit` | `500` | Pages per API call |

Pagination is handled automatically via MediaWiki's `continue` tokens. Each batch of 500 titles is fetched sequentially, with the next batch's token appended to the request parameters until no `continue` key is returned.

All requests pass through the `RateLimiter` (default: 2 requests/second per host) and are wrapped with `@retry_with_backoff` (3 retries, exponential backoff starting at 1 second).

---

## Step 2: Fetch Page Content (Batch)

**Module**: `apps/backend-py/src/ingestion/mediawiki_client.py` -- `MediaWikiClient.fetch_pages_batch(titles)`

Pages are fetched in batches of 50 titles via `action=query&prop=revisions` with:

| Parameter | Value | Purpose |
|-----------|-------|---------|
| `prop` | `revisions` | Get raw wikitext via revision content |
| `rvprop` | `content` | Include the full page content |
| `rvlimit` | `50` | Titles per API call |
| `redirects` | `true` | Follow redirects automatically |

Pages shorter than 50 bytes of wikitext (after parsing) are skipped. API errors and missing pages are logged as warnings.

Results are cached to disk (`data/cache/`) keyed by URL + params hash, with a 24-hour TTL. Subsequent ingestion runs for the same wiki will hit cache for pages that have not changed.

---

## Step 3: Wikitext Preprocessing

**Module**: `apps/backend-py/src/ingestion/preprocessor.py` -- `preprocess_wikitext(wikitext)`

Raw wikitext contains significant structural noise that would degrade embedding quality if left untreated. The preprocessor applies these transformations in order:

```mermaid
flowchart TD
    A[Raw Wikitext] --> B[Remove Templates]
    B --> C[Clean Orphaned Table Syntax]
    C --> D[Remove Links]
    D --> E[Clean Markup]
    E --> F[Normalise Whitespace]
    F --> G[Clean Plain Text]

    B --- B1["Infoboxes"]
    B --- B2["Navboxes"]
    B --- B3["Sidebars"]

    D --- D1["[[Category:...]]"]
    D --- D2["[[File:...]]"]
    D --- D3["[[Image:...]]"]
    D --- D4["External links"]

    E --- E1["<ref> tags"]
    E --- E2["HTML tags"]
    E --- E3["Tables"]
    E --- E4["Galleries"]
    E --- E5["Magic words"]
    E --- E6["HTML comments"]
```

### Removed Elements

| Element | Pattern | Reason |
|---------|---------|--------|
| Infoboxes | `\{\{infobox.*?\}\}` | Structured data tables, not prose content |
| Navboxes | `\{\{navbox.*?\}\}` | Navigation templates, repeated across pages |
| Navbox close tags | `\{\{/navbox\}\}` | Closing tags for nested navboxes |
| Sidebars | `\{\{sidebar.*?\}\}` | Layout templates |
| Categories | `\[\[category:.*?\]\]` | Metadata, not content |
| File links | `\[\[file:.*?\]\]` | Image references |
| Image links | `\[\[image:.*?\]\]` | Image references |
| References | `<ref.*?</ref>` | Citation markup |
| Self-closing refs | `<ref\s*/\s*>` | Empty reference tags |
| HTML tags | `<[^>]+>` | Residual HTML |
| Tables | `\{\|.*?\|\}` | Wikitext tables |
| Galleries | `<gallery.*?</gallery>` | Image galleries |
| Nowiki blocks | `<nowiki.*?</nowiki>` | No-parse content blocks |
| Source blocks | `<source.*?</source>` | Source code blocks |
| Code blocks | `<code.*?</code>` | Inline code blocks |
| Magic words | `__[A-Z]+__` | `__NOTOC__`, `__NOEDITSECTION__`, etc. |
| Comments | `<!--.*?-->` | HTML comments |

### Cleaned (Orphaned Table Syntax)

After template stripping, some nested tables leave behind orphaned row separators and cell attributes:

| Element | Pattern | Reason |
|---------|---------|--------|
| Row separators | `^\s*\|-.*$` | `|-` lines from tables whose `{|` opener was inside a stripped template |
| Cell attributes | `^\s*(rowspan\|colspan)=` | `rowspan="2" |` and `colspan="8" |` attribute lines |

### Resolved Elements

| Element | Transformation | Example |
|---------|---------------|---------|
| Wikilinks | `[[Target\|Display]]` becomes `Display` | `[[Dragon claws\|claws]]` becomes `claws` |
| Headings | `== Title ==` becomes `Title` | Strip `=` markers |
| Bullet lists | `* item` becomes `item` | Strip `*` prefix |
| Numbered lists | `# item` becomes `item` | Strip `#` prefix |
| External links | `[url text]` becomes `text` | Strip URL, keep display text |

### Whitespace Normalisation

Three or more consecutive newlines are collapsed to exactly two (one blank line between paragraphs).

---

## Step 4: Chunking

**Module**: `apps/backend-py/src/ingestion/ingestor.py` -- `Ingestor._split_by_tokens(text)`

The preprocessed text is split into overlapping chunks at paragraph boundaries.

### Algorithm

```mermaid
flowchart TD
    A[Split text by double newlines] --> B[Paragraphs]
    B --> C{Current + next > chunk_size?}
    C -->|No| D[Add paragraph to current buffer]
    D --> C
    C -->|Yes| E[Emit current buffer as chunk]
    E --> F[Keep trailing paragraphs up to overlap limit]
    F --> G[Start new buffer with overlap + next paragraph]
    G --> C
    B -->|No more paragraphs| H[Emit remaining buffer as final chunk]
```

### Parameters (from `apps/backend-py/config/model_config.yaml`)

| Parameter | Default | Description |
|-----------|---------|-------------|
| `chunk_size_tokens` | `512` | Target chunk size in tiktoken tokens |
| `chunk_overlap_tokens` | `64` | Number of tokens of overlap between consecutive chunks |

### Why Paragraph-Based Splitting

Splitting on paragraph boundaries (double newlines) rather than at arbitrary token positions keeps related sentences together. This produces more coherent embeddings because each chunk represents a self-contained section of the page.

The overlap ensures that information at the boundary between two chunks is present in both, preventing retrieval failures for questions that happen to span a chunk boundary.

### Skip Conditions

Pages with fewer than 10 tokens after preprocessing are skipped entirely (they are typically stubs, disambiguation pages, or pages that were reduced to nothing by the preprocessor).

### Chunk Output Format

Each chunk is a dict:

```python
{
    "text": "The clean text content of the chunk...",
    "metadata": {
        "wiki_id": "runescape",
        "page_title": "Dragon claws",
        "page_url": "https://runescape.wiki/wiki/Dragon_claws",
        "chunk_index": 3,
        "page_id": 12345,
        "backlinks": ["Combat", "Melee", "Special attacks"],
    }
}
```

The `wiki_id` is set to `None` during ingestion and populated by the `VectorStore.upsert_chunks()` method to avoid coupling the ingestor to the wiki identity.

---

## Rate Limiting and Caching

### Rate Limiter

**Module**: `apps/backend-py/src/utils/rate_limiter.py` -- `RateLimiter`

A per-host token-bucket rate limiter ensures we do not overwhelm any single wiki's API:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `requests_per_second` | `2.0` | Sustained rate per host |
| `burst_size` | `4.0` | Maximum burst (2x sustained rate) |

Each unique hostname gets its own independent bucket. When the bucket is empty, the caller blocks until enough tokens are refilled.

### Disk Cache

**Module**: `apps/backend-py/src/utils/cache.py` -- `DiskCache`

API responses are cached to `data/cache/` as JSON files:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `ttl_seconds` | `86400` (24 hours) | Cache entry lifetime |
| `cache_key` | SHA-256 of URL + params | Deterministic, collision-resistant |

The cache is transparent -- if a cached response exists and has not expired, the API call is skipped entirely. This significantly speeds up re-ingestion of wikis that have not changed much.

---

## Step 5: BM25 Indexing (Hybrid Mode)

**Module**: `apps/backend-py/src/retrieval/bm25_index.py` -- `BM25Index.build(wiki_id, chunks)`

When hybrid retrieval is enabled (`retrieval.mode: "hybrid"` in `apps/backend-py/config/model_config.yaml`), a BM25 index is built alongside the vector index.

### BM25 Index Structure

The BM25 index uses the `rank-bm25` library (BM25Okapi variant) to build a sparse keyword index from the chunk texts. The index is persisted to disk at `data/bm25/{wiki_id}_bm25.json`.

### Indexing Process

1. Extract plain text from all chunks (same chunks that go to the vector store)
2. Tokenize the corpus (simple whitespace-based tokenization)
3. Build BM25Okapi index with default parameters
4. Persist chunks and index metadata to JSON file

### Persistence Format

The JSON file contains the chunk list (not the BM25 index data structure itself, which is rebuilt on load):

```json
[
  {
    "text": "Chunk text content...",
    "metadata": {
      "wiki_id": "runescape",
      "page_title": "Dragon claws",
      "page_url": "https://runescape.wiki/wiki/Dragon_claws",
      "chunk_index": 0,
      "page_id": 12345
    }
  },
  ...
]
```

The BM25 index is rebuilt in memory when loaded via `BM25Index.load(wiki_id)`.

### When BM25 Index is Built

The BM25 index is built in the CLI `index` command after successful vector store upsert, only when `retrieval.mode` is `"hybrid"`. This means:

- Wikis indexed in `"vector"` mode will not have a BM25 index
- Switching to `"hybrid"` mode requires re-indexing existing wikis
- The `remove` command deletes both vector collection and BM25 index

### Disk Space Considerations

BM25 index files are typically 1-3MB per wiki (for 1000-5000 chunks). This is negligible compared to ChromaDB storage but should be considered for large-scale deployments with hundreds of wikis.

---

## Step 6: Backlink Extraction

**Module**: `apps/backend-py/src/knowledge/backlink_extractor.py` -- `extract_backlinks(wikitext, source_page)`

Before preprocessing, each page's raw wikitext is scanned for internal wikilinks using the pattern `\[\[([^\]]+)\]\]`. Extracted links are parsed to handle both `[[Target]]` and `[[Target|Display]]` syntax.

### Filtering Rules

Links are excluded if they:
- Point to external URLs (contain `://`)
- Belong to special namespaces (`Category:`, `File:`, `Image:`, `Template:`, `Help:`, `MediaWiki:`, `Module:`, `User:`, `User talk:`, `Wikipedia:`)

### Deduplication

Duplicate links to the same page are removed while preserving insertion order (via `dict.fromkeys()`). A page may link to the same target multiple times across different sections, but only one entry is retained.

### Integration with Chunk Metadata

Extracted backlinks are stored in each chunk's metadata under the `backlinks` key as a list of page titles:

```python
{
    "text": "Chunk content...",
    "metadata": {
        "wiki_id": "runescape",
        "page_title": "Dragon claws",
        "page_url": "https://runescape.wiki/wiki/Dragon_claws",
        "chunk_index": 0,
        "page_id": 12345,
        "backlinks": ["Combat", "Melee", "Special attacks"],
    }
}
```

This enables cross-page context during retrieval, supporting future knowledge graph traversal and multi-hop queries.

---

## Step 7: Page Summarization (Optional)

**Module**: `apps/backend-py/src/knowledge/summarizer.py` -- `WikiSummarizer`, `apps/backend-py/src/knowledge/summary_store.py` -- `SummaryStore`

When `--with-summaries` is passed to the `index` command, the system generates page-level summaries for up to 100 pages.

### Summarization Process

```mermaid
flowchart TD
    A[Raw wikitext] --> B[preprocess_wikitext]
    B --> C[Clean plain text]
    C --> D[WikiSummarizer.summarize_batch]
    D --> E{For each page}
    E --> F[LLM generate: temp 0.2, max 256 tokens]
    F --> G[3-5 sentence summary]
    G --> H[SummaryStore.upsert_summaries]
    H --> I["{wiki_id}_summaries ChromaDB collection"]
```

### Summary Characteristics

| Parameter | Value | Reason |
|-----------|-------|--------|
| Temperature | 0.2 | Low temperature ensures consistent, factual output |
| Max tokens | 256 | Keeps summaries concise |
| Length | 3-5 sentences | Dense factual overviews, not verbose descriptions |
| Batch size | Up to 100 pages | Balances coverage with processing time |

### Summary Storage

Summaries are stored in a dedicated ChromaDB collection named `{wiki_id}_summaries`. Each summary is stored as a chunk with metadata including `page_title` and `page_type: "summary"`. This separation enables two-stage retrieval:

1. **Stage 1**: Search summaries for broad topic matching
2. **Stage 2**: Retrieve detailed chunks from top-matching pages

### When to Use Summaries

- Wikis with long, detailed pages where an overview is valuable before reading chunks
- Query types like "What is this page about?" or "Give me an overview of..."
- Situations where reducing the number of retrieved chunks improves precision

Summary generation requires an LLM (Ollama or Claude) and adds significant processing time. Use selectively.
