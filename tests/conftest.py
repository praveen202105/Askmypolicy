from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from askmypolicy.config import Settings
from askmypolicy.models import (
    AnswerClaim,
    AnswerPayload,
    Chunk,
    CitationAudit,
    IndexedCorpus,
    PolicyDocument,
    SourceLocation,
    UploadedDocument,
)


class FakePage:
    def __init__(self, text: str | None = "Policy text", *, error: bool = False):
        self.text = text
        self.error = error

    def extract_text(self) -> str | None:
        if self.error:
            raise RuntimeError("page extraction failed")
        return self.text


class FakeReader:
    def __init__(self, pages=(), *, encrypted: bool = False):
        self.pages = list(pages)
        self.is_encrypted = encrypted


def reader_factory(pages=(), *, encrypted: bool = False, error: Exception | None = None):
    def factory(*_args, **_kwargs):
        if error:
            raise error
        return FakeReader(pages, encrypted=encrypted)

    return factory


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def upload() -> UploadedDocument:
    return UploadedDocument(
        filename="policy.pdf", mime_type="application/pdf", data=b"%PDF-1.7 fake"
    )


def make_chunk(
    source_id: str = "S-1",
    text: str = "Employees receive twenty days of annual leave.",
    *,
    filename: str = "leave.pdf",
    page: int = 2,
    text_hash: str | None = None,
) -> Chunk:
    return Chunk(
        source_id=source_id,
        text=text,
        text_hash=text_hash or f"hash-{source_id}",
        locations=(SourceLocation("D-1", filename, page),),
    )


def make_corpus(*chunks: Chunk) -> IndexedCorpus:
    document = PolicyDocument("D-1", "leave.pdf", "hash", pages=())
    return IndexedCorpus("signature", (document,), tuple(chunks or (make_chunk(),)))


class FakeGateway:
    def __init__(
        self,
        *,
        answer: AnswerPayload | None = None,
        audit: CitationAudit | None = None,
        answer_error: Exception | None = None,
        audit_error: Exception | None = None,
    ):
        self.answer = answer or AnswerPayload(
            status="answered",
            claims=[AnswerClaim(text="Employees receive twenty days of annual leave.", source_ids=["S-1"])],
        )
        self.audit = audit or CitationAudit(supported=True)
        self.answer_error = answer_error
        self.audit_error = audit_error
        self.answer_calls: list[tuple[object, ...]] = []
        self.audit_calls: list[tuple[object, ...]] = []

    def generate_answer(self, question, history, evidence):
        self.answer_calls.append((question, history, evidence))
        if self.answer_error:
            raise self.answer_error
        return self.answer

    def audit_citations(self, claims, sources):
        self.audit_calls.append((claims, sources))
        if self.audit_error:
            raise self.audit_error
        return self.audit


@pytest.fixture
def fake_gateway() -> FakeGateway:
    return FakeGateway()
