# TELEMETRY.md

Persistent knowledge base across Claude Code sessions. Read this before every session and before any architectural or design change. Append findings after any session that produces a non-obvious learning.

---

## Edge Cases

<!-- Format: [YYYY-MM-DD] Description of edge case and how it was handled -->

## Errors & Resolutions

<!-- Format: [YYYY-MM-DD] Error encountered → resolution and root cause -->

## Design Decisions

<!-- Format: [YYYY-MM-DD] Decision made → rationale → conditions under which to revisit -->

[2026-05-06] Stack chosen: Chroma (vector store) + sentence-transformers (embeddings) + Ollama (LLM) — fully local, zero cost, clone-and-run for anyone.

[2026-05-06] Retrieval strategy: implement hybrid retrieval (BM25 + vector search) with a cross-encoder re-ranker. Do not implement vanilla semantic search only.

[2026-05-06] Citation enforcement: answers must be grounded in retrieved evidence — every generated answer must include source citations traceable back to chunk metadata.

[2026-05-06] Evaluation: set up a CI-gated evaluation pipeline using Ragas. Eval must run in CI and gate merges — not just a local notebook exercise.

[2026-05-07] All shared utilities (logging, config loading, shared dataclasses) consolidated into a single `src/ragpipeline/utils/utils.py`. No separate utils modules — one file, imported everywhere. Keeps shared code discoverable and avoids import fragmentation.

[2026-05-06] Chunking strategy: split markdown on ## / ### headers first (structure-aware), then split oversized sections by token count. max_tokens_per_chunk=512, chunk_overlap_tokens=50. Parameters stored in configs/pipeline.yaml and read at runtime — no code change needed to tune them.

[2026-05-06] Pipeline parameters (chunk size, overlap, retrieval settings) are stored in configs/pipeline.yaml, not hardcoded. This file is the single source of truth for all tunable runtime parameters.

## Performance Observations

<!-- Format: [YYYY-MM-DD] What was measured, config used, result, comparison baseline -->

## Dependency & Environment Gotchas

<!-- Format: [YYYY-MM-DD] Package/version constraint and why it matters -->

[2026-05-06] `Path.match('**/*.md')` returns `False` for a single-segment path like `Path('guide.md')` in Python 3.11 — `**` requires at least one parent segment to match against. Fix: prepend a dummy root (`Path('x') / rel_path`) before calling `.match()`, so `**` has a directory to anchor to.

## Abandoned Approaches

<!-- Format: [YYYY-MM-DD] Approach tried → why abandoned → what replaced it -->
