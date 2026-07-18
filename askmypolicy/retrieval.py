"""Fast local policy retrieval with exact-text consolidation."""

from __future__ import annotations

import math
import unicodedata
from collections import Counter

from .models import Chunk, RetrievedChunk, SourceLocation


_STOP_WORDS = {
    "a", "about", "an", "and", "are", "as", "at", "be", "by", "can", "company",
    "do", "does", "for", "from", "how", "i", "in", "is", "it", "me",
    "my", "of", "on", "or", "policy", "section", "that", "the", "this",
    "to", "user", "what", "when", "where", "which", "who", "why", "with",
}
_SYNONYMS = {
    "holidays": "leave",
    "holiday": "leave",
    "leaves": "leave",
    "pto": "leave",
    "vacation": "leave",
    "vacations": "leave",
    "wfh": "remote",
}


def normalized_terms(text: str) -> tuple[str, ...]:
    """Return stable Unicode terms for retrieval and citation support checks."""

    normalized = unicodedata.normalize("NFKC", text).casefold()
    words: list[str] = []
    current: list[str] = []
    for character in normalized:
        category = unicodedata.category(character)
        if category[0] in {"L", "N"} or (category[0] == "M" and current):
            current.append(character)
        elif current:
            words.append("".join(current))
            current = []
    if current:
        words.append("".join(current))

    terms: list[str] = []
    for raw in words:
        token = _SYNONYMS.get(raw, raw)
        if token in _STOP_WORDS or (len(token) < 2 and not token.isdigit()):
            continue
        if len(token) > 4 and token.endswith("ies"):
            token = token[:-3] + "y"
        elif len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        terms.append(token)
    return tuple(terms)


def _merged_locations(
    current: tuple[SourceLocation, ...], extra: tuple[SourceLocation, ...]
) -> tuple[SourceLocation, ...]:
    return tuple(sorted(set(current).union(extra), key=lambda item: (item.filename, item.page_number)))


def _consolidate(
    ranked: list[RetrievedChunk], top_k: int
) -> tuple[RetrievedChunk, ...]:
    consolidated: dict[str, RetrievedChunk] = {}
    order: list[str] = []
    for item in ranked:
        existing = consolidated.get(item.text_hash)
        if existing is None:
            consolidated[item.text_hash] = item
            order.append(item.text_hash)
            continue
        consolidated[item.text_hash] = RetrievedChunk(
            source_id=existing.source_id,
            text=existing.text,
            text_hash=existing.text_hash,
            locations=_merged_locations(existing.locations, item.locations),
            score=existing.score,
        )
    return tuple(consolidated[key] for key in order[:top_k])


def retrieve_chunks_by_text(
    chunks: tuple[Chunk, ...],
    query: str,
    *,
    top_k: int,
    min_relevance: float,
) -> tuple[RetrievedChunk, ...]:
    """Rank chunks locally with BM25-style lexical relevance.

    This keeps PDF indexing and question retrieval off the slow model server.
    The normalized score is bounded below one so a single configurable gate can
    still fail closed when the policy has no meaningful term overlap.
    """

    query_terms = normalized_terms(query)
    if not chunks or not query_terms:
        return ()

    documents = [normalized_terms(chunk.text) for chunk in chunks]
    average_length = sum(len(document) for document in documents) / len(documents)
    if average_length <= 0:
        return ()

    query_counts = Counter(query_terms)
    ordered_query_terms = tuple(dict.fromkeys(query_terms))
    document_frequency = {
        term: sum(term in set(document) for document in documents)
        for term in query_counts
    }
    total_documents = len(documents)
    k1 = 1.5
    b = 0.75
    ranked: list[RetrievedChunk] = []
    for chunk, terms in zip(chunks, documents, strict=True):
        counts = Counter(terms)
        raw_score = 0.0
        for term, query_frequency in query_counts.items():
            term_frequency = counts.get(term, 0)
            if not term_frequency:
                continue
            frequency = document_frequency[term]
            inverse_frequency = math.log(
                1.0 + (total_documents - frequency + 0.5) / (frequency + 0.5)
            )
            denominator = term_frequency + k1 * (
                1.0 - b + b * len(terms) / average_length
            )
            raw_score += (
                inverse_frequency
                * term_frequency
                * (k1 + 1.0)
                / denominator
                * min(query_frequency, 2)
            )
        if len(ordered_query_terms) >= 2 and any(
            terms[index : index + len(ordered_query_terms)] == ordered_query_terms
            for index in range(len(terms) - len(ordered_query_terms) + 1)
        ):
            # Exact policy phrases such as "notice period" should outrank short
            # chunks that merely contain the same words far apart.
            raw_score += 2.0
        relevance = raw_score / (raw_score + 1.0) if raw_score > 0 else 0.0
        if relevance < min_relevance:
            continue
        ranked.append(
            RetrievedChunk(
                source_id=chunk.source_id,
                text=chunk.text,
                text_hash=chunk.text_hash,
                locations=chunk.locations,
                score=relevance,
            )
        )
    ranked.sort(key=lambda item: (-item.score, item.source_id))
    return _consolidate(ranked, top_k)
