# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Production-grade RAG pipeline for technical documentation Q&A, starting with LangChain/LangGraph docs. Built to be extensible (adding a new doc source = adding a config entry), eval-driven, and clone-and-run friendly.

Read `TELEMETRY.md` at the start of every session and before any architectural or design change. Append findings to it after any session that produces a non-obvious learning.

## Development Workflow

### Test-First for Every Function
Before implementing any new function or method:
1. Write the unit test first — cover happy path, edge cases, and failure modes
2. Use the test's constraints to drive the function signature and behavior
3. Implement the function to pass those tests
4. Run tests to confirm, debug until clean

### Logging
Every non-trivial function must include structured logging:
- Use Python's `logging` module (not `print`)
- Log at entry/exit for pipeline stages (INFO)
- Log key intermediate values — chunk counts, embedding dimensions, retrieved doc counts (DEBUG)
- Log all recoverable errors with context (WARNING/ERROR)
- Logger names should follow the module path: `logging.getLogger(__name__)`

### Commands

```bash
# Install / sync environment (includes dev dependencies)
uv sync --dev

# Run all tests
uv run pytest

# Run a single test file
uv run pytest tests/unit/ingestion/test_fetcher.py

# Run a single test by name
uv run pytest -k "test_function_name"

# Lint
uv run ruff check src tests

# Type check
uv run mypy

# Ingest docs
uv run ingest --mode full
uv run ingest --mode incremental --source langchain

# Query
uv run query "How do I create a custom chain in LangChain?"
```

## Architecture

### Key Design Decisions
- **Ingestion**: git-diff-based incremental updates — track last ingested commit SHA per source, re-chunk and re-embed only changed files
- **Chunk metadata**: every chunk carries `source_library`, `source_file`, `commit_sha`, `section_header` — required for targeted deletion, filtering, and source attribution
- **Extensibility**: each doc source is a config-driven module; adding a library means adding a config entry, not rewriting code
- **Evaluation-driven**: no retrieval or generation changes without measuring impact against the golden QA test set

### Phases
1. Project scaffolding & pluggable ingestion layer
2. Structure-aware chunking & embedding with metadata
3. Retrieval & generation (semantic search → hybrid → reranking)
4. Evaluation framework (retrieval metrics: hit rate, MRR; generation metrics: faithfulness, relevance)
5. Iteration, experimentation, write-up

### Open Decisions (resolve before implementation)
- Vector store: LanceDB vs Chroma vs Qdrant vs Pinecone (leaning local-first)
- Embedding model: OpenAI `text-embedding-3-small` vs sentence-transformers vs both
- LLM for generation: Claude vs OpenAI vs Ollama vs flexible multi-provider
