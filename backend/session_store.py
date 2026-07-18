from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from askmypolicy.models import ConversationMessage, IndexedCorpus


@dataclass
class SessionData:
    corpus: IndexedCorpus | None = None
    active_signature: str = ""
    history: list[ConversationMessage] = field(default_factory=list)
    last_active: float = field(default_factory=time.monotonic)

    def touch(self) -> None:
        self.last_active = time.monotonic()


class SessionStore:
    """Thread-safe in-memory session registry with TTL eviction."""

    def __init__(self, ttl_seconds: float = 1_800.0) -> None:
        self._sessions: dict[str, SessionData] = {}
        self._lock = threading.Lock()
        self._ttl = ttl_seconds

    def get_or_create(self, session_id: str) -> SessionData:
        with self._lock:
            self._evict()
            if session_id not in self._sessions:
                self._sessions[session_id] = SessionData()
            session = self._sessions[session_id]
            session.touch()
            return session

    def _evict(self) -> None:
        now = time.monotonic()
        expired = [
            sid
            for sid, data in self._sessions.items()
            if now - data.last_active > self._ttl
        ]
        for sid in expired:
            del self._sessions[sid]

    def session_count(self) -> int:
        with self._lock:
            return len(self._sessions)
