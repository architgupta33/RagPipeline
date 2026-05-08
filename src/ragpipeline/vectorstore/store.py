"""VectorStore: thin wrapper around ChromaDB for chunk storage and retrieval.

Supports both in-memory (testing / ephemeral) and persistent (production) modes.
IDs are deterministic: sha256(source_file + section_header + chunk_index)[:16].
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import chromadb
from chromadb import Collection

if TYPE_CHECKING:
    # EmbeddedChunk will be importable from ragpipeline.embedding.embedder once
    # that module exists.  For now accept any object with the right attributes.
    from typing import Any
    EmbeddedChunkLike = Any

logger = logging.getLogger(__name__)


def _chunk_id(source_file: str, section_header: str, index: int) -> str:
    """Deterministic 16-char ID for a chunk."""
    raw = f"{source_file}{section_header}{index}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


class VectorStore:
    """Chroma-backed vector store for EmbeddedChunks.

    Parameters
    ----------
    persist_dir:
        If ``None``, an ephemeral in-memory client is used (ideal for tests).
        If a ``Path`` is provided, a ``PersistentClient`` is used and data
        survives process restarts.
    """

    def __init__(self, persist_dir: Path | None = None) -> None:
        logger.debug(
            "Initialising VectorStore (persist_dir=%s)",
            persist_dir if persist_dir is not None else "<in-memory>",
        )
        if persist_dir is None:
            self._client: chromadb.ClientAPI = chromadb.EphemeralClient()
        else:
            try:
                self._client = chromadb.PersistentClient(path=str(persist_dir))
            except Exception as exc:
                logger.error(
                    "Failed to create PersistentClient at %s: %s", persist_dir, exc
                )
                raise RuntimeError(
                    f"Could not open persistent vector store at {persist_dir}"
                ) from exc
        logger.info("VectorStore ready (persist_dir=%s)", persist_dir)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_or_create_collection(self, collection_name: str) -> Collection:
        """Return existing collection or create it if absent."""
        try:
            collection = self._client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.debug("Using collection '%s'", collection_name)
            return collection
        except Exception as exc:
            logger.error(
                "Failed to get/create collection '%s': %s", collection_name, exc
            )
            raise RuntimeError(
                f"Could not access collection '{collection_name}'"
            ) from exc

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_chunks(
        self,
        chunks: list[EmbeddedChunkLike],
        collection_name: str,
    ) -> None:
        """Upsert a list of EmbeddedChunks into *collection_name*.

        Parameters
        ----------
        chunks:
            Non-empty list of objects with attributes ``text``,
            ``source_library``, ``source_file``, ``commit_sha``,
            ``section_header``, and ``vector``.
        collection_name:
            Target Chroma collection.  Created automatically if absent.

        Raises
        ------
        ValueError
            If *chunks* is empty.
        """
        logger.debug(
            "add_chunks called: collection='%s', chunk_count=%d",
            collection_name,
            len(chunks),
        )

        if not chunks:
            raise ValueError("chunks list is empty — nothing to add to the vector store")

        collection = self._get_or_create_collection(collection_name)

        ids: list[str] = []
        embeddings: list[list[float]] = []
        documents: list[str] = []
        metadatas: list[dict] = []

        for index, chunk in enumerate(chunks):
            chunk_id = _chunk_id(chunk.source_file, chunk.section_header, index)
            ids.append(chunk_id)
            embeddings.append(list(chunk.vector))
            documents.append(chunk.text)
            metadatas.append(
                {
                    "source_library": chunk.source_library,
                    "source_file": chunk.source_file,
                    "commit_sha": chunk.commit_sha,
                    "section_header": chunk.section_header,
                }
            )
            logger.debug(
                "Prepared chunk id=%s source_file=%s section_header=%s",
                chunk_id,
                chunk.source_file,
                chunk.section_header,
            )

        try:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
        except Exception as exc:
            logger.error(
                "Failed to upsert %d chunk(s) into collection '%s': %s",
                len(chunks),
                collection_name,
                exc,
            )
            raise RuntimeError(
                f"Failed to upsert chunks into collection '{collection_name}'"
            ) from exc

        logger.info(
            "Added %d chunk(s) to collection '%s'", len(chunks), collection_name
        )

    def query(
        self,
        vector: list[float],
        collection_name: str,
        top_k: int = 10,
    ) -> list[dict]:
        """Retrieve the *top_k* closest chunks to *vector*.

        Parameters
        ----------
        vector:
            Query embedding (must match the dimension of stored embeddings).
        collection_name:
            Collection to search.
        top_k:
            Maximum number of results to return.  Capped at the number of
            stored chunks if fewer exist.

        Returns
        -------
        list[dict]
            Each dict contains: ``text``, ``source_library``, ``source_file``,
            ``commit_sha``, ``section_header``.
        """
        logger.debug(
            "query called: collection='%s', top_k=%d", collection_name, top_k
        )

        collection = self._get_or_create_collection(collection_name)

        # Chroma raises if n_results > number of items in the collection.
        n_stored = collection.count()
        effective_k = min(top_k, n_stored)

        if effective_k == 0:
            logger.debug("Collection '%s' is empty — returning []", collection_name)
            return []

        try:
            raw = collection.query(
                query_embeddings=[list(vector)],
                n_results=effective_k,
                include=["documents", "metadatas"],
            )
        except Exception as exc:
            logger.error(
                "Query failed on collection '%s': %s", collection_name, exc
            )
            raise RuntimeError(
                f"Vector query failed on collection '{collection_name}'"
            ) from exc

        results: list[dict] = []
        documents = raw.get("documents") or [[]]
        metadatas = raw.get("metadatas") or [[]]

        for doc, meta in zip(documents[0], metadatas[0]):
            results.append(
                {
                    "text": doc,
                    "source_library": meta.get("source_library", ""),
                    "source_file": meta.get("source_file", ""),
                    "commit_sha": meta.get("commit_sha", ""),
                    "section_header": meta.get("section_header", ""),
                }
            )

        logger.info(
            "query returned %d result(s) from collection '%s'",
            len(results),
            collection_name,
        )
        return results

    def delete_by_source_file(
        self,
        source_file: str,
        collection_name: str,
    ) -> None:
        """Delete all chunks whose ``source_file`` matches *source_file*.

        Parameters
        ----------
        source_file:
            Exact ``source_file`` value to match against stored metadata.
        collection_name:
            Collection to modify.

        Notes
        -----
        If no chunks match *source_file* the call is a no-op (no exception).
        """
        logger.debug(
            "delete_by_source_file called: source_file='%s', collection='%s'",
            source_file,
            collection_name,
        )

        collection = self._get_or_create_collection(collection_name)

        try:
            collection.delete(where={"source_file": source_file})
        except Exception as exc:
            logger.error(
                "Failed to delete chunks for source_file='%s' from collection '%s': %s",
                source_file,
                collection_name,
                exc,
            )
            raise RuntimeError(
                f"Failed to delete chunks for source_file='{source_file}' "
                f"from collection '{collection_name}'"
            ) from exc

        logger.info(
            "Deleted chunks with source_file='%s' from collection '%s'",
            source_file,
            collection_name,
        )
