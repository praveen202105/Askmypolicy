from __future__ import annotations

from fastapi import HTTPException, Request

from askmypolicy.config import Settings
from askmypolicy.ollama_gateway import OllamaGateway

from .session_store import SessionData, SessionStore


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_session(request: Request) -> SessionData:
    session_id: str | None = getattr(request.state, "session_id", None)
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing session")
    store: SessionStore = request.app.state.store
    return store.get_or_create(session_id)


def get_gateway(request: Request) -> OllamaGateway:
    return OllamaGateway(request.app.state.settings)
