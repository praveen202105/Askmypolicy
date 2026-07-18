from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError

from askmypolicy.config import Settings
from askmypolicy.errors import (
    ANSWER_FAILURE_MESSAGE,
    OLLAMA_TIMEOUT_MESSAGE,
    OLLAMA_UNAVAILABLE_MESSAGE,
    OLLAMA_MODEL_NOT_READY_MESSAGE,
    ExternalServiceError,
)
from askmypolicy.models import (
    AnswerClaim,
    AnswerPayload,
    RetrievedChunk,
    SourceLocation,
)
from askmypolicy.ollama_gateway import (
    OllamaGateway,
    _map_ollama_error,
    _parse_chat_response,
    _response_format,
)
from askmypolicy.prompts import ANSWER_INSTRUCTIONS


class FakeCompletionsEndpoint:
    def __init__(self, contents=None, error=None):
        self.contents = list(contents or [])
        self.error = error
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.contents.pop(0)))]
        )


def client(completions=None):
    return SimpleNamespace(
        chat=SimpleNamespace(
            completions=completions or FakeCompletionsEndpoint()
        ),
    )


def bare_exception(exception_type):
    return exception_type.__new__(exception_type)


def test_default_ollama_client_uses_one_bounded_attempt():
    gateway = OllamaGateway(Settings(request_timeout_seconds=30.0))

    assert gateway.client.max_retries == 0


def test_ollama_answer_uses_one_json_schema_call_and_local_audit():
    answer = AnswerPayload(
        status="answered",
        claims=[AnswerClaim(text="Employees receive leave.", source_ids=["S1"])],
    )
    endpoint = FakeCompletionsEndpoint([answer.model_dump_json()])
    gateway = OllamaGateway(Settings(), client=client(completions=endpoint))
    evidence = (
        RetrievedChunk(
            "S-original-long-id",
            "Employees receive annual leave.",
            "hash",
            (SourceLocation("D-1", "a.pdf", 1),),
            0.9,
        ),
    )

    generated = gateway.generate_answer("Question", (), evidence)
    assert generated.claims[0].source_ids == ["S-original-long-id"]
    assert gateway.audit_citations(
        tuple(generated.claims), {"S-original-long-id": evidence[0]}
    ).supported
    assert len(endpoint.calls) == 1
    assert endpoint.calls[0]["messages"][0]["content"] == ANSWER_INSTRUCTIONS
    assert endpoint.calls[0]["temperature"] == 0
    assert endpoint.calls[0]["max_tokens"] == 256
    assert endpoint.calls[0]["response_format"]["json_schema"]["strict"] is True
    request_payload = json.loads(endpoint.calls[0]["messages"][1]["content"])
    assert request_payload["evidence"][0]["source_id"] == "S1"
    assert "S-original-long-id" not in endpoint.calls[0]["messages"][1]["content"]


def test_ollama_schema_and_response_parsing_are_strict():
    response_format = _response_format(AnswerPayload)
    assert response_format["type"] == "json_schema"
    response_schema = response_format["json_schema"]["schema"]
    assert response_schema["additionalProperties"] is False
    assert "maxItems" not in response_schema["properties"]["claims"]
    claim_schema = response_schema["$defs"]["AnswerClaim"]
    assert "minLength" not in claim_schema["properties"]["text"]
    assert "maxLength" not in claim_schema["properties"]["text"]

    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='{"status":"out_of_scope","message":"","claims":[]}'
                )
            )
        ]
    )
    assert _parse_chat_response(response, AnswerPayload).status == "out_of_scope"
    with pytest.raises(ValueError, match="no choices"):
        _parse_chat_response(SimpleNamespace(choices=[]), AnswerPayload)


@pytest.mark.parametrize(
    ("exception_type", "message"),
    [
        (APITimeoutError, OLLAMA_TIMEOUT_MESSAGE),
        (APIConnectionError, OLLAMA_UNAVAILABLE_MESSAGE),
    ],
)
def test_ollama_connection_errors_are_safe(exception_type, message):
    mapped = _map_ollama_error(bare_exception(exception_type), "answer")
    assert mapped.user_message == message
    assert mapped.retryable is True


def test_ollama_missing_model_is_reported_as_still_starting():
    response = httpx.Response(
        404,
        request=httpx.Request("POST", "http://ollama.railway.internal/api/chat"),
    )
    error = APIStatusError("model missing", response=response, body={})
    mapped = _map_ollama_error(error, "answer")
    assert mapped.user_message == OLLAMA_MODEL_NOT_READY_MESSAGE
    assert mapped.retryable is True


def test_ollama_malformed_answer_is_safely_mapped():
    endpoint = FakeCompletionsEndpoint(["not json"])
    gateway = OllamaGateway(Settings(), client=client(completions=endpoint))
    with pytest.raises(ExternalServiceError) as caught:
        gateway.generate_answer("Question", (), ())
    assert caught.value.user_message == ANSWER_FAILURE_MESSAGE
    assert "json" not in caught.value.user_message.lower()
