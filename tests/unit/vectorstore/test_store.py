"""Unit tests for VectorStore (Chroma-backed).

Uses an in-memory Chroma client so no disk I/O is required.
EmbeddedChunk is stubbed here; the real one lives in
ragpipeline.embedding.embedder once that module exists.
"""
import logging
import uuid
from dataclasses import dataclass

import pytest

from ragpipeline.vectorstore.store import VectorStore


# ---------------------------------------------------------------------------
# Stub for EmbeddedChunk (parallel agent will supply the real one)
# ---------------------------------------------------------------------------

@dataclass
class EmbeddedChunk:
    text: str
    source_library: str
    source_file: str
    commit_sha: str
    section_header: str
    vector: list[float]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VECTOR_DIM = 8  # small dimension keeps tests fast


def _make_chunk(
    text: str = "some text",
    source_library: str = "langchain",
    source_file: str = "docs/intro.md",
    commit_sha: str = "abc123",
    section_header: str = "Introduction",
    vector: list[float] | None = None,
) -> EmbeddedChunk:
    if vector is None:
        vector = [0.1] * VECTOR_DIM
    return EmbeddedChunk(
        text=text,
        source_library=source_library,
        source_file=source_file,
        commit_sha=commit_sha,
        section_header=section_header,
        vector=vector,
    )


def _make_query_vector(value: float = 0.1) -> list[float]:
    return [value] * VECTOR_DIM


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def store() -> VectorStore:
    """In-memory VectorStore — no disk writes."""
    return VectorStore(persist_dir=None)


@pytest.fixture
def collection() -> str:
    """Unique collection name per test — prevents cross-test state bleed in Chroma."""
    return f"test-{uuid.uuid4().hex[:8]}"


# ---------------------------------------------------------------------------
# Tests: add_chunks
# ---------------------------------------------------------------------------

def test_add_chunks_stores_without_error(store: VectorStore, collection: str) -> None:
    chunks = [_make_chunk(text=f"chunk {i}") for i in range(3)]
    store.add_chunks(chunks, collection)


def test_add_chunks_to_nonexistent_collection_creates_it(store: VectorStore, collection: str) -> None:
    chunks = [_make_chunk()]
    store.add_chunks(chunks, collection)
    results = store.query(_make_query_vector(), collection, top_k=1)
    assert len(results) == 1


def test_add_chunks_empty_list_raises_value_error(store: VectorStore, collection: str) -> None:
    with pytest.raises(ValueError, match="empty"):
        store.add_chunks([], collection)


# ---------------------------------------------------------------------------
# Tests: query
# ---------------------------------------------------------------------------

def test_query_returns_correct_number_of_results(store: VectorStore, collection: str) -> None:
    chunks = [_make_chunk(text=f"doc {i}", vector=[float(i) / 10] * VECTOR_DIM) for i in range(5)]
    store.add_chunks(chunks, collection)
    results = store.query(_make_query_vector(), collection, top_k=3)
    assert len(results) == 3


def test_query_top_k_larger_than_stored_returns_all(store: VectorStore, collection: str) -> None:
    chunks = [_make_chunk(text=f"doc {i}") for i in range(2)]
    store.add_chunks(chunks, collection)
    results = store.query(_make_query_vector(), collection, top_k=10)
    assert len(results) == 2


def test_query_result_contains_required_keys(store: VectorStore, collection: str) -> None:
    chunk = _make_chunk(
        text="Hello world",
        source_library="langchain",
        source_file="docs/intro.md",
        commit_sha="deadbeef",
        section_header="Intro",
    )
    store.add_chunks([chunk], collection)
    results = store.query(_make_query_vector(), collection, top_k=1)
    assert len(results) == 1
    result = results[0]
    assert result["text"] == "Hello world"
    assert result["source_library"] == "langchain"
    assert result["source_file"] == "docs/intro.md"
    assert result["commit_sha"] == "deadbeef"
    assert result["section_header"] == "Intro"


def test_query_default_top_k(store: VectorStore, collection: str) -> None:
    chunks = [_make_chunk(text=f"doc {i}") for i in range(15)]
    store.add_chunks(chunks, collection)
    results = store.query(_make_query_vector(), collection)
    assert len(results) == 10


# ---------------------------------------------------------------------------
# Tests: delete_by_source_file
# ---------------------------------------------------------------------------

def test_delete_by_source_file_removes_only_that_file(store: VectorStore, collection: str) -> None:
    keep_chunks = [
        _make_chunk(text=f"keep {i}", source_file="docs/keep.md") for i in range(3)
    ]
    delete_chunks = [
        _make_chunk(text=f"delete {i}", source_file="docs/delete.md") for i in range(2)
    ]
    store.add_chunks(keep_chunks + delete_chunks, collection)
    store.delete_by_source_file("docs/delete.md", collection)
    results = store.query(_make_query_vector(), collection, top_k=10)
    source_files = {r["source_file"] for r in results}
    assert "docs/delete.md" not in source_files
    assert "docs/keep.md" in source_files


def test_delete_by_source_file_nonexistent_file_does_not_raise(store: VectorStore, collection: str) -> None:
    chunks = [_make_chunk()]
    store.add_chunks(chunks, collection)
    store.delete_by_source_file("docs/ghost.md", collection)


def test_delete_by_source_file_removes_all_chunks_for_that_file(store: VectorStore, collection: str) -> None:
    chunks = [
        _make_chunk(text=f"chunk {i}", source_file="docs/target.md", section_header=f"Sec{i}")
        for i in range(4)
    ]
    store.add_chunks(chunks, collection)
    store.delete_by_source_file("docs/target.md", collection)
    results = store.query(_make_query_vector(), collection, top_k=10)
    for r in results:
        assert r["source_file"] != "docs/target.md"


# ---------------------------------------------------------------------------
# Tests: logging (smoke check)
# ---------------------------------------------------------------------------

def test_add_chunks_emits_log_messages(store: VectorStore, collection: str, caplog) -> None:
    chunks = [_make_chunk()]
    with caplog.at_level(logging.DEBUG, logger="ragpipeline.vectorstore.store"):
        store.add_chunks(chunks, collection)
    assert any("add" in msg.lower() or "chunk" in msg.lower() for msg in caplog.messages)
