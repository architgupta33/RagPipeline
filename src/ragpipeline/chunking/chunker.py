import logging
import re
from dataclasses import dataclass
from pathlib import Path

import tiktoken

from ragpipeline.utils.utils import ChunkConfig

logger = logging.getLogger(__name__)

_ENCODER = tiktoken.get_encoding("cl100k_base")
_HEADER_RE = re.compile(r"^#{1,3} .+", re.MULTILINE)


@dataclass
class Chunk:
    text: str
    source_library: str
    source_file: str
    commit_sha: str
    section_header: str


def chunk_file(
    path: Path,
    source_id: str,
    commit_sha: str,
    config: ChunkConfig,
) -> list[Chunk]:
    logger.debug("Chunking file %s", path)

    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as exc:
        logger.error("Could not read file %s: %s", path, exc)
        raise OSError(f"Could not read file for chunking: {path}") from exc

    if not text.strip():
        raise ValueError(f"File is empty, cannot chunk: {path}")

    sections = _split_into_sections(text)
    logger.debug("Split %s into %d section(s)", path, len(sections))

    chunks: list[Chunk] = []
    for header, body in sections:
        section_chunks = _split_by_tokens(
            body, header, config.max_tokens, config.overlap_tokens
        )
        for chunk_text in section_chunks:
            chunks.append(
                Chunk(
                    text=chunk_text,
                    source_library=source_id,
                    source_file=str(path),
                    commit_sha=commit_sha,
                    section_header=header,
                )
            )

    logger.info("Produced %d chunk(s) from %s", len(chunks), path)
    return chunks


def _split_into_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown text on # / ## / ### headers. Returns (header, body) pairs."""
    matches = list(_HEADER_RE.finditer(text))

    if not matches:
        return [("", text.strip())]

    sections: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        header = match.group(0).lstrip("#").strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((header, body))

    return sections if sections else [("", text.strip())]


def _split_by_tokens(
    text: str,
    header: str,
    max_tokens: int,
    overlap_tokens: int,
) -> list[str]:
    """Split text into token-bounded chunks with overlap."""
    tokens = _ENCODER.encode(text)

    if len(tokens) <= max_tokens:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        chunk_tokens = tokens[start:end]
        chunks.append(_ENCODER.decode(chunk_tokens))
        if end == len(tokens):
            break
        start = end - overlap_tokens

    return chunks
