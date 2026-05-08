# TELEMETRY.md

Persistent knowledge base across Claude Code sessions. Read this before every session and before any architectural or design change. Append findings after any session that produces a non-obvious learning.

---

## Edge Cases

<!-- Format: [YYYY-MM-DD] Description of edge case and how it was handled -->

## Errors & Resolutions

<!-- Format: [YYYY-MM-DD] Error encountered → resolution and root cause -->

## Design Decisions

<!-- Format: [YYYY-MM-DD] Decision made → rationale → alternatives considered → when to revisit -->

---

### Ingestion

[2026-05-06] **Incremental ingestion via git diff**
- Decision: track last ingested commit SHA per source; on each run diff against HEAD and re-chunk/re-embed only changed files.
- Rationale: LangChain docs change frequently. Full re-ingestion on every update is wasteful and slow at scale.
- Alternatives considered: polling file mtimes (unreliable across clones), webhook-based triggers (requires infra).
- Revisit if: moving to non-git doc sources (PDFs, web scraping) where SHA tracking doesn't apply.

[2026-05-06] **Git-based doc sourcing (not web scraping)**
- Decision: clone the upstream GitHub repo locally; read markdown files directly from disk.
- Rationale: git gives us diff, history, and reproducibility for free. Web scraping is fragile and rate-limited.
- Alternatives considered: scraping docs.langchain.com (brittle, no diffs), downloading release tarballs (no incremental support).
- Revisit if: a doc source has no public git repo.

---

### Chunking

[2026-05-06] **Structure-aware chunking (headers first, then token split)**
- Decision: split markdown on `#`/`##`/`###` headers first to preserve semantic sections; then apply a 512-token window with 50-token overlap only if a section is too long.
- Rationale: naive fixed-size chunking cuts mid-sentence and destroys section context. Header-aware splitting keeps related content together, improving retrieval precision.
- Alternatives considered: `RecursiveCharacterTextSplitter` (ignores structure), sentence-level splitting (too granular for retrieval), paragraph splitting (inconsistent in markdown).
- Revisit if: retrieval eval shows sections are too coarse (increase granularity) or too fine (merge small sections).

[2026-05-06] **512 tokens max, 50-token overlap**
- Decision: 512 tokens (~380 words) per chunk; 50-token overlap between splits of the same section.
- Rationale: 512 is a well-established default that fits most embedding models' context windows and keeps chunks focused. 50-token overlap (~10% of chunk size) prevents losing context at boundaries without excessive duplication.
- Alternatives considered: 256 tokens (too granular, fragments code blocks), 1024 tokens (too broad, dilutes relevance signal), no overlap (loses cross-boundary context).
- Revisit if: eval shows retrieval hit rate improves with different sizes — tune via pipeline.yaml without code changes.

[2026-05-06] **tiktoken (cl100k_base) for token counting**
- Decision: use OpenAI's `tiktoken` library with `cl100k_base` encoding for token counting.
- Rationale: fast, no model download required, deterministic, widely used as a standard token counter even outside OpenAI models.
- Alternatives considered: `transformers` tokenizer (requires model download, slower), character count (inaccurate — token ≠ character).
- Revisit if: switching to a model with a radically different tokenizer (e.g. Llama's SentencePiece) where token counts diverge significantly.

---

### Embedding

[2026-05-07] **`sentence-transformers/all-MiniLM-L6-v2` as embedding model**
- Decision: use `all-MiniLM-L6-v2` via the `sentence-transformers` library. Produces 384-dimensional vectors.
- Rationale: small (80MB), fast, runs on CPU, no API key, strong benchmark performance for semantic similarity. Clone-and-run friendly.
- Alternatives considered:
  - OpenAI `text-embedding-3-small`: higher quality but requires API key and costs money per token — breaks clone-and-run.
  - `all-mpnet-base-v2`: better quality but 4× slower and larger (420MB vs 80MB).
  - `bge-small-en-v1.5`: comparable quality, slightly faster — worth benchmarking in eval phase.
- Revisit if: retrieval eval shows hit rate below acceptable threshold — swap model in `configs/pipeline.yaml` without code changes.

[2026-05-07] **Batch encoding (not per-chunk)**
- Decision: pass all chunk texts to `model.encode()` in a single batch call.
- Rationale: sentence-transformers parallelises batch encoding efficiently. Per-chunk encoding would be ~10-50× slower.
- Alternatives considered: streaming per-chunk (necessary only for memory-constrained environments with huge batches).
- Revisit if: memory pressure on large ingestion runs — add a `batch_size` parameter to `EmbeddingConfig`.

---

### Vector Store

[2026-05-07] **Chroma as vector store**
- Decision: use ChromaDB with local persistence for production, in-memory for tests.
- Rationale: fully local, no API key, simple Python API, supports metadata filtering (needed for `delete_by_source_file`), active development.
- Alternatives considered:
  - Pinecone: managed, excellent performance, but requires API key and costs money — breaks clone-and-run.
  - Qdrant: production-grade, supports hybrid search natively, but heavier to set up locally (Docker or binary).
  - LanceDB: serverless/embedded, very fast, but less mature metadata filtering API at time of decision.
  - FAISS: fastest for pure vector search, but no metadata filtering and no persistence out of the box.
- Revisit if: scale demands distributed vector search, or if Qdrant's native hybrid search simplifies Phase 3 significantly.

[2026-05-07] **Deterministic chunk IDs via SHA256**
- Decision: each chunk's Chroma ID is `sha256(source_file + section_header + index)[:16]`.
- Rationale: deterministic IDs mean re-ingesting the same file produces the same IDs, so Chroma's `upsert` updates in place rather than creating duplicates. Critical for incremental ingestion correctness.
- Alternatives considered: random UUIDs (simpler but causes duplicates on re-ingest), content hash (changes on any text edit, but same file+section always produces same ID regardless of content — our approach is better for targeted updates).

---

### Retrieval (planned — Phase 3)

[2026-05-06] **Hybrid retrieval: BM25 + vector search with cross-encoder re-ranking**
- Decision: merge results from BM25 (keyword) and vector (semantic) search, then re-rank with a cross-encoder before passing top-k to the LLM.
- Rationale:
  - BM25 excels at exact matches (function names, version numbers, CLI flags).
  - Vector search excels at semantic matches (paraphrasing, conceptual questions).
  - Cross-encoder re-ranking scores each candidate against the full query — more accurate than bi-encoder similarity alone, at the cost of speed (applied only to top-k, not the full corpus).
- Alternatives considered: vanilla semantic search only (misses exact-match queries), BM25 only (misses semantic queries), reciprocal rank fusion without re-ranker (simpler but less precise).
- Revisit if: eval shows re-ranker adds latency without measurable MRR gain on the golden set.

---

### General

[2026-05-06] **Fully local stack (Chroma + sentence-transformers + Ollama)**
- Decision: every component runs locally with no API keys required.
- Rationale: clone-and-run for anyone, zero ongoing cost, no data leaves the machine, easier to iterate.
- Alternatives considered: OpenAI for embeddings + generation (better quality, but API-dependent and paid).
- Revisit if: quality benchmarks show local models are insufficient for the Q&A task.

[2026-05-06] **configs/pipeline.yaml as single source of truth for tunable parameters**
- Decision: all runtime-tunable parameters (chunk size, overlap, model names, retrieval weights) live in `configs/pipeline.yaml`. Dataclasses hold defaults as fallback only.
- Rationale: changing a parameter should not require a code change or redeployment. The YAML is the operator's interface.
- Alternatives considered: environment variables (harder to version-control and review), hardcoded constants (inflexible), per-module config files (fragmented).

## Performance Observations

<!-- Format: [YYYY-MM-DD] What was measured, config used, result, comparison baseline -->

## Dependency & Environment Gotchas

[2026-05-07] chromadb 1.5.9 — both `chromadb.Client()` and `chromadb.EphemeralClient()` share a global in-memory store across instances in the same process. Fix: give each test a unique collection name via a `uuid`-based fixture rather than fighting client isolation.

<!-- Format: [YYYY-MM-DD] Package/version constraint and why it matters -->

[2026-05-06] `Path.match('**/*.md')` returns `False` for a single-segment path like `Path('guide.md')` in Python 3.11 — `**` requires at least one parent segment to match against. Fix: prepend a dummy root (`Path('x') / rel_path`) before calling `.match()`, so `**` has a directory to anchor to.

## Abandoned Approaches

<!-- Format: [YYYY-MM-DD] Approach tried → why abandoned → what replaced it -->
