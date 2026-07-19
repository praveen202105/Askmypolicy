"""Deterministic, page-aware policy text chunking."""

from __future__ import annotations

import hashlib

from .config import Settings
from .errors import DocumentError
from .models import Chunk, PolicyDocument, SourceLocation


CHUNK_LIMIT_MESSAGE = "The policy corpus produced too many text chunks for this MVP."


def _text_hash(text: str) -> str:
    canonical = " ".join(text.casefold().split())
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def split_text(text: str, size: int, overlap: int) -> tuple[str, ...]:
    """Split on nearby whitespace with deterministic overlap."""

    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap smaller than size.")
    text = text.strip()
    if not text:
        return ()

    parts: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        desired_end = min(start + size, length)
        end = desired_end
        if desired_end < length:
            boundary = max(
                text.rfind("\n", start + size // 2, desired_end),
                text.rfind(" ", start + size // 2, desired_end),
            )
            if boundary > start:
                end = boundary
        part = text[start:end].strip()
        if part:
            parts.append(part)
        if end >= length:
            break
        next_start = max(0, end - overlap)
        if next_start <= start:
            next_start = end
        start = next_start
    return tuple(parts)


def chunk_documents(
    documents: tuple[PolicyDocument, ...], settings: Settings
) -> tuple[Chunk, ...]:
    chunks: list[Chunk] = []
    for document in documents:
        for page in document.pages:
            page_parts = split_text(page.text, settings.chunk_size, settings.chunk_overlap)
            for chunk_index, text in enumerate(page_parts, start=1):
                text_hash = _text_hash(text)
                stable = (
                    f"{document.content_hash}:{page.page_number}:{chunk_index}:{text_hash}"
                )
                source_id = f"S-{hashlib.sha256(stable.encode()).hexdigest()[:16]}"
                chunks.append(
                    Chunk(
                        source_id=source_id,
                        text=text,
                        text_hash=text_hash,
                        locations=(
                            SourceLocation(
                                document_id=document.document_id,
                                filename=document.filename,
                                page_number=page.page_number,
                            ),
                        ),
                    )
                )
                if len(chunks) > settings.max_chunks:
                    raise DocumentError("too_many_chunks", CHUNK_LIMIT_MESSAGE)
    if not chunks:
        raise DocumentError(
            "empty_pdf", "This PDF does not contain readable policy text."
        )
    return tuple(chunks)
