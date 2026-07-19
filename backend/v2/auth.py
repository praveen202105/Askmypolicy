"""Database dependency, authenticated principal, and role checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated, Generator

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import V2Database
from .models import AuthSession, Company, Employee, User
from .security import hash_session_token

V2_COOKIE = "hrms_session"


@dataclass(frozen=True, slots=True)
class Principal:
    user: User
    company: Company
    employee: Employee

    @property
    def role(self) -> str:
        return self.user.role


def get_db(request: Request) -> Generator[Session, None, None]:
    failure = getattr(request.app.state, "v2_db_error", None)
    database: V2Database | None = getattr(request.app.state, "v2_database", None)
    if failure or database is None:
        raise HTTPException(
            status_code=503,
            detail={
                "error_code": "hrms_database_unavailable",
                "message": "The HRMS database is temporarily unavailable. V1 policy chat is still available.",
                "retryable": True,
            },
        )
    with database.sessions() as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_db)]


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def get_principal(request: Request, db: DatabaseSession) -> Principal:
    token = request.cookies.get(V2_COOKIE)
    unauthorized = HTTPException(
        status_code=401,
        detail={
            "error_code": "authentication_required",
            "message": "Sign in to access the HR portal.",
            "retryable": False,
        },
    )
    if not token:
        raise unauthorized
    record = db.scalar(
        select(AuthSession).where(AuthSession.token_hash == hash_session_token(token))
    )
    if record is None or _as_utc(record.expires_at) <= datetime.now(timezone.utc):
        if record is not None:
            db.delete(record)
            db.commit()
        raise unauthorized
    user = db.scalar(
        select(User).where(
            User.id == record.user_id,
            User.company_id == record.company_id,
            User.is_active.is_(True),
        )
    )
    company = db.scalar(
        select(Company).where(
            Company.id == record.company_id, Company.is_active.is_(True)
        )
    )
    employee = db.scalar(
        select(Employee).where(
            Employee.user_id == record.user_id,
            Employee.company_id == record.company_id,
        )
    )
    if user is None or company is None or employee is None:
        raise unauthorized
    password_change_paths = {
        "/api/v2/auth/me",
        "/api/v2/auth/logout",
        "/api/v2/auth/change-password",
    }
    if user.must_change_password and request.url.path not in password_change_paths:
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": "password_change_required",
                "message": "Change your temporary password before continuing.",
                "retryable": False,
            },
        )
    return Principal(user=user, company=company, employee=employee)


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


def require_roles(*roles: str):
    def dependency(principal: CurrentPrincipal) -> Principal:
        if principal.role not in roles:
            raise HTTPException(
                status_code=403,
                detail={
                    "error_code": "forbidden",
                    "message": "You do not have permission to perform this action.",
                    "retryable": False,
                },
            )
        return principal

    return dependency
