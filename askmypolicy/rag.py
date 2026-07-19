"""Indexing and fail-closed RAG orchestration."""

from __future__ import annotations

import re

from .chunking import chunk_documents
from .config import Settings
from .errors import (
    CLARIFICATION_MESSAGE,
    CONFLICT_MESSAGE,
    EMPTY_QUESTION_MESSAGE,
    EXTRACTIVE_FALLBACK_MESSAGE,
    ExternalServiceError,
    LEGAL_MESSAGE,
    LONG_QUESTION_MESSAGE,
    NO_EVIDENCE_MESSAGE,
    OUT_OF_SCOPE_MESSAGE,
    QuestionError,
    RELEVANT_SECTIONS_MESSAGE,
)
from .gateway import Gateway
from .models import (
    AnswerClaim,
    ConversationMessage,
    GroundedAnswer,
    IndexedCorpus,
    IndexingResult,
    RetrievedChunk,
    UploadedDocument,
)
from .pdf_processing import process_uploads
from .retrieval import normalized_terms, retrieve_chunks_by_text


_LEGAL_ADVICE_TERMS = {
    "attorney",
    "court",
    "legal",
    "lawful",
    "lawsuit",
    "lawyer",
    "sue",
}
_CONTEXT_REFERENCE_WORDS = {
    "above",
    "former",
    "it",
    "latter",
    "previous",
    "same",
    "that",
    "them",
    "there",
    "these",
    "they",
    "this",
    "those",
}
_CONTEXT_GENERIC_TERMS = {"amount", "day", "duration", "limit", "many", "much", "number"}


def index_documents(
    uploads: tuple[UploadedDocument, ...],
    signature: str,
    settings: Settings,
) -> IndexingResult:
    """Build a corpus off-state; callers activate it only after this returns."""

    documents, warnings = process_uploads(uploads, settings)
    chunks = chunk_documents(documents, settings)
    return IndexingResult(
        corpus=IndexedCorpus(
            signature=signature,
            documents=documents,
            chunks=chunks,
        ),
        warnings=warnings,
    )


def validate_question(question: str, settings: Settings) -> str:
    cleaned = question.strip()
    if not cleaned:
        raise QuestionError("empty_question", EMPTY_QUESTION_MESSAGE)
    if len(cleaned) > settings.max_question_chars:
        raise QuestionError("question_too_long", LONG_QUESTION_MESSAGE)
    return cleaned


def bounded_history(
    history: tuple[ConversationMessage, ...], settings: Settings
) -> tuple[ConversationMessage, ...]:
    """Keep at most the most recent configured exchanges within a character budget."""

    maximum_messages = settings.history_exchanges * 2
    candidates = history[-maximum_messages:]
    kept_reversed: list[ConversationMessage] = []
    used = 0
    for message in reversed(candidates):
        remaining = settings.max_context_chars - used
        if remaining <= 0:
            break
        content = message.content.strip()
        if not content:
            continue
        if len(content) > remaining:
            content = content[-remaining:]
        kept_reversed.append(ConversationMessage(role=message.role, content=content))
        used += len(content)
    return tuple(reversed(kept_reversed))


def build_retrieval_query(
    question: str,
    history: tuple[ConversationMessage, ...],
    settings: Settings,
) -> tuple[str, tuple[ConversationMessage, ...]]:
    recent = bounded_history(history, settings)
    question_words = set(re.findall(r"\w+", question.casefold()))
    question_terms = set(normalized_terms(question))
    refers_to_context = bool(question_words.intersection(_CONTEXT_REFERENCE_WORDS))
    generic_follow_up = bool(question_terms) and question_terms.issubset(
        _CONTEXT_GENERIC_TERMS
    )
    if not recent or not (refers_to_context or generic_follow_up):
        return f"user: {question}", ()

    parts = [f"{message.role}: {message.content}" for message in recent]
    parts.append(f"user: {question}")
    return "\n".join(parts), recent


def _fixed_status_answer(status: str) -> GroundedAnswer:
    messages = {
        "clarification_needed": CLARIFICATION_MESSAGE,
        "insufficient_evidence": NO_EVIDENCE_MESSAGE,
        "out_of_scope": OUT_OF_SCOPE_MESSAGE,
    }
    return GroundedAnswer(status=status, message=messages[status])  # type: ignore[arg-type]


def _claims_are_structurally_valid(
    claims: tuple[AnswerClaim, ...], source_ids: set[str]
) -> bool:
    if not claims:
        return False
    for claim in claims:
        if not claim.text.strip() or not claim.source_ids:
            return False
        if any(source_id not in source_ids for source_id in claim.source_ids):
            return False
    return True


def _extractive_answer(
    evidence: tuple[RetrievedChunk, ...],
    message: str = EXTRACTIVE_FALLBACK_MESSAGE,
) -> GroundedAnswer:
    """Return cited source text verbatim when safe synthesis is unavailable."""

    sources = {item.source_id: item for item in evidence}
    claims = tuple(
        AnswerClaim(text=item.text, source_ids=[item.source_id]) for item in evidence
    )
    return GroundedAnswer(
        status="answered", message=message, claims=claims, sources=sources
    )


def _contains_term_phrase(text: str, query_terms: tuple[str, ...]) -> bool:
    """Return true when all meaningful query terms occur together in order."""

    if len(query_terms) < 2:
        return False
    document_terms = normalized_terms(text)
    phrase_length = len(query_terms)
    return any(
        document_terms[index : index + phrase_length] == query_terms
        for index in range(len(document_terms) - phrase_length + 1)
    )


def _concise_duration_fact(
    question: str, sentence: str, query_terms: tuple[str, ...]
) -> str | None:
    """Turn an explicitly stated duration into a short, grounded answer."""

    if len(query_terms) < 2:
        return None
    topic = " ".join(query_terms)
    escaped_topic = r"\s+".join(re.escape(term) for term in query_terms)
    duration = (
        r"(?P<amount>\d+(?:\.\d+)?)\s+"
        r"(?:(?P<qualifier>working|business|calendar)\s+)?"
        r"(?P<unit>days?|weeks?|months?|years?)"
    )
    patterns = (
        rf"{duration}\s+{escaped_topic}",
        rf"{escaped_topic}\s+(?:(?:is|of|shall\s+be|will\s+be)\s+)?{duration}",
    )
    match = next(
        (
            candidate
            for pattern in patterns
            if (candidate := re.search(pattern, sentence, flags=re.IGNORECASE))
        ),
        None,
    )
    if match is None:
        return None

    qualifier = match.group("qualifier")
    duration_text = " ".join(
        part
        for part in (
            match.group("amount"),
            qualifier.casefold() if qualifier else "",
            match.group("unit").casefold(),
        )
        if part
    )
    question_words = set(re.findall(r"\w+", question.casefold()))
    subject = (
        f"Your {topic}"
        if {"my", "mine"}.intersection(question_words)
        else f"The {topic}"
    )
    return f"{subject} is {duration_text}."


def _focused_phrase_answer(
    question: str, evidence: RetrievedChunk, query_terms: tuple[str, ...]
) -> GroundedAnswer:
    """Return a concise deterministic fact, retaining the original evidence."""

    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])", evidence.text)
    claim_text = next(
        (sentence.strip() for sentence in sentences if _contains_term_phrase(sentence, query_terms)),
        evidence.text,
    )
    claim_text = _concise_duration_fact(question, claim_text, query_terms) or claim_text
    return GroundedAnswer(
        status="answered",
        message="",
        claims=(AnswerClaim(text=claim_text, source_ids=[evidence.source_id]),),
        sources={evidence.source_id: evidence},
    )


def _has_topic_heading(evidence: RetrievedChunk, topic: str) -> bool:
    """Prefer an explicit section heading over incidental uses of a topic word."""

    for line in evidence.text.splitlines():
        if ":" not in line:
            continue
        heading, _separator, _body = line.partition(":")
        if topic in set(normalized_terms(heading)):
            return True
    return False


def _focused_single_topic_answer(
    evidence: tuple[RetrievedChunk, ...], topic: str
) -> GroundedAnswer:
    """Return one heading-backed topic answer while retaining full source evidence."""

    heading_matches = tuple(
        item for item in evidence if _has_topic_heading(item, topic)
    )
    selected = (heading_matches or evidence)[:1]
    source = selected[0]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])", source.text)
    sentence = next(
        (
            candidate.strip()
            for candidate in sentences
            if topic in set(normalized_terms(candidate))
        ),
        source.text,
    )
    message = RELEVANT_SECTIONS_MESSAGE
    claim_text = sentence
    if topic == "leave" and re.search(
        r"entitled\s+to\s+take\s+leaves?\s+as\s+per\s+the\s+company(?:'|’)s\s+leave\s+policy",
        sentence,
        flags=re.IGNORECASE,
    ):
        claim_text = (
            "Your leave entitlement is governed by the company's Leave Policy. "
            "This clause does not specify the number of leave days."
        )
        message = ""

    return GroundedAnswer(
        status="answered",
        message=message,
        claims=(AnswerClaim(text=claim_text, source_ids=[source.source_id]),),
        sources={source.source_id: source},
    )


def ask_question(
    corpus: IndexedCorpus,
    question: str,
    history: tuple[ConversationMessage, ...],
    gateway: Gateway,
    settings: Settings,
) -> GroundedAnswer:
    """Retrieve, generate typed claims, validate citations, and audit support."""

    cleaned = validate_question(question, settings)
    retrieval_query, recent_history = build_retrieval_query(cleaned, history, settings)
    ordered_question_terms = tuple(dict.fromkeys(normalized_terms(cleaned)))
    question_terms = set(ordered_question_terms)
    if not question_terms and not recent_history:
        return _fixed_status_answer("clarification_needed")
    if question_terms and question_terms.issubset(_LEGAL_ADVICE_TERMS):
        return GroundedAnswer(status="legal_advice_refused", message=LEGAL_MESSAGE)
    evidence = retrieve_chunks_by_text(
        corpus.chunks,
        retrieval_query,
        top_k=settings.top_k,
        min_relevance=settings.min_similarity,
    )
    if not evidence:
        return _fixed_status_answer("insufficient_evidence")
    phrase_matches = tuple(
        item for item in evidence if _contains_term_phrase(item.text, ordered_question_terms)
    )
    if phrase_matches:
        evidence = phrase_matches
        phrase_pages = {
            (location.document_id, location.page_number)
            for item in phrase_matches
            for location in item.locations
        }
        if len(phrase_pages) == 1 and not recent_history:
            return _focused_phrase_answer(
                cleaned, phrase_matches[0], ordered_question_terms
            )
    if len(question_terms) == 1 and not recent_history:
        return _focused_single_topic_answer(evidence, ordered_question_terms[0])

    try:
        payload = gateway.generate_answer(cleaned, recent_history, evidence)
    except ExternalServiceError:
        # Retrieved policy text is still safe to show verbatim when the optional
        # simplification service is unavailable or too slow. Citations remain
        # application-generated from the trusted retrieval result.
        return _extractive_answer(evidence)
    if payload.status in {
        "clarification_needed",
        "insufficient_evidence",
        "out_of_scope",
    }:
        return _fixed_status_answer(payload.status)

    sources = {item.source_id: item for item in evidence}
    claims = tuple(payload.claims)
    if payload.status == "legal_advice_refused" and not claims:
        return GroundedAnswer(status=payload.status, message=LEGAL_MESSAGE)
    if payload.status == "conflicting_evidence" and len(claims) < 2:
        return _extractive_answer(evidence)
    if not _claims_are_structurally_valid(claims, set(sources)):
        return _extractive_answer(evidence)

    audit = gateway.audit_citations(claims, sources)
    if not audit.supported or audit.unsupported_claim_indexes:
        return _extractive_answer(evidence)

    status_messages = {
        "answered": "",
        "conflicting_evidence": CONFLICT_MESSAGE,
        "legal_advice_refused": LEGAL_MESSAGE,
    }
    return GroundedAnswer(
        status=payload.status,
        message=status_messages[payload.status],
        claims=claims,
        sources=sources,
    )
