"""Embedding module: encode Chunks into fixed-dimension float vectors."""

import logging
from dataclasses import dataclass

from ragpipeline.chunking.chunker import Chunk
from ragpipeline.utils.utils import EmbeddingConfig

logger = logging.getLogger(__name__)


@dataclass
class EmbeddedChunk:
    """A Chunk enriched with its embedding vector."""

    text: str
    source_library: str
    source_file: str
    commit_sha: str
    section_header: str
    vector: list[float]


def embed_chunks(
    chunks: list[Chunk],
    config: EmbeddingConfig,
) -> list[EmbeddedChunk]:
    """Encode a list of Chunks into EmbeddedChunks using a SentenceTransformer model.

    Args:
        chunks:  Non-empty list of Chunk objects to embed.
        config:  EmbeddingConfig specifying the model name.

    Returns:
        List of EmbeddedChunk objects in the same order as the input.

    Raises:
        ValueError: If chunks is empty, or if the model name cannot be resolved.
        RuntimeError: If the encoding step itself fails unexpectedly.
    """
    if not chunks:
        raise ValueError("embed_chunks received an empty chunks list — nothing to embed")

    logger.info(
        "Embedding %d chunk(s) with model '%s'",
        len(chunks),
        config.model,
    )

    # Load model — SentenceTransformer raises OSError / various exceptions for
    # unknown identifiers; we normalise these into a ValueError with context.
    try:
        from sentence_transformers import SentenceTransformer  # local import keeps
        #                                                        startup fast when
        #                                                        embedding not used

        model = SentenceTransformer(config.model)
    except Exception as exc:  # noqa: BLE001 — intentional broad catch to normalise
        logger.error(
            "Failed to load embedding model '%s': %s",
            config.model,
            exc,
        )
        raise ValueError(
            f"Could not load embedding model '{config.model}': {exc}"
        ) from exc

    texts = [chunk.text for chunk in chunks]

    logger.debug("Starting batch encode of %d texts", len(texts))

    try:
        embeddings = model.encode(texts, show_progress_bar=False)
    except Exception as exc:
        logger.error(
            "Encoding failed for model '%s' with %d chunks: %s",
            config.model,
            len(chunks),
            exc,
        )
        raise RuntimeError(
            f"Encoding failed for model '{config.model}': {exc}"
        ) from exc

    vector_dim = embeddings.shape[1] if embeddings.ndim == 2 else len(embeddings[0])
    logger.info(
        "Encoding complete — %d vector(s), dimension %d",
        len(embeddings),
        vector_dim,
    )
    logger.debug("Vector dimension: %d", vector_dim)

    results: list[EmbeddedChunk] = []
    for chunk, embedding in zip(chunks, embeddings):
        results.append(
            EmbeddedChunk(
                text=chunk.text,
                source_library=chunk.source_library,
                source_file=chunk.source_file,
                commit_sha=chunk.commit_sha,
                section_header=chunk.section_header,
                vector=embedding.tolist(),
            )
        )

    return results
