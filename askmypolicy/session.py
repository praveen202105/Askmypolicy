"""Pure Streamlit-session transitions, kept separate for reliable reruns."""

from __future__ import annotations

import hashlib
from collections.abc import MutableMapping

from .models import IndexedCorpus, UploadedDocument


CHANGED_NOTICE = (
    "The document set changed, so the previous chat was cleared to prevent stale answers."
)
REMOVED_NOTICE = "Uploaded documents were removed, so the index and chat were cleared."
CLEARED_NOTICE = "Chat cleared. Your indexed documents are still available."


def initialize_state(state: MutableMapping[str, object]) -> None:
    state.setdefault("active_signature", "")
    state.setdefault("pending_signature", "")
    state.setdefault("corpus", None)
    state.setdefault("messages", [])
    state.setdefault("notices", [])


def compute_upload_signature(uploads: tuple[UploadedDocument, ...]) -> str:
    """Hash unique file contents independent of selection order or filename."""

    hashes = sorted({hashlib.sha256(upload.data).hexdigest() for upload in uploads})
    if not hashes:
        return ""
    return hashlib.sha256(":".join(hashes).encode("ascii")).hexdigest()


def _append_notice(state: MutableMapping[str, object], message: str) -> None:
    notices = list(state.get("notices", []))
    notices.append(message)
    state["notices"] = notices


def _clear_document_state(state: MutableMapping[str, object]) -> None:
    state["active_signature"] = ""
    state["corpus"] = None
    state["messages"] = []


def sync_upload_signature(
    state: MutableMapping[str, object], signature: str
) -> str | None:
    """Invalidate active document-derived state when uploader contents change."""

    initialize_state(state)
    previous_pending = str(state.get("pending_signature", ""))
    active = str(state.get("active_signature", ""))
    state["pending_signature"] = signature
    if signature == previous_pending:
        return None

    had_document_state = bool(active or state.get("corpus") is not None)
    if not signature:
        if had_document_state:
            _clear_document_state(state)
            _append_notice(state, REMOVED_NOTICE)
            return REMOVED_NOTICE
        return None
    if active and signature != active:
        _clear_document_state(state)
        state["pending_signature"] = signature
        _append_notice(state, CHANGED_NOTICE)
        return CHANGED_NOTICE
    return None


def activate_corpus(
    state: MutableMapping[str, object], signature: str, corpus: IndexedCorpus
) -> None:
    initialize_state(state)
    state["active_signature"] = signature
    state["pending_signature"] = signature
    state["corpus"] = corpus
    state["messages"] = []


def clear_chat(state: MutableMapping[str, object]) -> str:
    initialize_state(state)
    state["messages"] = []
    _append_notice(state, CLEARED_NOTICE)
    return CLEARED_NOTICE


def pop_notices(state: MutableMapping[str, object]) -> tuple[str, ...]:
    initialize_state(state)
    notices = tuple(str(item) for item in state.get("notices", []))
    state["notices"] = []
    return notices
