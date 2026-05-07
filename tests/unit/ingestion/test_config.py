import pytest
from pathlib import Path
from ragpipeline.ingestion.config import SourceConfig, load_config


VALID_YAML = """
source_id: langchain
git_repo_url: https://github.com/langchain-ai/langchain
docs_path: docs
file_globs:
  - "**/*.md"
last_ingested_sha: null
"""

MISSING_FIELD_YAML = """
git_repo_url: https://github.com/langchain-ai/langchain
docs_path: docs
file_globs:
  - "**/*.md"
"""

INVALID_URL_YAML = """
source_id: langchain
git_repo_url: not-a-url
docs_path: docs
file_globs:
  - "**/*.md"
last_ingested_sha: null
"""

EMPTY_GLOBS_YAML = """
source_id: langchain
git_repo_url: https://github.com/langchain-ai/langchain
docs_path: docs
file_globs: []
last_ingested_sha: null
"""


@pytest.fixture
def yaml_file(tmp_path: Path):
    def _write(content: str) -> Path:
        p = tmp_path / "source.yaml"
        p.write_text(content)
        return p
    return _write


def test_load_valid_config(yaml_file):
    config = load_config(yaml_file(VALID_YAML))
    assert isinstance(config, SourceConfig)
    assert config.source_id == "langchain"
    assert config.docs_path == "docs"
    assert config.last_ingested_sha is None
    assert "**/*.md" in config.file_globs


def test_missing_required_field_raises(yaml_file):
    with pytest.raises(ValueError, match="source_id"):
        load_config(yaml_file(MISSING_FIELD_YAML))


def test_invalid_url_raises(yaml_file):
    with pytest.raises(ValueError, match="git_repo_url"):
        load_config(yaml_file(INVALID_URL_YAML))


def test_empty_globs_raises(yaml_file):
    with pytest.raises(ValueError, match="file_globs"):
        load_config(yaml_file(EMPTY_GLOBS_YAML))


def test_file_not_found_raises():
    with pytest.raises(FileNotFoundError):
        load_config(Path("/nonexistent/path.yaml"))


def test_invalid_yaml_raises(yaml_file):
    p = yaml_file("")
    p.write_bytes(b"key: [unclosed")
    with pytest.raises(ValueError, match="invalid YAML"):
        load_config(p)


def test_unreadable_file_raises(yaml_file, monkeypatch):
    p = yaml_file(VALID_YAML)

    def _bad_open(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr("builtins.open", _bad_open)
    with pytest.raises(OSError, match="Could not read config file"):
        load_config(p)
