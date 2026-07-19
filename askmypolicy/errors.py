"""Typed failures with stable, safe messages for the UI."""

from __future__ import annotations


MISSING_OLLAMA_URL_MESSAGE = (
    "OLLAMA_BASE_URL is not configured. Set it to the private Railway Ollama "
    "service URL, then redeploy the app."
)
OLLAMA_UNAVAILABLE_MESSAGE = (
    "The private Ollama service could not be reached. It may still be starting; "
    "wait a moment and try again."
)
OLLAMA_MODEL_NOT_READY_MESSAGE = (
    "The required Ollama model is not ready. It may still be downloading; wait "
    "a few minutes and try again."
)
OLLAMA_TIMEOUT_MESSAGE = (
    "The private Ollama request took too long. Please try again; the service may "
    "still be warming up."
)
ANSWER_FAILURE_MESSAGE = "The answer could not be generated right now. Please try again."
NO_EVIDENCE_MESSAGE = (
    "I couldn’t find enough support for that in the uploaded policy documents. "
    "Try rephrasing or ask about a specific section."
)
CITATION_FAILURE_MESSAGE = (
    "I couldn’t verify that answer against the cited policy text, so I’m not "
    "presenting it as policy guidance."
)
EXTRACTIVE_FALLBACK_MESSAGE = (
    "I found relevant policy text but couldn’t safely simplify it. Here are the "
    "exact supporting sections."
)
RELEVANT_SECTIONS_MESSAGE = (
    "Here are the most relevant policy sections I found. Ask a more specific "
    "question if you want a focused explanation."
)
EMPTY_QUESTION_MESSAGE = "Enter a policy question before submitting."
LONG_QUESTION_MESSAGE = "Please shorten your question to 2,000 characters or fewer."
OUT_OF_SCOPE_MESSAGE = (
    "I can only answer questions grounded in the uploaded company policies."
)
CLARIFICATION_MESSAGE = (
    "I need a little more detail to answer from the policy. Please clarify what you mean."
)
CONFLICT_MESSAGE = (
    "The uploaded policies contain conflicting guidance. Review the cited sections or "
    "confirm which policy version applies."
)
LEGAL_MESSAGE = (
    "I can summarize the uploaded policy, but I can’t provide legal advice. "
    "Please consult HR or qualified counsel."
)


class AppError(Exception):
    """Base application error safe to display to an end user."""

    def __init__(self, code: str, user_message: str, *, retryable: bool = False):
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message
        self.retryable = retryable


class ConfigurationError(AppError):
    pass


class DocumentError(AppError):
    pass


class QuestionError(AppError):
    pass


class ExternalServiceError(AppError):
    pass


class VerificationError(AppError):
    pass
