"""Fast, deterministic question suggestions derived from indexed policy text."""

from __future__ import annotations

from collections import Counter

from .models import IndexedCorpus
from .retrieval import normalized_terms


_TOPIC_RULES: tuple[tuple[frozenset[str], str], ...] = (
    (frozenset({"appointment", "joining"}), "What terms are included in this appointment or joining document?"),
    (frozenset({"salary", "compensation", "pay", "remuneration"}), "What salary or compensation terms does the document describe?"),
    (frozenset({"probation", "confirmation"}), "What are the probation and confirmation rules?"),
    (frozenset({"leave", "vacation", "holiday", "pto"}), "What are the leave entitlements and request rules?"),
    (frozenset({"expense", "claim", "reimbursement", "reimburse"}), "How do expense claims and reimbursement limits work?"),
    (frozenset({"remote", "hybrid", "telework"}), "What are the remote or work-from-home rules?"),
    (frozenset({"benefit", "insurance", "gratuity", "retirement"}), "What employee benefits does the document describe?"),
    (frozenset({"hour", "shift", "overtime", "schedule"}), "What are the working-hours, shift, or overtime rules?"),
    (frozenset({"notice", "termination", "resignation", "separation"}), "What are the notice, resignation, and termination terms?"),
    (frozenset({"disciplinary", "misconduct", "violation"}), "What is the disciplinary process for a policy violation?"),
    (frozenset({"confidential", "confidentiality", "nondisclosure"}), "What confidentiality obligations does the document contain?"),
    (frozenset({"travel", "mileage", "accommodation"}), "What travel rules, approvals, or limits are described?"),
)


def _heading_candidates(corpus: IndexedCorpus) -> tuple[str, ...]:
    candidates: list[str] = []
    seen: set[str] = set()
    for chunk in corpus.chunks:
        for raw_line in chunk.text.splitlines():
            line = " ".join(raw_line.split()).strip(" :-")
            terms = normalized_terms(line)
            if not (4 <= len(line) <= 80 and 1 <= len(terms) <= 10):
                continue
            looks_like_sentence = line.endswith((".", "?", "!", ";"))
            looks_like_heading = not looks_like_sentence and (
                len(line.split()) <= 8 or line.isupper() or line.istitle()
            )
            key = line.casefold()
            if not looks_like_heading or key in seen:
                continue
            seen.add(key)
            candidates.append(line)
    return tuple(candidates)


def suggest_questions(
    corpus: IndexedCorpus, *, max_questions: int = 5
) -> tuple[str, ...]:
    """Return content-aware questions without sending policy text to a model."""

    if max_questions <= 0 or not corpus.chunks:
        return ()

    ordered_terms = tuple(
        term for chunk in corpus.chunks for term in normalized_terms(chunk.text)
    )
    term_positions: dict[str, int] = {}
    for position, term in enumerate(ordered_terms):
        term_positions.setdefault(term, position)

    matched_topics: list[tuple[int, str]] = []
    matched_terms: set[str] = set()
    for keywords, question in _TOPIC_RULES:
        positions = [term_positions[word] for word in keywords if word in term_positions]
        if not positions:
            continue
        matched_topics.append((min(positions), question))
        matched_terms.update(keywords.intersection(term_positions))

    questions: list[str] = []
    seen: set[str] = set()

    def add(question: str) -> None:
        key = question.casefold()
        if key not in seen and len(questions) < max_questions:
            seen.add(key)
            questions.append(question)

    for _, question in sorted(matched_topics):
        add(question)

    for heading in _heading_candidates(corpus):
        add(f"What does the document say about {heading}?")

    # Text-heavy documents do not always expose headings. Frequent meaningful
    # terms provide a content-derived fallback instead of a generic mock list.
    counts = Counter(ordered_terms)
    for term, _ in counts.most_common():
        if term in matched_terms or len(term) < 4:
            continue
        add(f"What does the document say about {term}?")

    return tuple(questions)
