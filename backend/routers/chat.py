from __future__ import annotations

import asyncio
from functools import partial

from fastapi import APIRouter, Depends, HTTPException

from askmypolicy.errors import AppError
from askmypolicy.models import ConversationMessage
from askmypolicy.presentation import answer_to_context, prepare_answer
from askmypolicy.rag import ask_question

from ..dependencies import get_gateway, get_session, get_settings
from ..schemas import (
    ChatRequest,
    ChatResponse,
    ClearChatResponse,
    EvidenceExcerptSchema,
    RenderedClaimSchema,
)
from ..session_store import SessionData

_CLEARED_NOTICE = "Chat cleared. Your indexed documents are still available."

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def post_chat(
    body: ChatRequest,
    session: SessionData = Depends(get_session),
    settings=Depends(get_settings),
    gateway=Depends(get_gateway),
) -> ChatResponse:
    if session.corpus is None:
        raise HTTPException(
            status_code=409,
            detail={
                "error_code": "no_corpus",
                "message": "Upload and index documents before asking a question.",
                "retryable": False,
            },
        )

    history = tuple(session.history)

    try:
        loop = asyncio.get_running_loop()
        answer = await loop.run_in_executor(
            None,
            partial(ask_question, session.corpus, body.question, history, gateway, settings),
        )
    except AppError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "error_code": exc.code,
                "message": exc.user_message,
                "retryable": exc.retryable,
            },
        )

    session.history.append(
        ConversationMessage(role="user", content=body.question.strip())
    )
    session.history.append(
        ConversationMessage(role="assistant", content=answer_to_context(answer))
    )

    rendered = prepare_answer(answer)
    claims = [
        RenderedClaimSchema(
            text=c.text,
            citations=list(c.citations),
            evidence=[
                EvidenceExcerptSchema(label=e.label, text=e.text) for e in c.evidence
            ],
        )
        for c in rendered.claims
    ]

    return ChatResponse(
        status=rendered.status,
        message=rendered.message,
        claims=claims,
    )


@router.delete("/chat", response_model=ClearChatResponse)
async def delete_chat(
    session: SessionData = Depends(get_session),
) -> ClearChatResponse:
    session.history.clear()
    return ClearChatResponse(ok=True, notice=_CLEARED_NOTICE)
