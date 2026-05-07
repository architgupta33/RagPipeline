# RagPipeline

A production-grade RAG (Retrieval-Augmented Generation) pipeline for technical documentation Q&A. Built eval-driven and clone-and-run friendly, starting with LangChain/LangGraph docs.

## Architecture

```
configs/
  pipeline.yaml          # Tunable runtime parameters (chunk size, overlap, retrieval weights)
  sources/
    langchain.yaml        # Per-source ingestion config (repo URL, docs path, file globs)

src/ragpipeline/
  ingestion/
    config.py             # Load and validate source YAML configs
    fetcher.py            # Clone/pull git repos, diff changed files since last SHA
  chunking/
    chunker.py            # Structure-aware markdown chunking with token overlap
  utils/
    utils.py              # Shared utilities: logging setup, pipeline config loader, dataclasses
  cli/
    ingest.py             # uv run ingest --mode full|incremental
    query.py              # uv run query "..."
```

### Key design decisions
- **Incremental ingestion**: tracks last ingested commit SHA per source — only re-chunks changed files on each run
- **Structure-aware chunking**: splits on markdown headers first, then enforces token limits (default 512 tokens, 50-token overlap)
- **Chunk metadata**: every chunk carries `source_library`, `source_file`, `commit_sha`, `section_header` — required for targeted deletion, filtering, and source citation
- **Hybrid retrieval** *(coming)*: BM25 + vector search with a cross-encoder re-ranker
- **Citation enforcement** *(coming)*: every answer cites the source chunk(s) it was grounded in
- **CI-gated eval** *(coming)*: Ragas evaluation pipeline gates merges on regression

### Stack
- Vector store: Chroma (local, no API key needed)
- Embeddings: `sentence-transformers/all-MiniLM-L6-v2`
- LLM: Ollama (local, `llama3`)
- Tokenizer: `tiktoken` (cl100k_base)

## Getting started

### Prerequisites
- Python 3.11+
- [uv](https://docs.astral.sh/uv/) — `pip install uv`

### Install

```bash
git clone https://github.com/architgupta33/RagPipeline.git
cd RagPipeline
uv sync --dev
```

### Run tests

```bash
uv run pytest
```

### Ingest docs

```bash
# Full ingest — clones repo and chunks all matching files
uv run ingest --mode full

# Incremental — only re-chunks files changed since last ingested SHA
uv run ingest --mode incremental --source langchain
```

### Query

```bash
uv run query "How do I create a custom chain in LangChain?"
```

### Tune pipeline parameters

Edit [`configs/pipeline.yaml`](configs/pipeline.yaml) — no code changes needed:

```yaml
chunking:
  max_tokens_per_chunk: 512
  chunk_overlap_tokens: 50

retrieval:
  bm25_weight: 0.5
  vector_weight: 0.5
  top_k: 10
  reranker_top_k: 3
```

### Add a new doc source

Add a YAML file under `configs/sources/`:

```yaml
source_id: langgraph
git_repo_url: https://github.com/langchain-ai/langgraph
docs_path: docs
file_globs:
  - "**/*.md"
last_ingested_sha: null
```

No code changes required.

## Development

```bash
# Lint
uv run ruff check src tests

# Type check
uv run mypy

# Run a single test file
uv run pytest tests/unit/ingestion/test_fetcher.py
```

## Phases

| Phase | Status | Description |
|-------|--------|-------------|
| 1 — Ingestion layer | ✅ Done | Config loader, git fetcher, structure-aware chunker |
| 2 — Embedding & vector store | 🔜 Next | Embed chunks, store with metadata, source-aware filtering |
| 3 — Retrieval & generation | ⬜ Planned | Hybrid search, reranking, grounded generation with citations |
| 4 — Evaluation framework | ⬜ Planned | Ragas pipeline, hit rate, MRR, faithfulness metrics |
| 5 — Iteration & write-up | ⬜ Planned | Experiments, findings, LinkedIn write-up |
