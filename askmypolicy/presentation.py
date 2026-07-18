"""Convert trusted answer metadata to render-ready citations and excerpts."""

from __future__ import annotations

from .models import (
    EvidenceExcerpt,
    GroundedAnswer,
    RenderedAnswer,
    RenderedClaim,
)


def format_location(filename: str, page_number: int) -> str:
    return f"{filename}, p. {page_number}"


def prepare_answer(answer: GroundedAnswer) -> RenderedAnswer:
    claims: list[RenderedClaim] = []
    for claim in answer.claims:
        citations: list[str] = []
        evidence: list[EvidenceExcerpt] = []
        for source_id in claim.source_ids:
            source = answer.sources[source_id]
            labels = tuple(
                format_location(location.filename, location.page_number)
                for location in source.locations
            )
            citations.extend(labels)
            evidence.append(EvidenceExcerpt(label="; ".join(labels), text=source.text))
        claims.append(
            RenderedClaim(
                text=claim.text,
                citations=tuple(dict.fromkeys(citations)),
                evidence=tuple(evidence),
            )
        )
    return RenderedAnswer(
        status=answer.status,
        message=answer.message,
        claims=tuple(claims),
    )


def answer_to_context(answer: GroundedAnswer) -> str:
    """Create bounded plain chat context without treating citations as instructions."""

    parts = [answer.message] if answer.message else []
    parts.extend(claim.text for claim in answer.claims)
    return " ".join(parts).strip()
