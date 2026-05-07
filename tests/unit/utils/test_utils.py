import pytest
from pathlib import Path

from ragpipeline.utils.utils import (
    ChunkConfig,
    EmbeddingConfig,
    GenerationConfig,
    PipelineConfig,
    RetrievalConfig,
    load_pipeline_config,
)

VALID_PIPELINE_YAML = """\
chunking:
  max_tokens_per_chunk: 256
  chunk_overlap_tokens: 25

embedding:
  model: sentence-transformers/all-MiniLM-L6-v2

retrieval:
  bm25_weight: 0.4
  vector_weight: 0.6
  top_k: 5
  reranker_top_k: 2

generation:
  model: llama3
  temperature: 0.1
"""

PARTIAL_YAML = """\
chunking:
  max_tokens_per_chunk: 128
"""

INVALID_YAML = "key: [unclosed"

SCALAR_YAML = "just a string"


def _write(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "pipeline.yaml"
    p.write_text(content)
    return p


def test_load_valid_config(tmp_path):
    config = load_pipeline_config(_write(tmp_path, VALID_PIPELINE_YAML))
    assert isinstance(config, PipelineConfig)
    assert config.chunking.max_tokens == 256
    assert config.chunking.overlap_tokens == 25
    assert config.retrieval.top_k == 5
    assert config.generation.temperature == 0.1


def test_partial_yaml_uses_defaults(tmp_path):
    config = load_pipeline_config(_write(tmp_path, PARTIAL_YAML))
    assert config.chunking.max_tokens == 128
    assert config.chunking.overlap_tokens == 50  # default
    assert config.retrieval.top_k == 10           # default


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError, match="Pipeline config not found"):
        load_pipeline_config(tmp_path / "nonexistent.yaml")


def test_invalid_yaml_raises(tmp_path):
    with pytest.raises(ValueError, match="invalid YAML"):
        load_pipeline_config(_write(tmp_path, INVALID_YAML))


def test_non_mapping_yaml_raises(tmp_path):
    with pytest.raises(ValueError, match="must be a YAML mapping"):
        load_pipeline_config(_write(tmp_path, SCALAR_YAML))


def test_unreadable_file_raises(tmp_path, monkeypatch):
    p = _write(tmp_path, VALID_PIPELINE_YAML)

    def _bad_open(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr("builtins.open", _bad_open)
    with pytest.raises(OSError, match="Could not read pipeline config"):
        load_pipeline_config(p)


def test_default_chunk_config():
    c = ChunkConfig()
    assert c.max_tokens == 512
    assert c.overlap_tokens == 50


def test_default_pipeline_config():
    c = PipelineConfig()
    assert isinstance(c.chunking, ChunkConfig)
    assert isinstance(c.embedding, EmbeddingConfig)
    assert isinstance(c.retrieval, RetrievalConfig)
    assert isinstance(c.generation, GenerationConfig)
