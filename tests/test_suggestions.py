from askmypolicy.models import Chunk, IndexedCorpus, PolicyDocument, SourceLocation
from askmypolicy.suggestions import suggest_questions


def corpus_with_text(text: str) -> IndexedCorpus:
    document = PolicyDocument("D-1", "policy.pdf", "hash", pages=())
    chunk = Chunk(
        source_id="S-1",
        text=text,
        text_hash="text-hash",
        locations=(SourceLocation("D-1", "policy.pdf", 1),),
    )
    return IndexedCorpus("signature", (document,), (chunk,))


def test_suggestions_are_selected_from_actual_pdf_topics():
    questions = suggest_questions(
        corpus_with_text(
            "Expense Policy\nExpense claims require receipts. "
            "Reimbursement is limited to INR 5000."
        )
    )

    assert questions[0] == "How do expense claims and reimbursement limits work?"
    assert all("leave" not in question.casefold() for question in questions)


def test_suggestions_change_when_pdf_content_changes():
    leave_questions = suggest_questions(
        corpus_with_text("Annual Leave\nEmployees receive 20 days of annual leave.")
    )
    salary_questions = suggest_questions(
        corpus_with_text("Compensation\nMonthly salary is described in Annexure A.")
    )

    assert leave_questions[0] == "What are the leave entitlements and request rules?"
    assert salary_questions[0] == "What salary or compensation terms does the document describe?"
    assert leave_questions != salary_questions


def test_suggestions_use_document_headings_without_known_topic_words():
    questions = suggest_questions(
        corpus_with_text("Code of Ethics\nTeam members must act honestly and fairly.")
    )

    assert questions[0] == "What does the document say about Code of Ethics?"
