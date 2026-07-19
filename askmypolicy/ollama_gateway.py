"""Ollama-backed structured answer generation for Railway."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, TypeVar

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from pydantic import BaseModel

from .config import Settings
from .citation_validation import validate_claim_support
from .errors import (
    ANSWER_FAILURE_MESSAGE,
    OLLAMA_MODEL_NOT_READY_MESSAGE,
    OLLAMA_TIMEOUT_MESSAGE,
    OLLAMA_UNAVAILABLE_MESSAGE,
    ExternalServiceError,
)
from .models import (
    AnswerClaim,
    AnswerPayload,
    CitationAudit,
    ConversationMessage,
    RetrievedChunk,
)
from .prompts import ANSWER_INSTRUCTIONS, build_answer_input


SchemaT = TypeVar("SchemaT", bound=BaseModel)

# llama.cpp turns JSON Schema bounds into repeated grammar rules. Large nested
# limits (for example, 12 claims containing 4,000-character strings) exceed its
# grammar-complexity safeguard. Pydantic still enforces these limits after the
# response is generated, so omitting them only from Ollama's decoding grammar is
# both compatible and fail-closed.
_GRAMMAR_BOUND_KEYS = {"minLength", "maxLength", "minItems", "maxItems"}


def _map_ollama_error(exc: Exception, stage: str) -> ExternalServiceError:
    """Turn provider failures into stable messages without leaking internals."""

    if isinstance(exc, APITimeoutError):
        return ExternalServiceError(
            "ollama_timeout", OLLAMA_TIMEOUT_MESSAGE, retryable=True
        )
    if isinstance(exc, APIConnectionError):
        return ExternalServiceError(
            "ollama_unavailable", OLLAMA_UNAVAILABLE_MESSAGE, retryable=True
        )
    if isinstance(exc, APIStatusError) and exc.status_code == 404:
        return ExternalServiceError(
            "ollama_model_not_ready", OLLAMA_MODEL_NOT_READY_MESSAGE, retryable=True
        )

    return ExternalServiceError("answer_failure", ANSWER_FAILURE_MESSAGE, retryable=True)


def _response_format(schema: type[SchemaT]) -> dict[str, object]:
    """Build the OpenAI-compatible JSON Schema request accepted by Ollama."""

    def grammar_safe(value: object) -> object:
        if isinstance(value, dict):
            return {
                key: grammar_safe(item)
                for key, item in value.items()
                if key not in _GRAMMAR_BOUND_KEYS
            }
        if isinstance(value, list):
            return [grammar_safe(item) for item in value]
        return value

    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema.__name__,
            "strict": True,
            "schema": grammar_safe(schema.model_json_schema()),
        },
    }


def _parse_chat_response(response: Any, schema: type[SchemaT]) -> SchemaT:
    choices = getattr(response, "choices", ())
    if not choices:
        raise ValueError("Ollama returned no choices.")
    content = getattr(getattr(choices[0], "message", None), "content", None)
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Ollama returned no structured content.")
    return schema.model_validate_json(content)


class OllamaGateway:
    """Injectable client for a private Railway Ollama service."""

    def __init__(self, settings: Settings, *, client: Any | None = None):
        self.settings = settings
        base_url = settings.require_ollama_url()
        self.client = client or OpenAI(
            base_url=f"{base_url}/v1/",
            api_key="ollama",
            timeout=settings.request_timeout_seconds,
            max_retries=0,
        )

    def _structured_chat(
        self,
        instructions: str,
        user_input: str,
        schema: type[SchemaT],
        *,
        max_tokens: int,
    ) -> SchemaT:
        response = self.client.chat.completions.create(
            model=self.settings.chat_model,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_input},
            ],
            response_format=_response_format(schema),
            temperature=0,
            max_tokens=max_tokens,
        )
        return _parse_chat_response(response, schema)

    def generate_answer(
        self,
        question: str,
        history: tuple[ConversationMessage, ...],
        evidence: tuple[RetrievedChunk, ...],
    ) -> AnswerPayload:
        aliases = {
            f"S{index}": item.source_id
            for index, item in enumerate(evidence, start=1)
        }
        aliased_evidence = tuple(
            replace(item, source_id=alias)
            for alias, item in zip(aliases, evidence, strict=True)
        )
        try:
            payload = self._structured_chat(
                ANSWER_INSTRUCTIONS,
                build_answer_input(question, history, aliased_evidence),
                AnswerPayload,
                max_tokens=self.settings.answer_max_tokens,
            )
            mapped_claims = [
                claim.model_copy(
                    update={
                        "source_ids": [
                            aliases.get(source_id, source_id)
                            for source_id in claim.source_ids
                        ]
                    }
                )
                for claim in payload.claims
            ]
            return payload.model_copy(update={"claims": mapped_claims})
        except ExternalServiceError:
            raise
        except Exception as exc:
            raise _map_ollama_error(exc, "answer") from exc

    def audit_citations(
        self, claims: tuple[AnswerClaim, ...], sources: dict[str, RetrievedChunk]
    ) -> CitationAudit:
        return validate_claim_support(claims, sources)
