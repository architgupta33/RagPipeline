# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Working Style

- **Plan before code**: always propose the approach and confirm with the user before writing any code
- **One chunk at a time**: break work into small pieces, present one at a time, wait for confirmation before moving to the next
- **Keep responses short**: be concise — no long explanations unless the user asks for more detail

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

### Shared Utilities
All shared utilities (logging setup, config loading, shared dataclasses) live in `src/ragpipeline/utils/utils.py` — a single file, not separate modules. Import from there everywhere:
```python
from ragpipeline.utils.utils import configure_logging, load_pipeline_config, ChunkConfig
```
Do not create additional files under `utils/`. If a new shared utility is needed, add it to `utils.py`.

### Exception Handling
Every non-trivial function must include explicit exception handling:
- Catch specific exception types — never bare `except:`
- Re-raise with context: `raise SomeError("what failed and why") from original_exc`
- Log the error with full context before re-raising (WARNING or ERROR level)
- Distinguish recoverable errors (log + continue) from fatal ones (log + raise)
- Use custom exception types when the caller needs to distinguish error categories

### Debugging Discipline
When a test or implementation fails:
1. Add a targeted debug print or minimal inline script to isolate the exact variable/state that is wrong — do not guess and re-run
2. Read the output, identify the real root cause, then fix once
3. Do not loop through multiple speculative fixes — triangulate first, then act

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

### Non-Negotiable Requirements
- **Hybrid retrieval**: BM25 + vector search, with a cross-encoder re-ranker — not vanilla semantic search
- **Citation enforcement**: every answer must cite the source chunk(s) it was grounded in
- **CI-gated eval**: Ragas evaluation pipeline must run in CI and block merges on regression

### Open Decisions (resolve before implementation)
- Vector store: LanceDB vs Chroma vs Qdrant vs Pinecone (leaning local-first)
- Embedding model: OpenAI `text-embedding-3-small` vs sentence-transformers vs both
- LLM for generation: Claude vs OpenAI vs Ollama vs flexible multi-provider
