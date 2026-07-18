from __future__ import annotations

from askmypolicy.retrieval import (
    normalized_terms,
    retrieve_chunks_by_text,
)

from conftest import make_chunk


def test_local_terms_normalize_leave_synonyms_and_unicode():
    assert normalized_terms("VACATIONS and PTO") == ("leave", "leave")
    assert "छुट्टी" in normalized_terms("कर्मचारी छुट्टी नीति")


def test_local_retrieval_ranks_policy_text_without_embeddings():
    chunks = (
        make_chunk("S-leave", text="Annual leave is twenty working days."),
        make_chunk("S-travel", text="Travel expenses require receipts."),
    )
    results = retrieve_chunks_by_text(
        chunks, "How much vacation do I receive?", top_k=2, min_relevance=0.10
    )
    assert [item.source_id for item in results] == ["S-leave"]
    assert results[0].score >= 0.10


def test_local_retrieval_fails_closed_and_consolidates_duplicates():
    duplicate_a = make_chunk(
        "S-1", text="Remote work is allowed.", filename="a.pdf", text_hash="same"
    )
    duplicate_b = make_chunk(
        "S-2", text="Remote work is allowed.", filename="b.pdf", text_hash="same"
    )
    results = retrieve_chunks_by_text(
        (duplicate_a, duplicate_b), "Is WFH allowed?", top_k=2, min_relevance=0.10
    )
    assert len(results) == 1
    assert {item.filename for item in results[0].locations} == {"a.pdf", "b.pdf"}
    assert retrieve_chunks_by_text(
        (duplicate_a,), "medical insurance", top_k=2, min_relevance=0.10
    ) == ()


def test_notice_period_clause_ranks_above_partial_period_matches():
    chunks = (
        make_chunk(
            "S-notice",
            text=(
                "Termination of employment: In the event of resignation or termination "
                "of services, an employee has to serve a 45 Working days notice period."
            ),
            filename="appointment.pdf",
            page=3,
        ),
        make_chunk(
            "S-probation",
            text="Employment may be terminated after the probationary period without prior notice.",
            filename="appointment.pdf",
            page=1,
        ),
        make_chunk(
            "S-relieving",
            text="Relieving documents from the previous organization are due within 60 days.",
            filename="appointment.pdf",
            page=5,
        ),
    )

    results = retrieve_chunks_by_text(
        chunks, "what is my notice period", top_k=2, min_relevance=0.10
    )

    assert results[0].source_id == "S-notice"
    assert results[0].locations[0].page_number == 3
