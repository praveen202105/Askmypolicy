from __future__ import annotations

from askmypolicy.models import UploadedDocument
from askmypolicy.session import (
    CHANGED_NOTICE,
    CLEARED_NOTICE,
    REMOVED_NOTICE,
    activate_corpus,
    clear_chat,
    compute_upload_signature,
    initialize_state,
    pop_notices,
    sync_upload_signature,
)

from conftest import make_corpus


def upload(name: str, data: bytes) -> UploadedDocument:
    return UploadedDocument(name, "application/pdf", data)


def test_signature_ignores_order_names_and_duplicates():
    a = upload("a.pdf", b"a")
    renamed_a = upload("renamed.pdf", b"a")
    b = upload("b.pdf", b"b")
    assert compute_upload_signature(()) == ""
    assert compute_upload_signature((a, b)) == compute_upload_signature((b, a))
    assert compute_upload_signature((a, renamed_a)) == compute_upload_signature((a,))


def test_initial_and_unchanged_upload_are_noops():
    state = {}
    initialize_state(state)
    assert sync_upload_signature(state, "new") is None
    assert sync_upload_signature(state, "new") is None
    assert state["messages"] == []


def test_changed_corpus_clears_index_and_chat():
    state = {}
    corpus = make_corpus()
    activate_corpus(state, "old", corpus)
    state["messages"] = [{"role": "user", "content": "old question"}]
    assert sync_upload_signature(state, "new") == CHANGED_NOTICE
    assert state["corpus"] is None
    assert state["messages"] == []
    assert state["pending_signature"] == "new"
    assert pop_notices(state) == (CHANGED_NOTICE,)
    assert pop_notices(state) == ()


def test_removed_corpus_clears_all_document_state():
    state = {}
    activate_corpus(state, "active", make_corpus())
    state["messages"] = [{"role": "assistant", "content": "answer"}]
    assert sync_upload_signature(state, "") == REMOVED_NOTICE
    assert state["active_signature"] == ""
    assert state["corpus"] is None
    assert state["messages"] == []


def test_clear_chat_preserves_index():
    state = {}
    corpus = make_corpus()
    activate_corpus(state, "active", corpus)
    state["messages"] = [{"role": "user", "content": "question"}]
    assert clear_chat(state) == CLEARED_NOTICE
    assert state["messages"] == []
    assert state["corpus"] is corpus
    assert pop_notices(state) == (CLEARED_NOTICE,)
