# RagPipeline

# RAG Pipeline Project Brief

## Goal
Build a production-ready, portfolio-grade RAG pipeline for technical documentation Q&A. Host on GitHub and share findings on LinkedIn.

## User Context
- Data Scientist proficient in Python
- Prefers incremental development with bite-sized steps
- Wants technical depth, not hand-wavy explanations

---

## Key Decisions Made

### Use Case: Technical Documentation Q&A
**Why this use case over others (finance, medical, legal, academic papers)?**
RAG adds the most value over a base LLM when the data is:
- Frequently updated (LLMs fall behind)
- Highly specific (exact parameters, thresholds, syntax)
- Not well-represented in training data (niche or recent content)

Technical docs for fast-moving libraries hit all three. A base LLM frequently hallucinates outdated patterns for libraries that change quarterly.

### Target Library: LangChain / LangGraph (starting point)
- Docs change constantly, huge community
- Architecture must be **extensible** so more libraries/topics can be added later via config

### Data Freshness Strategy
Primary: **Git-based diff ingestion**
- LangChain/LangGraph docs live as markdown in GitHub repos
- Track last ingested commit SHA per source
- On update: `git diff --name-only <last_sha> HEAD` → re-chunk and re-embed only changed files
- Delete old chunks for changed files before inserting new ones (requires `source_file` metadata on every chunk)

Fallback: **Full re-ingestion** as a CLI command

CLI interface:
- `python ingest.py --mode full` — rebuild everything
- `python ingest.py --mode incremental` — diff-based update

Production note: in a real system this would be webhook/CI-driven on merge to main.

---

## Architectural Decisions Still Open
The following need to be decided before implementation:

1. **Vector store**: LanceDB (local/serverless) vs Chroma (local/popular) vs Qdrant (local or hosted, production-grade) vs Pinecone (managed, needs API key). Recommendation leans local-first so anyone can clone and run.

2. **Embedding model**: OpenAI (text-embedding-3-small) vs open-source (sentence-transformers) vs both for comparison in eval phase.

3. **LLM for generation**: Claude vs OpenAI vs open-source (Ollama) vs flexible multi-provider config.

---

## Proposed Phases

### Phase 1 — Project scaffolding & data ingestion
- Repo structure with pluggable ingestion layer
- Each doc source is a config-driven module (git repo URL, file globs, parser settings)
- Common document schema across all sources

### Phase 2 — Chunking & embedding pipeline
- Structure-aware chunking (respects headers, code blocks, markdown hierarchy)
- Embed chunks with source metadata (library, file path, section, version/commit SHA)
- Vector store with source-aware filtering

### Phase 3 — Retrieval & generation
- Start with vanilla semantic search
- Wire to LLM with grounded answer generation + source citations
- Iterate: hybrid search, reranking, query expansion

### Phase 4 — Evaluation framework
- Golden QA test set (question → expected answer + source doc)
- Retrieval metrics: hit rate, MRR
- Generation metrics: faithfulness, relevance
- Quantify improvements across iterations

### Phase 5 — Iteration & write-up
- Experiment with advanced retrieval strategies
- Document findings with metrics
- Package for GitHub README and LinkedIn posts

---

## Centralized Telemetry / Project Memory File

Maintain a `TELEMETRY.md` file at the project root. This serves as a persistent knowledge base across Claude Code sessions so context is never lost.

### What goes in it:
- **Edge cases encountered**: e.g., "LangChain docs have nested markdown headers that break naive header-based chunking — use regex pattern X instead"
- **Errors and resolutions**: e.g., "ChromaDB silently drops metadata fields longer than 512 chars — truncate before insert"
- **Design decisions and rationale**: e.g., "Chose RecursiveCharacterTextSplitter over MarkdownHeaderTextSplitter because X — revisit if Y changes"
- **Performance observations**: e.g., "chunk size 512 with 50-token overlap gave best retrieval hit rate on golden set (0.82 vs 0.74 for 1024)"
- **Dependency/environment gotchas**: e.g., "LanceDB requires pyarrow >= 12.0, conflicts with pandas 1.x"
- **Abandoned approaches and why**: e.g., "Tried sentence-window retrieval — added latency with no measurable gain on our test set"

### Rules for maintaining it:
1. **Append-only during development** — never delete entries, only mark them as superseded if a better approach is found
2. **Timestamped entries** — each entry gets a date so you can track evolution
3. **Categorized** — use headers like `## Edge Cases`, `## Errors`, `## Design Decisions`, `## Performance`, `## Abandoned Approaches`
4. **Referenced before every major task** — Claude Code should read this file at the start of each session and before making architectural changes
5. **Updated after every meaningful finding** — if a session produces a learning, it goes in before the session ends

### Claude Code instruction:
At the start of every session, read `TELEMETRY.md` in the project root. Before making any design or implementation change, check if prior learnings in that file are relevant. After completing any task that produced a non-obvious finding, append it to the appropriate section with today's date.

---

## Design Principles
- **Extensibility**: adding a new library = adding a config entry, not rewriting code
- **Incremental ingestion**: git-diff-based updates, not full rebuilds
- **Chunk metadata**: every chunk carries `source_library`, `source_file`, `commit_sha`, `section_header` — enables targeted deletion, filtering, and attribution
- **Eval-driven iteration**: no retrieval/generation changes without measuring impact