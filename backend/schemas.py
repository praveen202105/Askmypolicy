from __future__ import annotations

from pydantic import BaseModel, Field

from askmypolicy.models import AnswerStatus


class DocumentsIndexResponse(BaseModel):
    signature: str
    document_count: int
    chunk_count: int
    warnings: list[str] = []
    notices: list[str] = []
    suggested_questions: list[str] = []


class CorpusStatusResponse(BaseModel):
    has_corpus: bool
    signature: str | None = None
    document_count: int | None = None
    chunk_count: int | None = None
    suggested_questions: list[str] = []


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2_000)


class EvidenceExcerptSchema(BaseModel):
    label: str
    text: str


class RenderedClaimSchema(BaseModel):
    text: str
    citations: list[str]
    evidence: list[EvidenceExcerptSchema]


class ChatResponse(BaseModel):
    status: AnswerStatus
    message: str
    claims: list[RenderedClaimSchema] = []


class ClearChatResponse(BaseModel):
    ok: bool
    notice: str


class HealthResponse(BaseModel):
    ok: bool
    ollama_configured: bool


class ErrorDetail(BaseModel):
    error_code: str
    message: str
    retryable: bool = False
