from __future__ import annotations

from dataclasses import replace

import pytest

from askmypolicy.chunking import CHUNK_LIMIT_MESSAGE, chunk_documents, split_text
from askmypolicy.errors import DocumentError
from askmypolicy.models import PageText, PolicyDocument


def document_with_pages(*texts: str) -> PolicyDocument:
    return PolicyDocument(
        document_id="D-1",
        filename="policy.pdf",
        content_hash="content-hash",
        pages=tuple(PageText(index, text) for index, text in enumerate(texts, start=1)),
    )


def test_split_text_empty_and_validation():
    assert split_text("  ", 10, 2) == ()
    with pytest.raises(ValueError):
        split_text("text", 0, 0)
    with pytest.raises(ValueError):
        split_text("text", 10, 10)


def test_split_text_uses_overlap_without_looping():
    parts = split_text("alpha beta gamma delta epsilon zeta eta theta", 20, 5)
    assert len(parts) >= 3
    assert parts[0].startswith("alpha")
    assert parts[-1].endswith("theta")
    assert len(set(parts)) == len(parts)


def test_chunks_never_cross_pages_and_are_stable(settings):
    small = replace(settings, chunk_size=12, chunk_overlap=2)
    document = document_with_pages("page one has words", "page two has words")
    first = chunk_documents((document,), small)
    second = chunk_documents((document,), small)
    assert first == second
    assert {chunk.locations[0].page_number for chunk in first} == {1, 2}
    assert all(chunk.source_id.startswith("S-") for chunk in first)


def test_chunk_limit_and_empty_document(settings):
    one_chunk = replace(settings, chunk_size=5, chunk_overlap=1, max_chunks=1)
    with pytest.raises(DocumentError) as caught:
        chunk_documents((document_with_pages("many many many words"),), one_chunk)
    assert caught.value.user_message == CHUNK_LIMIT_MESSAGE

    with pytest.raises(DocumentError) as caught:
        chunk_documents((document_with_pages(""),), settings)
    assert caught.value.code == "empty_pdf"
