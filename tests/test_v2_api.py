from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select

from askmypolicy.models import (
    Chunk,
    IndexedCorpus,
    IndexingResult,
    PageText,
    PolicyDocument,
    SourceLocation,
)
from backend.dependencies import get_gateway
from backend.main import create_app
from backend.v2.models import AuthSession, User


@pytest.fixture
def v2_client(tmp_path, monkeypatch, fake_gateway):
    monkeypatch.setenv("V2_DATABASE_URL", f"sqlite:///{tmp_path / 'v2.db'}")
    monkeypatch.setenv("V2_COOKIE_SECURE", "false")
    monkeypatch.setattr("backend.v2.security._PASSWORD_ITERATIONS", 1_000)
    app = create_app()
    app.dependency_overrides[get_gateway] = lambda: fake_gateway
    with TestClient(app) as client:
        yield client


def bootstrap(client: TestClient, *, slug: str = "acme", email: str = "hr@acme.test"):
    return client.post(
        "/api/v2/auth/bootstrap",
        json={
            "company_name": slug.title(),
            "company_slug": slug,
            "full_name": "Hema Admin",
            "email": email,
            "password": "StrongPass123",
        },
    )


def add_employee(
    client: TestClient,
    *,
    name: str,
    email: str,
    code: str,
    role: str = "employee",
    manager_employee_id: str | None = None,
):
    return client.post(
        "/api/v2/employees",
        json={
            "full_name": name,
            "email": email,
            "employee_code": code,
            "role": role,
            "temporary_password": "StrongPass123",
            "department": "Engineering",
            "job_title": "Engineering Manager" if role == "manager" else "Developer",
            "join_date": "2026-01-05",
            "manager_employee_id": manager_employee_id,
        },
    )


def login(client: TestClient, email: str, *, slug: str = "acme", password: str = "StrongPass123"):
    return client.post(
        "/api/v2/auth/login",
        json={"company_slug": slug, "email": email, "password": password},
    )


def auth_cookie(client: TestClient) -> str:
    value = client.cookies.get("hrms_session")
    assert value
    return value


def activate_temporary_password(client: TestClient) -> None:
    response = client.post(
        "/api/v2/auth/change-password",
        json={"current_password": "StrongPass123", "new_password": "ReadyPass456"},
    )
    assert response.status_code == 200


def use_cookie(client: TestClient, value: str) -> None:
    client.cookies.clear()
    client.cookies.set("hrms_session", value)


def test_auth_bootstrap_login_change_password_logout(v2_client):
    client = v2_client
    assert client.get("/api/v2/health").json() == {"ok": True, "database": "connected"}
    assert client.get("/api/v2/auth/me").status_code == 401

    created = bootstrap(client)
    assert created.status_code == 201
    assert created.json()["role"] == "hr_admin"
    no_manager = client.post(
        "/api/v2/employees",
        json={
            "full_name": "No Manager Employee",
            "email": "no-manager@acme.test",
            "employee_code": "E000",
            "role": "employee",
            "temporary_password": "StrongPass123",
            "department": "Engineering",
            "job_title": "Developer",
            "join_date": "2026-01-05",
            "manager_employee_id": "",
        },
    )
    assert no_manager.status_code == 201
    assert no_manager.json()["manager_employee_id"] is None
    v1_cookie = client.cookies.get("session_id")
    assert v1_cookie
    assert client.get("/api/v2/dashboard").json()["leave_remaining"] == 28

    duplicate = bootstrap(client)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["error_code"] == "company_slug_taken"
    assert login(client, "hr@acme.test", password="wrong").status_code == 401

    changed = client.post(
        "/api/v2/auth/change-password",
        json={"current_password": "StrongPass123", "new_password": "NewSecure456"},
    )
    assert changed.status_code == 200
    assert client.get("/api/v2/auth/me").json()["must_change_password"] is False
    assert client.post("/api/v2/auth/logout").status_code == 200
    assert client.cookies.get("session_id") == v1_cookie
    assert client.get("/api/v2/auth/me").status_code == 401
    assert login(client, "hr@acme.test", password="NewSecure456").status_code == 200


def test_expired_session_and_disabled_user_are_rejected(v2_client):
    client = v2_client
    created = bootstrap(client)
    database = client.app.state.v2_database
    with database.sessions() as db:
        session = db.scalar(select(AuthSession).where(AuthSession.user_id == created.json()["user_id"]))
        assert session
        session.expires_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
        db.commit()
    assert client.get("/api/v2/auth/me").status_code == 401

    assert login(client, "hr@acme.test").status_code == 200
    with database.sessions() as db:
        user = db.scalar(select(User).where(User.id == created.json()["user_id"]))
        assert user
        user.is_active = False
        db.commit()
    assert client.get("/api/v2/auth/me").status_code == 401
    assert login(client, "hr@acme.test").status_code == 401


def test_employee_roles_tenant_isolation_and_csv_atomicity(v2_client):
    client = v2_client
    assert bootstrap(client).status_code == 201
    acme_hr = auth_cookie(client)
    manager = add_employee(
        client, name="Mona Manager", email="manager@acme.test", code="M001", role="manager"
    )
    assert manager.status_code == 201
    employee = add_employee(
        client,
        name="Esha Employee",
        email="employee@acme.test",
        code="E001",
        manager_employee_id=manager.json()["id"],
    )
    assert employee.status_code == 201
    assert add_employee(
        client, name="Duplicate", email="employee@acme.test", code="E002"
    ).status_code == 409

    assert login(client, "employee@acme.test").status_code == 200
    assert client.get("/api/v2/dashboard").status_code == 403
    activate_temporary_password(client)
    employee_cookie = auth_cookie(client)
    directory = client.get("/api/v2/employees")
    assert [item["email"] for item in directory.json()] == ["employee@acme.test"]
    assert add_employee(client, name="No Access", email="no@acme.test", code="NO1").status_code == 403
    assert client.get("/api/v2/audit").status_code == 403

    assert login(client, "manager@acme.test").status_code == 200
    activate_temporary_password(client)
    manager_directory = client.get("/api/v2/employees").json()
    assert [item["email"] for item in manager_directory] == ["employee@acme.test"]

    use_cookie(client, acme_hr)
    header = "full_name,email,employee_code,role,temporary_password,department,job_title,join_date\n"
    csv_data = header + "Ravi Rao,ravi@acme.test,E003,employee,StrongPass123,Ops,Analyst,2026-02-01\n"
    preview = client.post(
        "/api/v2/employees/import/preview",
        files={"file": ("employees.csv", csv_data, "text/csv")},
    )
    assert preview.json()["valid_rows"] == 1
    imported = client.post(
        "/api/v2/employees/import",
        files={"file": ("employees.csv", csv_data, "text/csv")},
    )
    assert imported.status_code == 200
    before = len(client.get("/api/v2/employees").json())
    bad_batch = header + (
        "New User,new@acme.test,E004,employee,StrongPass123,Ops,Analyst,2026-02-01\n"
        "Duplicate,employee@acme.test,E005,employee,StrongPass123,Ops,Analyst,2026-02-01\n"
    )
    rejected_batch = client.post(
        "/api/v2/employees/import", files={"file": ("bad.csv", bad_batch, "text/csv")}
    )
    assert rejected_batch.status_code in {409, 422}
    assert len(client.get("/api/v2/employees").json()) == before

    assert bootstrap(client, slug="beta", email="hr@beta.test").status_code == 201
    assert client.get("/api/v2/employees").json()[0]["email"] == "hr@beta.test"
    assert client.get("/api/v2/leave/requests").json() == []
    use_cookie(client, employee_cookie)
    assert client.get("/api/v2/auth/me").json()["company_slug"] == "acme"


def test_leave_request_approval_balance_and_edge_cases(v2_client):
    client = v2_client
    bootstrap(client)
    hr_cookie = auth_cookie(client)
    manager = add_employee(client, name="Mona Manager", email="manager@acme.test", code="M001", role="manager")
    employee = add_employee(client, name="Esha Employee", email="employee@acme.test", code="E001", manager_employee_id=manager.json()["id"])
    login(client, "employee@acme.test")
    activate_temporary_password(client)
    employee_cookie = auth_cookie(client)
    annual = next(item for item in client.get("/api/v2/leave/types").json() if item["name"] == "Annual Leave")

    weekend = client.post("/api/v2/leave/requests", json={"leave_type_id": annual["id"], "start_date": "2026-07-18", "end_date": "2026-07-19", "reason": "Weekend"})
    assert weekend.status_code == 422
    request = client.post("/api/v2/leave/requests", json={"leave_type_id": annual["id"], "start_date": "2026-07-20", "end_date": "2026-07-21", "reason": "Family event"})
    assert request.status_code == 201
    request_id = request.json()["id"]
    overlap = client.post("/api/v2/leave/requests", json={"leave_type_id": annual["id"], "start_date": "2026-07-21", "end_date": "2026-07-22", "reason": "Overlap"})
    assert overlap.status_code == 409
    excessive = client.post("/api/v2/leave/requests", json={"leave_type_id": annual["id"], "start_date": "2026-08-03", "end_date": "2026-09-04", "reason": "Too long"})
    assert excessive.status_code == 409
    assert excessive.json()["detail"]["error_code"] == "insufficient_leave_balance"
    assert client.post(f"/api/v2/leave/requests/{request_id}/decision", json={"decision": "approved", "note": ""}).status_code == 403

    login(client, "manager@acme.test")
    activate_temporary_password(client)
    assert len(client.get("/api/v2/leave/requests").json()) == 1
    decision = client.post(f"/api/v2/leave/requests/{request_id}/decision", json={"decision": "approved", "note": "Enjoy"})
    assert decision.json()["status"] == "approved"
    assert client.post(f"/api/v2/leave/requests/{request_id}/decision", json={"decision": "approved", "note": "again"}).status_code == 200

    use_cookie(client, employee_cookie)
    balance = next(item for item in client.get("/api/v2/leave/balances").json() if item["leave_type_name"] == "Annual Leave")
    assert balance["used_days"] == 2
    assert client.post(f"/api/v2/leave/requests/{request_id}/cancel").status_code == 409
    assert client.get(f"/api/v2/leave/balances?employee_id={manager.json()['id']}").status_code == 403

    use_cookie(client, hr_cookie)
    assert client.get(f"/api/v2/leave/balances?employee_id={employee.json()['id']}").status_code == 200
    new_type = client.post("/api/v2/leave/types", json={"name": "Wellness Leave", "default_days": 2, "requires_approval": False})
    assert new_type.status_code == 201


def test_manager_and_employee_cannot_probe_unrelated_records(v2_client):
    client = v2_client
    bootstrap(client)
    first_manager = add_employee(client, name="First Manager", email="first.manager@acme.test", code="M001", role="manager").json()
    second_manager = add_employee(client, name="Second Manager", email="second.manager@acme.test", code="M002", role="manager").json()
    first_employee = add_employee(client, name="First Employee", email="first.employee@acme.test", code="E001", manager_employee_id=first_manager["id"]).json()
    add_employee(client, name="Second Employee", email="second.employee@acme.test", code="E002", manager_employee_id=second_manager["id"])

    login(client, "first.employee@acme.test")
    activate_temporary_password(client)
    first_cookie = auth_cookie(client)
    leave_type = client.get("/api/v2/leave/types").json()[0]
    request = client.post("/api/v2/leave/requests", json={"leave_type_id": leave_type["id"], "start_date": "2026-07-27", "end_date": "2026-07-27", "reason": "Personal"}).json()
    ticket = client.post("/api/v2/tickets", json={"subject": "Private question", "description": "Please contact me."}).json()
    claim = client.post(
        "/api/v2/reimbursements",
        json={
            "amount": "499.00",
            "category": "office",
            "expense_date": (date.today() - timedelta(days=1)).isoformat(),
            "description": "Keyboard",
            "receipt_reference": "receipt-499",
        },
    ).json()
    own_notification = client.get("/api/v2/notifications").json()[0]

    login(client, "second.manager@acme.test")
    activate_temporary_password(client)
    assert client.get("/api/v2/leave/requests").json() == []
    forbidden = client.post(f"/api/v2/leave/requests/{request['id']}/decision", json={"decision": "approved", "note": ""})
    assert forbidden.status_code == 403
    assert client.get("/api/v2/reimbursements").json() == []
    assert client.post(
        f"/api/v2/reimbursements/{claim['id']}/decision",
        json={"decision": "approved", "note": "Not my report"},
    ).status_code == 403

    login(client, "first.manager@acme.test")
    activate_temporary_password(client)
    assert client.get("/api/v2/reimbursements").json()[0]["id"] == claim["id"]
    approved = client.post(
        f"/api/v2/reimbursements/{claim['id']}/decision",
        json={"decision": "approved", "note": "Receipt checked"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    repeated = client.post(
        f"/api/v2/reimbursements/{claim['id']}/decision",
        json={"decision": "approved", "note": "Receipt checked again"},
    )
    assert repeated.status_code == 200
    assert repeated.json()["status"] == "approved"

    login(client, "second.employee@acme.test")
    activate_temporary_password(client)
    assert client.get("/api/v2/tickets").json() == []
    assert client.post(f"/api/v2/notifications/{own_notification['id']}/read").status_code == 404
    use_cookie(client, first_cookie)
    assert client.get("/api/v2/tickets").json()[0]["id"] == ticket["id"]
    assert client.get("/api/v2/employees").json()[0]["id"] == first_employee["id"]


def test_tickets_notifications_audit_and_read_only_assistant(v2_client):
    client = v2_client
    bootstrap(client)
    hr_cookie = auth_cookie(client)
    add_employee(client, name="Esha Employee", email="employee@acme.test", code="E001")
    login(client, "employee@acme.test")
    activate_temporary_password(client)
    employee_cookie = auth_cookie(client)
    ticket = client.post("/api/v2/tickets", json={"subject": "Payslip missing", "description": "June payslip is not visible."})
    assert ticket.status_code == 201
    assert len(client.get("/api/v2/tickets").json()) == 1
    interactive = client.post("/api/v2/assistant", json={"question": "Please create a leave request"})
    assert interactive.json()["status"] == "needs_input"
    assert interactive.json()["workflow"] == "apply_leave"
    legal = client.post("/api/v2/assistant", json={"question": "Give me legal advice"})
    assert legal.json()["status"] == "legal_advice_refused"
    assert client.post("/api/v2/assistant", json={"question": "What is my employee code?"}).json()["status"] == "answered"
    assert "No leave balances" not in client.post("/api/v2/assistant", json={"question": "How much leave balance is left?"}).json()["message"]
    privacy = client.post("/api/v2/assistant", json={"question": "What is Hema's leave balance?"})
    assert privacy.json()["status"] == "out_of_scope"

    use_cookie(client, hr_cookie)
    hr_ticket = client.get("/api/v2/tickets").json()[0]
    updated = client.patch(f"/api/v2/tickets/{hr_ticket['id']}", json={"status": "resolved", "resolution": "Payslip uploaded"})
    assert updated.json()["status"] == "resolved"
    audit_count = len(client.get("/api/v2/audit").json())
    assert client.patch(f"/api/v2/tickets/{hr_ticket['id']}", json={"status": "resolved", "resolution": "Payslip uploaded"}).status_code == 200
    assert len(client.get("/api/v2/audit").json()) == audit_count
    assert len(client.get("/api/v2/audit").json()) >= 5

    use_cookie(client, employee_cookie)
    alerts = client.get("/api/v2/notifications").json()
    resolved = next(item for item in alerts if item["title"] == "HR ticket updated")
    assert client.post(f"/api/v2/notifications/{resolved['id']}/read").status_code == 200
    assert next(item for item in client.get("/api/v2/notifications").json() if item["id"] == resolved["id"])["is_read"]


def _next_weekday() -> date:
    candidate = date.today() + timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)
    return candidate


def test_langgraph_agent_completes_leave_reimbursement_and_ticket_workflows(v2_client):
    client = v2_client
    bootstrap(client)
    hr_cookie = auth_cookie(client)
    add_employee(client, name="Esha Employee", email="employee@acme.test", code="E001")
    login(client, "employee@acme.test")
    activate_temporary_password(client)
    employee_cookie = auth_cookie(client)

    leave_start = _next_weekday()
    started = client.post("/api/v2/assistant", json={"question": "I want leave for 2 days"})
    assert started.status_code == 200
    assert started.json()["stage"] == "collecting_start_date"
    assert started.json()["controls"][0]["kind"] == "date"

    dated = client.post(
        "/api/v2/assistant",
        json={
            "question": f"Start on {leave_start.isoformat()}",
            "action": "provide_fields",
            "values": {"start_date": leave_start.isoformat()},
        },
    )
    assert dated.json()["stage"] == "selecting_leave_type"
    annual = next(
        item for item in client.get("/api/v2/leave/types").json()
        if item["name"] == "Annual Leave"
    )
    preview = client.post(
        "/api/v2/assistant",
        json={
            "question": "Annual Leave",
            "action": "provide_fields",
            "values": {"leave_type_id": annual["id"]},
        },
    )
    assert preview.json()["status"] == "confirmation_required"
    assert preview.json()["draft"]["working_days"] == 2

    submitted = client.post(
        "/api/v2/assistant",
        json={"question": "Confirm leave", "action": "confirm"},
    )
    assert submitted.json()["status"] == "action_completed"
    assert submitted.json()["action_result"]["kind"] == "leave_request"
    assert len(client.get("/api/v2/leave/requests").json()) == 1
    duplicate_confirmation = client.post(
        "/api/v2/assistant",
        json={"question": "Confirm leave", "action": "confirm"},
    )
    assert duplicate_confirmation.json()["status"] != "action_completed"
    assert duplicate_confirmation.json()["workflow"] == ""
    assert len(client.get("/api/v2/leave/requests").json()) == 1

    category = client.post(
        "/api/v2/assistant", json={"question": "Reimburse ₹1250"}
    )
    assert category.json()["stage"] == "selecting_category"
    expense_date = (date.today() - timedelta(days=1)).isoformat()
    expense_date_step = client.post(
        "/api/v2/assistant",
        json={
            "question": "Travel",
            "action": "provide_fields",
            "values": {"category": "travel"},
        },
    )
    assert expense_date_step.json()["stage"] == "collecting_expense_date"
    expense_preview = client.post(
        "/api/v2/assistant",
        json={
            "question": expense_date,
            "action": "provide_fields",
            "values": {"expense_date": expense_date},
        },
    )
    assert expense_preview.json()["status"] == "confirmation_required"
    claim = client.post(
        "/api/v2/assistant",
        json={"question": "Submit claim", "action": "confirm"},
    )
    assert claim.json()["action_result"]["kind"] == "reimbursement"
    claims = client.get("/api/v2/reimbursements").json()
    assert len(claims) == 1
    assert float(claims[0]["amount"]) == 1250

    subject = client.post(
        "/api/v2/assistant", json={"question": "Raise an HR ticket"}
    )
    assert subject.json()["stage"] == "collecting_subject"
    details = client.post(
        "/api/v2/assistant",
        json={
            "question": "Payslip correction",
            "action": "provide_fields",
            "values": {"subject": "Payslip correction"},
        },
    )
    assert details.json()["stage"] == "collecting_description"
    ticket_preview = client.post(
        "/api/v2/assistant",
        json={
            "question": "My June payslip has the wrong designation.",
            "action": "provide_fields",
            "values": {"description": "My June payslip has the wrong designation."},
        },
    )
    assert ticket_preview.json()["status"] == "confirmation_required"
    ticket = client.post(
        "/api/v2/assistant",
        json={"question": "Create ticket", "action": "confirm"},
    )
    assert ticket.json()["action_result"]["kind"] == "hr_ticket"
    assert client.get("/api/v2/tickets").json()[0]["subject"] == "Payslip correction"

    history = client.get("/api/v2/assistant/history")
    assert history.status_code == 200
    assert any(item["response"] and item["response"]["status"] == "action_completed" for item in history.json())

    use_cookie(client, hr_cookie)
    decision = client.post(
        f"/api/v2/reimbursements/{claims[0]['id']}/decision",
        json={"decision": "approved", "note": "Receipt verified"},
    )
    assert decision.json()["status"] == "approved"
    use_cookie(client, employee_cookie)
    status = client.post(
        "/api/v2/assistant", json={"question": "Show my reimbursement status"}
    )
    assert status.json()["status"] == "answered"
    assert "approved" in status.json()["message"]


def test_agent_cancel_reset_and_reimbursement_scope(v2_client):
    client = v2_client
    bootstrap(client)
    add_employee(client, name="First Employee", email="first@acme.test", code="E001")
    add_employee(client, name="Second Employee", email="second@acme.test", code="E002")

    login(client, "first@acme.test")
    activate_temporary_password(client)
    first_cookie = auth_cookie(client)
    started = client.post("/api/v2/assistant", json={"question": "Claim 500"})
    assert started.json()["workflow"] == "submit_reimbursement"
    cancelled = client.post(
        "/api/v2/assistant",
        json={"question": "Never mind", "action": "cancel"},
    )
    assert cancelled.json()["status"] == "workflow_cancelled"
    assert client.get("/api/v2/reimbursements").json() == []
    assert client.post("/api/v2/assistant/reset").status_code == 200
    assert client.get("/api/v2/assistant/history").json() == []

    invalid_payload = {
        "amount": "99.50",
        "category": "meals",
        "description": "Client meeting",
        "receipt_reference": "receipt-99",
    }
    future = client.post(
        "/api/v2/reimbursements",
        json={**invalid_payload, "expense_date": (date.today() + timedelta(days=1)).isoformat()},
    )
    assert future.status_code == 422
    assert future.json()["detail"]["error_code"] == "expense_date_in_future"
    too_old = client.post(
        "/api/v2/reimbursements",
        json={**invalid_payload, "expense_date": (date.today() - timedelta(days=366)).isoformat()},
    )
    assert too_old.status_code == 422
    assert too_old.json()["detail"]["error_code"] == "expense_too_old"
    assert client.get("/api/v2/reimbursements").json() == []

    expense_date = (date.today() - timedelta(days=1)).isoformat()
    direct = client.post(
        "/api/v2/reimbursements",
        json={
            "amount": "99.50",
            "category": "meals",
            "expense_date": expense_date,
            "description": "Client meeting",
            "receipt_reference": "receipt-99",
        },
    )
    assert direct.status_code == 201
    claim_id = direct.json()["id"]

    login(client, "second@acme.test")
    activate_temporary_password(client)
    assert client.get("/api/v2/reimbursements").json() == []
    assert client.post(f"/api/v2/reimbursements/{claim_id}/cancel").status_code == 403
    use_cookie(client, first_cookie)
    assert client.post(f"/api/v2/reimbursements/{claim_id}/cancel").json()["status"] == "cancelled"


def test_policy_upload_deduplication_and_grounded_assistant(v2_client, monkeypatch):
    client = v2_client
    bootstrap(client)

    missing = client.post("/api/v2/assistant", json={"question": "What is the travel policy?"})
    assert missing.json()["status"] == "insufficient_evidence"
    corrupt = client.post(
        "/api/v2/policies",
        files=[("files", ("broken.pdf", b"not a pdf", "application/pdf"))],
    )
    assert corrupt.status_code == 422

    def fake_index(uploads, signature, settings):
        document = PolicyDocument(
            "DOC-1",
            uploads[0].filename,
            "c" * 64,
            (PageText(3, "Employees must serve a 45 working days notice period."),),
        )
        chunk = Chunk(
            "NOTICE-1",
            "Termination: Employees must serve a 45 working days notice period.",
            "t" * 64,
            (SourceLocation("DOC-1", uploads[0].filename, 3),),
        )
        return IndexingResult(IndexedCorpus(signature, (document,), (chunk,)))

    monkeypatch.setattr("backend.v2.router.index_documents", fake_index)
    file = ("notice.pdf", b"%PDF-1.7 searchable", "application/pdf")
    too_many = client.post(
        "/api/v2/policies",
        files=[("files", (f"policy-{index}.pdf", b"%PDF", "application/pdf")) for index in range(6)],
    )
    assert too_many.status_code == 422
    uploaded = client.post("/api/v2/policies", files=[("files", file)])
    assert uploaded.status_code == 201
    assert uploaded.json()[0]["chunk_count"] == 1
    duplicate = client.post("/api/v2/policies", files=[("files", file)])
    assert len(duplicate.json()) == 1

    answer = client.post("/api/v2/assistant", json={"question": "What is my notice period?"})
    assert answer.status_code == 200
    body = answer.json()
    assert body["status"] == "answered"
    assert "45 working days" in body["claims"][0]["text"]
    assert body["claims"][0]["citations"] == ["notice.pdf, p. 3"]


def test_searchable_sample_policy_answers_with_verified_page_citation(v2_client, fake_gateway):
    client = v2_client
    bootstrap(client)
    policy_path = (
        Path(__file__).resolve().parents[1]
        / "output"
        / "pdf"
        / "AskMyPolicy-Sample-Employee-Policy.pdf"
    )
    assert len(PdfReader(policy_path).pages) == 3

    with policy_path.open("rb") as policy_file:
        uploaded = client.post(
            "/api/v2/policies",
            files=[
                (
                    "files",
                    (policy_path.name, policy_file, "application/pdf"),
                )
            ],
        )

    assert uploaded.status_code == 201
    assert uploaded.json()[0]["chunk_count"] >= 3
    answer = client.post(
        "/api/v2/assistant",
        json={"question": "What is the travel reimbursement limit?"},
    )
    assert answer.status_code == 200
    body = answer.json()
    assert body["status"] == "answered"
    claim_text = " ".join(body["claims"][0]["text"].split())
    assert "INR 2,500 per approved trip" in claim_text
    assert body["claims"][0]["citations"] == [
        "AskMyPolicy-Sample-Employee-Policy.pdf, p. 2"
    ]
    assert fake_gateway.answer_calls == []
    assert fake_gateway.audit_calls == []


def test_v2_database_failure_does_not_break_v1(monkeypatch):
    monkeypatch.setattr("backend.main.create_v2_database", lambda: (_ for _ in ()).throw(RuntimeError("offline")))
    with TestClient(create_app()) as client:
        assert client.get("/api/health").status_code == 200
        unavailable = client.get("/api/v2/health")
        assert unavailable.status_code == 503
        assert unavailable.json()["detail"]["error_code"] == "hrms_database_unavailable"
