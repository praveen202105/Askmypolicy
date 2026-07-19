from __future__ import annotations

import asyncio
from functools import partial

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from askmypolicy.errors import AppError
from askmypolicy.models import UploadedDocument
from askmypolicy.rag import index_documents
from askmypolicy.session import compute_upload_signature
from askmypolicy.suggestions import suggest_questions

from ..dependencies import get_session, get_settings
from ..schemas import CorpusStatusResponse, DocumentsIndexResponse, HealthResponse
from ..session_store import SessionData

router = APIRouter()

_CHANGED_NOTICE = (
    "The document set changed — previous chat was cleared to prevent stale answers."
)


@router.post("/documents", response_model=DocumentsIndexResponse)
async def post_documents(
    files: list[UploadFile] = File(...),
    session: SessionData = Depends(get_session),
    settings=Depends(get_settings),
) -> DocumentsIndexResponse:
    uploads_list: list[UploadedDocument] = []
    for uploaded_file in files:
        uploads_list.append(
            UploadedDocument(
                filename=uploaded_file.filename or "policy.pdf",
                mime_type=uploaded_file.content_type or "",
                data=await uploaded_file.read(),
            )
        )
    uploads = tuple(uploads_list)
    new_signature = compute_upload_signature(uploads)
    notices: list[str] = []

    if session.active_signature and session.active_signature != new_signature:
        session.corpus = None
        session.active_signature = ""
        session.history.clear()
        notices.append(_CHANGED_NOTICE)

    if session.corpus is not None and session.active_signature == new_signature:
        corpus = session.corpus
        return DocumentsIndexResponse(
            signature=corpus.signature,
            document_count=len(corpus.documents),
            chunk_count=len(corpus.chunks),
            notices=["These documents are already indexed."],
            suggested_questions=list(suggest_questions(corpus)),
        )

    try:
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None,
            partial(index_documents, uploads, new_signature, settings),
        )
    except AppError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": exc.code,
                "message": exc.user_message,
                "retryable": exc.retryable,
            },
        )

    session.corpus = result.corpus
    session.active_signature = new_signature
    session.history.clear()
    notices.extend(result.warnings)

    return DocumentsIndexResponse(
        signature=result.corpus.signature,
        document_count=len(result.corpus.documents),
        chunk_count=len(result.corpus.chunks),
        warnings=list(result.warnings),
        notices=notices,
        suggested_questions=list(suggest_questions(result.corpus)),
    )


@router.get("/documents/status", response_model=CorpusStatusResponse)
async def get_status(
    session: SessionData = Depends(get_session),
) -> CorpusStatusResponse:
    if session.corpus is None:
        return CorpusStatusResponse(has_corpus=False)
    return CorpusStatusResponse(
        has_corpus=True,
        signature=session.corpus.signature,
        document_count=len(session.corpus.documents),
        chunk_count=len(session.corpus.chunks),
        suggested_questions=list(suggest_questions(session.corpus)),
    )


@router.get("/health", response_model=HealthResponse)
async def health(settings=Depends(get_settings)) -> HealthResponse:
    return HealthResponse(ok=True, ollama_configured=bool(settings.ollama_base_url))
