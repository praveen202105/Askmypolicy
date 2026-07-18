from __future__ import annotations

import pytest

from askmypolicy.config import Settings
from askmypolicy.errors import ConfigurationError, MISSING_OLLAMA_URL_MESSAGE


def test_ollama_settings_are_loaded_without_openai_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.internal:11434/")
    monkeypatch.setenv("OLLAMA_CHAT_MODEL", "chat-model")
    monkeypatch.setenv("OLLAMA_REQUEST_TIMEOUT_SECONDS", "180")
    monkeypatch.setenv("RAG_TOP_K", "2")
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.10")

    settings = Settings.from_env()

    assert settings.require_ollama_url() == "http://ollama.internal:11434"
    assert settings.chat_model == "chat-model"
    assert settings.request_timeout_seconds == 180.0
    assert settings.top_k == 2
    assert settings.min_similarity == 0.10

    monkeypatch.setenv("OPENAI_API_KEY", "invalid-and-unused")
    unchanged = Settings.from_env()
    assert unchanged.require_ollama_url() == "http://ollama.internal:11434"
    assert unchanged.chat_model == "chat-model"


def test_missing_ollama_url_has_safe_configuration_error():
    with pytest.raises(ConfigurationError) as caught:
        Settings(ollama_base_url="").require_ollama_url()
    assert caught.value.user_message == MISSING_OLLAMA_URL_MESSAGE
