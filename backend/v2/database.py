"""Database lifecycle isolated from the V1 in-memory policy assistant."""

from __future__ import annotations

import os
from dataclasses import dataclass

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base


def database_url_from_env() -> str:
    raw = os.getenv("V2_DATABASE_URL", "sqlite:///./askmypolicy_v2.db").strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw.removeprefix("postgres://")
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw.removeprefix("postgresql://")
    return raw


@dataclass(slots=True)
class V2Database:
    engine: Engine
    sessions: sessionmaker[Session]

    def initialize(self) -> None:
        Base.metadata.create_all(self.engine)

    def close(self) -> None:
        self.engine.dispose()


def create_v2_database(url: str | None = None) -> V2Database:
    resolved = url or database_url_from_env()
    connect_args = {"check_same_thread": False} if resolved.startswith("sqlite") else {}
    engine_options: dict[str, object] = {
        "pool_pre_ping": True,
        "connect_args": connect_args,
    }
    if resolved in {"sqlite://", "sqlite:///:memory:"}:
        engine_options["poolclass"] = StaticPool
    engine = create_engine(resolved, **engine_options)
    return V2Database(
        engine=engine,
        sessions=sessionmaker(bind=engine, expire_on_commit=False, autoflush=False),
    )
