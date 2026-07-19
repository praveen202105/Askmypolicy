"""Deterministic, fail-closed validation of model claims against cited text."""

from __future__ import annotations

import re

from .models import AnswerClaim, CitationAudit, RetrievedChunk
from .retrieval import normalized_terms


_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


def validate_claim_support(
    claims: tuple[AnswerClaim, ...], sources: dict[str, RetrievedChunk]
) -> CitationAudit:
    """Reject claims whose key words or numeric facts are absent from citations."""

    unsupported: list[int] = []
    for index, claim in enumerate(claims):
        cited = [sources.get(source_id) for source_id in claim.source_ids]
        if not cited or any(source is None for source in cited):
            unsupported.append(index)
            continue
        evidence = " ".join(source.text for source in cited if source is not None)
        claim_numbers = set(_NUMBER_RE.findall(claim.text.casefold()))
        evidence_numbers = set(_NUMBER_RE.findall(evidence.casefold()))
        if not claim_numbers.issubset(evidence_numbers):
            unsupported.append(index)
            continue

        claim_terms = set(normalized_terms(claim.text))
        evidence_terms = set(normalized_terms(evidence))
        matched = claim_terms.intersection(evidence_terms)
        if not claim_terms:
            unsupported.append(index)
            continue
        coverage = len(matched) / len(claim_terms)
        minimum_matches = 1 if len(claim_terms) == 1 else 2
        if len(matched) < minimum_matches or coverage < 0.45:
            unsupported.append(index)

    return CitationAudit(
        supported=not unsupported,
        unsupported_claim_indexes=unsupported,
        explanation=(
            "All claim terms and numeric facts are supported by cited excerpts."
            if not unsupported
            else "One or more claims are not sufficiently supported by cited excerpts."
        ),
    )
