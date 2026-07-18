"""Provider-neutral interface used by the RAG pipeline."""

from __future__ import annotations

from typing import Protocol

from .models import (
    AnswerClaim,
    AnswerPayload,
    CitationAudit,
    ConversationMessage,
    RetrievedChunk,
)


class Gateway(Protocol):
    def generate_answer(
        self,
        question: str,
        history: tuple[ConversationMessage, ...],
        evidence: tuple[RetrievedChunk, ...],
    ) -> AnswerPayload: ...

    def audit_citations(
        self, claims: tuple[AnswerClaim, ...], sources: dict[str, RetrievedChunk]
    ) -> CitationAudit: ...
