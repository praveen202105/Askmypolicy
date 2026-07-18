from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

import pathlib

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from askmypolicy.config import Settings

from .routers import chat, documents
from .session_store import SessionStore
from .v2.database import create_v2_database
from .v2.router import router as v2_router

_SESSION_COOKIE = "session_id"
_SESSION_MAX_AGE = 86_400  # 24 h


class _SessionCookieMiddleware(BaseHTTPMiddleware):
    """Ensure every request has a session_id — set one if absent."""

    async def dispatch(self, request: Request, call_next) -> Response:
        session_id = request.cookies.get(_SESSION_COOKIE) or str(uuid.uuid4())
        request.state.session_id = session_id
        response: Response = await call_next(request)
        if not request.cookies.get(_SESSION_COOKIE):
            response.set_cookie(
                key=_SESSION_COOKIE,
                value=session_id,
                httponly=True,
                samesite="lax",
                max_age=_SESSION_MAX_AGE,
                path="/",
            )
        return response


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    ttl = float(os.getenv("SESSION_TTL_SECONDS", "1800"))
    app.state.settings = Settings.from_env()
    app.state.store = SessionStore(ttl_seconds=ttl)
    app.state.v2_database = None
    app.state.v2_db_error = None
    try:
        app.state.v2_database = create_v2_database()
        app.state.v2_database.initialize()
    except Exception as exc:  # V1 must remain usable during a V2 database outage.
        app.state.v2_db_error = type(exc).__name__
    try:
        yield
    finally:
        if app.state.v2_database is not None:
            app.state.v2_database.close()


def create_app() -> FastAPI:
    app = FastAPI(title="AskMyPolicy API", version="2.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(_SessionCookieMiddleware)

    app.include_router(documents.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    app.include_router(v2_router)

    # StaticFiles builds an absolute redirect for directory paths.  Behind
    # Railway's TLS proxy that can incorrectly downgrade `/portal` to HTTP,
    # so keep this canonical redirect relative to the public origin.
    @app.get("/portal", include_in_schema=False)
    async def portal_redirect() -> RedirectResponse:
        return RedirectResponse(url="/portal/", status_code=307)

    # Serve Next.js static export in production (directory created by Docker build)
    static_dir = pathlib.Path("/app/frontend/out")
    if static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

    return app


app = create_app()
