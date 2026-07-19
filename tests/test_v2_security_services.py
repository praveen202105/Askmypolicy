from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.v2.database import create_v2_database
from backend.v2.models import Base, Company
from backend.v2.security import (
    hash_password,
    hash_session_token,
    password_is_strong,
    verify_password,
)
from backend.v2.services import decide_leave, normalize_slug, parse_employee_csv, working_days


def test_password_hash_is_salted_and_verifiable(monkeypatch):
    monkeypatch.setattr("backend.v2.security._PASSWORD_ITERATIONS", 1_000)
    first = hash_password("StrongPass123")
    second = hash_password("StrongPass123")

    assert first != second
    assert verify_password("StrongPass123", first)
    assert not verify_password("WrongPass123", first)
    assert not verify_password("StrongPass123", "bad-value")
    assert password_is_strong("StrongPass123")
    assert not password_is_strong("weak")
    assert len(hash_session_token("private-token")) == 64


def test_slug_and_working_day_validation():
    assert normalize_slug(" Acme India! ") == "acme-india"
    assert working_days(date(2026, 7, 17), date(2026, 7, 20)) == 2

    with pytest.raises(HTTPException) as reversed_dates:
        working_days(date(2026, 7, 21), date(2026, 7, 20))
    assert reversed_dates.value.detail["error_code"] == "invalid_date_range"

    with pytest.raises(HTTPException) as weekend:
        working_days(date(2026, 7, 18), date(2026, 7, 19))
    assert weekend.value.detail["error_code"] == "no_working_days"


def test_csv_parser_validates_encoding_headers_rows_and_passwords():
    missing = b"full_name,email\nA User,a@example.com\n"
    assert parse_employee_csv(missing)[1][0].startswith("Missing columns")
    assert parse_employee_csv(b"\xff\xfe")[1] == ["CSV must be UTF-8 encoded."]

    header = (
        "full_name,email,employee_code,role,temporary_password,department,"
        "job_title,join_date\n"
    )
    valid = header + "A User,a@example.com,E1,employee,StrongPass123,Ops,Analyst,2026-01-01\n"
    requests, errors, rows = parse_employee_csv(valid.encode())
    assert not errors
    assert requests[0].email == "a@example.com"
    assert rows[0]["employee_code"] == "E1"

    invalid = header + "A User,not-an-email,E1,employee,weak,Ops,Analyst,2026-01-01\n"
    assert parse_employee_csv(invalid.encode())[1][0].startswith("Row 2")


def test_database_factory_reuses_in_memory_connection():
    database = create_v2_database("sqlite:///:memory:")
    database.initialize()
    with database.sessions() as first:
        first.add(Company(name="Acme", slug="acme"))
        first.commit()
    with database.sessions() as second:
        assert second.query(Company).count() == 1
    assert set(Base.metadata.tables).issuperset({"v2_companies", "v2_users"})
    database.close()


def test_stale_concurrent_approval_is_idempotent():
    request = SimpleNamespace(id="leave-1", status="pending")
    principal = SimpleNamespace(
        role="hr_admin",
        company=SimpleNamespace(id="company-1"),
        user=SimpleNamespace(id="hr-1"),
    )

    class StaleDecisionSession:
        def execute(self, _statement):
            # Another transaction won the conditional pending -> approved update.
            return SimpleNamespace(rowcount=0)

        def refresh(self, item):
            item.status = "approved"

    result = decide_leave(
        StaleDecisionSession(), principal, request, "approved", "duplicate click"
    )

    assert result.status == "approved"
