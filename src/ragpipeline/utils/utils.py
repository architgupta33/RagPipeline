import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        stream=sys.stdout,
    )


# ---------------------------------------------------------------------------
# Pipeline config dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ChunkConfig:
    max_tokens: int = 512
    overlap_tokens: int = 50


@dataclass
class EmbeddingConfig:
    model: str = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass
class RetrievalConfig:
    bm25_weight: float = 0.5
    vector_weight: float = 0.5
    top_k: int = 10
    reranker_top_k: int = 3


@dataclass
class GenerationConfig:
    model: str = "llama3"
    temperature: float = 0.0


@dataclass
class PipelineConfig:
    chunking: ChunkConfig = field(default_factory=ChunkConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def load_pipeline_config(path: Path) -> PipelineConfig:
    logger.debug("Loading pipeline config from %s", path)

    if not path.exists():
        raise FileNotFoundError(f"Pipeline config not found: {path}")

    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except OSError as exc:
        logger.error("Could not read pipeline config %s: %s", path, exc)
        raise OSError(f"Could not read pipeline config: {path}") from exc
    except yaml.YAMLError as exc:
        logger.error("Invalid YAML in pipeline config %s: %s", path, exc)
        raise ValueError(f"Pipeline config contains invalid YAML: {path}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Pipeline config must be a YAML mapping: {path}")

    chunking_data = data.get("chunking", {})
    embedding_data = data.get("embedding", {})
    retrieval_data = data.get("retrieval", {})
    generation_data = data.get("generation", {})

    config = PipelineConfig(
        chunking=ChunkConfig(
            max_tokens=chunking_data.get("max_tokens_per_chunk", 512),
            overlap_tokens=chunking_data.get("chunk_overlap_tokens", 50),
        ),
        embedding=EmbeddingConfig(
            model=embedding_data.get("model", "sentence-transformers/all-MiniLM-L6-v2"),
        ),
        retrieval=RetrievalConfig(
            bm25_weight=retrieval_data.get("bm25_weight", 0.5),
            vector_weight=retrieval_data.get("vector_weight", 0.5),
            top_k=retrieval_data.get("top_k", 10),
            reranker_top_k=retrieval_data.get("reranker_top_k", 3),
        ),
        generation=GenerationConfig(
            model=generation_data.get("model", "llama3"),
            temperature=generation_data.get("temperature", 0.0),
        ),
    )

    logger.info("Pipeline config loaded from %s", path)
    return config
