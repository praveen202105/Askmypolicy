from __future__ import annotations

import pytest

from askmypolicy.citation_validation import validate_claim_support
from askmypolicy.models import AnswerClaim, RetrievedChunk, SourceLocation


def source(text: str) -> RetrievedChunk:
    return RetrievedChunk(
        "S-1", text, "hash", (SourceLocation("D-1", "leave.pdf", 2),), 0.8
    )


def test_supported_claim_passes_without_an_external_request():
    audit = validate_claim_support(
        (AnswerClaim(text="Employees receive 20 days annual leave.", source_ids=["S-1"]),),
        {"S-1": source("Employees receive 20 days of annual leave each year.")},
    )
    assert audit.supported
    assert audit.unsupported_claim_indexes == []


@pytest.mark.parametrize(
    "claim",
    [
        AnswerClaim(text="Employees receive 30 days annual leave.", source_ids=["S-1"]),
        AnswerClaim(text="Dental insurance covers families.", source_ids=["S-1"]),
        AnswerClaim(text="Employees receive leave.", source_ids=["missing"]),
    ],
)
def test_numeric_lexical_or_source_hallucinations_fail_closed(claim):
    audit = validate_claim_support(
        (claim,), {"S-1": source("Employees receive 20 days of annual leave.")}
    )
    assert not audit.supported
    assert audit.unsupported_claim_indexes == [0]
