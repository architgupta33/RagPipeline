"""Unit tests for the embedding module."""

import pytest

from ragpipeline.chunking.chunker import Chunk
from ragpipeline.embedding.embedder import EmbeddedChunk, embed_chunks
from ragpipeline.utils.utils import EmbeddingConfig

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_DEFAULT_CONFIG = EmbeddingConfig(model="sentence-transformers/all-MiniLM-L6-v2")
_EXPECTED_DIM = 384  # all-MiniLM-L6-v2 produces 384-dimensional vectors


def _make_chunk(text: str = "Hello world", idx: int = 0) -> Chunk:
    return Chunk(
        text=text,
        source_library="langchain",
        source_file=f"docs/page{idx}.md",
        commit_sha="abc123",
        section_header=f"Section {idx}",
    )


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


def test_embed_chunks_returns_correct_count():
    """embed_chunks returns one EmbeddedChunk per input Chunk."""
    chunks = [_make_chunk("Text one", 0), _make_chunk("Text two", 1)]
    results = embed_chunks(chunks, _DEFAULT_CONFIG)
    assert len(results) == len(chunks)


def test_embed_chunks_returns_embedded_chunk_instances():
    """Each result is an EmbeddedChunk instance."""
    chunks = [_make_chunk()]
    results = embed_chunks(chunks, _DEFAULT_CONFIG)
    assert all(isinstance(r, EmbeddedChunk) for r in results)


def test_embed_chunks_vector_is_list_of_floats():
    """Each EmbeddedChunk.vector is a list of floats."""
    chunks = [_make_chunk("Sample sentence for embedding.")]
    results = embed_chunks(chunks, _DEFAULT_CONFIG)
    vec = results[0].vector
    assert isinstance(vec, list)
    assert all(isinstance(v, float) for v in vec)


def test_embed_chunks_vector_dimension():
    """Vectors have the expected 384 dimensions for all-MiniLM-L6-v2."""
    chunks = [_make_chunk("Dimension test.")]
    results = embed_chunks(chunks, _DEFAULT_CONFIG)
    assert len(results[0].vector) == _EXPECTED_DIM


def test_embed_chunks_preserves_metadata():
    """EmbeddedChunk carries all original Chunk metadata fields unchanged."""
    original = _make_chunk("Metadata check.", idx=7)
    results = embed_chunks([original], _DEFAULT_CONFIG)
    result = results[0]

    assert result.text == original.text
    assert result.source_library == original.source_library
    assert result.source_file == original.source_file
    assert result.commit_sha == original.commit_sha
    assert result.section_header == original.section_header


def test_embed_chunks_batch_all_same_dimension():
    """All vectors in a batch share the same dimension."""
    chunks = [_make_chunk(f"Sentence number {i}", i) for i in range(5)]
    results = embed_chunks(chunks, _DEFAULT_CONFIG)
    dims = {len(r.vector) for r in results}
    assert len(dims) == 1, f"Expected one unique dimension, got: {dims}"
    assert dims.pop() == _EXPECTED_DIM


def test_embed_chunks_single_chunk():
    """A single-element list works correctly."""
    chunks = [_make_chunk("Single chunk input.")]
    results = embed_chunks(chunks, _DEFAULT_CONFIG)
    assert len(results) == 1
    assert len(results[0].vector) == _EXPECTED_DIM


# ---------------------------------------------------------------------------
# Edge-case / error tests
# ---------------------------------------------------------------------------


def test_embed_chunks_empty_list_raises_value_error():
    """Passing an empty list raises ValueError."""
    with pytest.raises(ValueError, match="empty"):
        embed_chunks([], _DEFAULT_CONFIG)


def test_embed_chunks_invalid_model_raises_value_error():
    """An unresolvable model name raises ValueError with a clear message."""
    bad_config = EmbeddingConfig(model="not-a-real-model/does-not-exist-xyz")
    chunks = [_make_chunk("Should fail.")]
    with pytest.raises(ValueError, match="model"):
        embed_chunks(chunks, bad_config)
