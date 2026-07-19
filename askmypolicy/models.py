"""Domain records and structured model-output schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


AnswerStatus = Literal[
    "answered",
    "clarification_needed",
    "conflicting_evidence",
    "insufficient_evidence",
    "out_of_scope",
    "legal_advice_refused",
]


@dataclass(frozen=True, slots=True)
class UploadedDocument:
    filename: str
    mime_type: str
    data: bytes


@dataclass(frozen=True, slots=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True, slots=True)
class PolicyDocument:
    document_id: str
    filename: str
    content_hash: str
    pages: tuple[PageText, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, order=True)
class SourceLocation:
    document_id: str
    filename: str
    page_number: int


@dataclass(frozen=True, slots=True)
class Chunk:
    source_id: str
    text: str
    text_hash: str
    locations: tuple[SourceLocation, ...]


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    source_id: str
    text: str
    text_hash: str
    locations: tuple[SourceLocation, ...]
    score: float


@dataclass(frozen=True, slots=True)
class IndexedCorpus:
    signature: str
    documents: tuple[PolicyDocument, ...]
    chunks: tuple[Chunk, ...]


@dataclass(frozen=True, slots=True)
class IndexingResult:
    corpus: IndexedCorpus
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ConversationMessage:
    role: Literal["user", "assistant"]
    content: str


class AnswerClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=4_000)
    source_ids: list[str] = Field(default_factory=list, max_length=12)


class AnswerPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: AnswerStatus
    message: str = Field(default="", max_length=2_000)
    claims: list[AnswerClaim] = Field(default_factory=list, max_length=12)


class CitationAudit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    supported: bool
    unsupported_claim_indexes: list[int] = Field(default_factory=list, max_length=12)
    explanation: str = Field(default="", max_length=2_000)


@dataclass(frozen=True, slots=True)
class GroundedAnswer:
    status: AnswerStatus
    message: str
    claims: tuple[AnswerClaim, ...] = ()
    sources: dict[str, RetrievedChunk] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EvidenceExcerpt:
    label: str
    text: str


@dataclass(frozen=True, slots=True)
class RenderedClaim:
    text: str
    citations: tuple[str, ...]
    evidence: tuple[EvidenceExcerpt, ...]


@dataclass(frozen=True, slots=True)
class RenderedAnswer:
    status: AnswerStatus
    message: str
    claims: tuple[RenderedClaim, ...]
