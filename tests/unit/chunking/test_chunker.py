import pytest
from pathlib import Path

from ragpipeline.chunking.chunker import Chunk, chunk_file
from ragpipeline.utils.utils import ChunkConfig


SINGLE_SECTION = """\
# Introduction

This is a simple intro section with some text.
It has multiple lines but fits in one chunk easily.
"""

MULTI_SECTION = """\
# Guide

## Installation

Install the package using pip.

## Usage

Use it like this in your code.

## Configuration

Set the config values in your YAML file.
"""

EMPTY_FILE = ""


def _make_file(tmp_path: Path, content: str, name: str = "doc.md") -> Path:
    p = tmp_path / name
    p.write_text(content)
    return p


@pytest.fixture
def config() -> ChunkConfig:
    return ChunkConfig(max_tokens=512, overlap_tokens=50)


def test_single_section_produces_one_chunk(tmp_path, config):
    path = _make_file(tmp_path, SINGLE_SECTION)
    chunks = chunk_file(path, source_id="langchain", commit_sha="abc123", config=config)
    assert len(chunks) == 1
    assert "intro" in chunks[0].text.lower()


def test_multi_section_produces_one_chunk_per_section(tmp_path, config):
    path = _make_file(tmp_path, MULTI_SECTION)
    chunks = chunk_file(path, source_id="langchain", commit_sha="abc123", config=config)
    headers = [c.section_header for c in chunks]
    assert "Installation" in headers
    assert "Usage" in headers
    assert "Configuration" in headers


def test_chunk_metadata_is_correct(tmp_path, config):
    path = _make_file(tmp_path, SINGLE_SECTION)
    chunks = chunk_file(path, source_id="langchain", commit_sha="abc123", config=config)
    c = chunks[0]
    assert c.source_library == "langchain"
    assert c.commit_sha == "abc123"
    assert c.source_file == str(path)
    assert isinstance(c.section_header, str)


def test_oversized_section_is_split(tmp_path, config):
    # Generate a section long enough to exceed max_tokens=512
    long_text = "word " * 600
    content = f"## Big Section\n\n{long_text}\n"
    path = _make_file(tmp_path, content)
    chunks = chunk_file(path, source_id="langchain", commit_sha="abc123", config=config)
    assert len(chunks) > 1


def test_overlap_is_present_between_chunks(tmp_path):
    # Use a very small max_tokens to force splits with overlap
    small_config = ChunkConfig(max_tokens=20, overlap_tokens=5)
    long_text = "alpha beta gamma delta epsilon zeta eta theta iota kappa " * 10
    content = f"## Section\n\n{long_text}\n"
    path = _make_file(tmp_path, content)
    chunks = chunk_file(path, source_id="langchain", commit_sha="abc123", config=small_config)
    assert len(chunks) > 1
    # The end of chunk N should appear at the start of chunk N+1
    end_of_first = chunks[0].text.split()[-3:]
    start_of_second = chunks[1].text.split()[:10]
    assert any(word in start_of_second for word in end_of_first)


def test_empty_file_raises(tmp_path, config):
    path = _make_file(tmp_path, EMPTY_FILE)
    with pytest.raises(ValueError, match="empty"):
        chunk_file(path, source_id="langchain", commit_sha="abc123", config=config)


def test_unreadable_file_raises(tmp_path, config, monkeypatch):
    path = _make_file(tmp_path, SINGLE_SECTION)

    def _bad_open(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr("builtins.open", _bad_open)
    with pytest.raises(OSError, match="Could not read"):
        chunk_file(path, source_id="langchain", commit_sha="abc123", config=config)
