import logging
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import yaml

logger = logging.getLogger(__name__)


@dataclass
class SourceConfig:
    source_id: str
    git_repo_url: str
    docs_path: str
    file_globs: list[str]
    last_ingested_sha: str | None = None


def load_config(path: Path) -> SourceConfig:
    logger.debug("Loading source config from %s", path)

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    try:
        with open(path) as f:
            data = yaml.safe_load(f)
    except OSError as exc:
        logger.error("Failed to read config file %s: %s", path, exc)
        raise OSError(f"Could not read config file: {path}") from exc
    except yaml.YAMLError as exc:
        logger.error("Invalid YAML in config file %s: %s", path, exc)
        raise ValueError(f"Config file contains invalid YAML: {path}") from exc

    if "source_id" not in data:
        raise ValueError("source_id is required in config")

    parsed = urlparse(data.get("git_repo_url", ""))
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"git_repo_url is not a valid URL: {data.get('git_repo_url')}")

    if not data.get("file_globs"):
        raise ValueError("file_globs must be a non-empty list")

    config = SourceConfig(
        source_id=data["source_id"],
        git_repo_url=data["git_repo_url"],
        docs_path=data.get("docs_path", ""),
        file_globs=data["file_globs"],
        last_ingested_sha=data.get("last_ingested_sha"),
    )

    logger.info("Loaded config for source '%s'", config.source_id)
    return config
