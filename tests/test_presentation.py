from __future__ import annotations

from askmypolicy.models import AnswerClaim, GroundedAnswer, RetrievedChunk, SourceLocation
from askmypolicy.presentation import answer_to_context, format_location, prepare_answer


def test_local_citation_rendering_is_deterministic():
    source = RetrievedChunk(
        "S-1",
        "Policy excerpt",
        "hash",
        (
            SourceLocation("D-1", "policy.pdf", 3),
            SourceLocation("D-2", "policy-copy.pdf", 8),
        ),
        0.9,
    )
    answer = GroundedAnswer(
        status="answered",
        message="",
        claims=(AnswerClaim(text="A supported claim.", source_ids=["S-1", "S-1"]),),
        sources={"S-1": source},
    )
    rendered = prepare_answer(answer)
    assert rendered.claims[0].citations == (
        "policy.pdf, p. 3",
        "policy-copy.pdf, p. 8",
    )
    assert len(rendered.claims[0].evidence) == 2
    assert answer_to_context(answer) == "A supported claim."
    assert format_location("x.pdf", 1) == "x.pdf, p. 1"


def test_non_claim_answer_context_uses_safe_message():
    answer = GroundedAnswer(status="out_of_scope", message="Policy questions only.")
    assert prepare_answer(answer).claims == ()
    assert answer_to_context(answer) == "Policy questions only."
