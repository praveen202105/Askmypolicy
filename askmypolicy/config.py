"""Environment-backed application settings and safety limits."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

from .errors import ConfigurationError, MISSING_OLLAMA_URL_MESSAGE

load_dotenv()


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= minimum else default


def _env_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if minimum <= value <= maximum else default


@dataclass(frozen=True, slots=True)
class Settings:
    """All configurable behavior, with conservative MVP defaults."""

    ollama_base_url: str = "http://ollama.railway.internal:8080"
    chat_model: str = "gemma3:270m"
    max_files: int = 5
    max_file_bytes: int = 20 * 1024 * 1024
    max_total_bytes: int = 50 * 1024 * 1024
    max_pages_per_file: int = 500
    max_corpus_chars: int = 1_000_000
    max_chunks: int = 2_000
    max_question_chars: int = 2_000
    max_context_chars: int = 1_200
    history_exchanges: int = 3
    chunk_size: int = 600
    chunk_overlap: int = 80
    top_k: int = 2
    min_similarity: float = 0.10
    request_timeout_seconds: float = 30.0
    answer_max_tokens: int = 256

    @classmethod
    def from_env(cls) -> "Settings":
        """Create settings at operation time so tests and local `.env` work naturally."""

        return cls(
            ollama_base_url=os.getenv(
                "OLLAMA_BASE_URL", "http://ollama.railway.internal:8080"
            ).strip(),
            chat_model=os.getenv("OLLAMA_CHAT_MODEL", "gemma3:270m").strip()
            or "gemma3:270m",
            request_timeout_seconds=_env_float(
                "OLLAMA_REQUEST_TIMEOUT_SECONDS", 30.0, 10.0, 600.0
            ),
            top_k=min(_env_int("RAG_TOP_K", 2), 6),
            min_similarity=_env_float("RAG_MIN_SIMILARITY", 0.10, 0.0, 1.0),
        )

    def require_ollama_url(self) -> str:
        if not self.ollama_base_url:
            raise ConfigurationError(
                "missing_ollama_url", MISSING_OLLAMA_URL_MESSAGE
            )
        return self.ollama_base_url.rstrip("/")
