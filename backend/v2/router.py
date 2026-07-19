"""Additive `/api/v2` routes for the HRMS portal."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import date
from functools import partial

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from askmypolicy.models import Chunk, IndexedCorpus, SourceLocation, UploadedDocument
from askmypolicy.errors import AppError, QuestionError
from askmypolicy.presentation import prepare_answer
from askmypolicy.rag import ask_question, index_documents
from askmypolicy.session import compute_upload_signature

from backend.dependencies import get_gateway, get_settings

from .agent import (
    assistant_history,
    handle_action_turn,
    record_knowledge_exchange,
    reset_assistant,
)
from .auth import CurrentPrincipal, DatabaseSession, Principal, V2_COOKIE, require_roles
from .models import (
    AuditEvent,
    AuthSession,
    Company,
    Department,
    Employee,
    HRTicket,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    Notification,
    PolicyChunkRecord,
    PolicyDocumentRecord,
    ReimbursementClaim,
    User,
)
from .schemas import (
    AssistantClaimResponse,
    AssistantHistoryMessage,
    AssistantRequest,
    AssistantResponse,
    AuditResponse,
    BootstrapRequest,
    ChangePasswordRequest,
    DashboardResponse,
    EmployeeCreateRequest,
    EmployeeResponse,
    HealthResponse,
    ImportPreviewResponse,
    LeaveBalanceResponse,
    LeaveDecisionRequest,
    LeaveRequestCreate,
    LeaveRequestResponse,
    LeaveTypeCreateRequest,
    LeaveTypeResponse,
    LoginRequest,
    NotificationResponse,
    OkResponse,
    PolicyResponse,
    PrincipalResponse,
    ReimbursementCreateRequest,
    ReimbursementDecisionRequest,
    ReimbursementResponse,
    TicketCreateRequest,
    TicketResponse,
    TicketUpdateRequest,
)
from .security import (
    hash_password,
    hash_session_token,
    new_session_token,
    password_is_strong,
    secure_cookie_enabled,
    session_expiry,
    session_max_age,
    verify_password,
)
from .services import (
    add_default_leave_types,
    allocate_balances,
    audit,
    cancel_leave,
    cancel_reimbursement,
    commit_or_conflict,
    create_employee_record,
    create_leave_request,
    create_reimbursement,
    create_ticket,
    decide_leave,
    decide_reimbursement,
    normalize_slug,
    notify,
    parse_employee_csv,
    problem,
)

router = APIRouter(prefix="/api/v2", tags=["HRMS V2"])
_HR_ONLY = Depends(require_roles("hr_admin"))


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        V2_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=secure_cookie_enabled(),
        max_age=session_max_age(),
        path="/",
    )


def _principal_response(db: Session, principal: Principal) -> PrincipalResponse:
    return PrincipalResponse(
        user_id=principal.user.id,
        company_id=principal.company.id,
        company_name=principal.company.name,
        company_slug=principal.company.slug,
        employee_id=principal.employee.id,
        employee_code=principal.employee.employee_code,
        full_name=principal.user.full_name,
        email=principal.user.email,
        role=principal.user.role,
        job_title=principal.employee.job_title,
        must_change_password=principal.user.must_change_password,
    )


def _create_session(db: Session, user: User, response: Response) -> None:
    token = new_session_token()
    db.add(
        AuthSession(
            company_id=user.company_id,
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=session_expiry(),
        )
    )
    _set_auth_cookie(response, token)


@router.get("/health", response_model=HealthResponse)
def health(db: DatabaseSession) -> HealthResponse:
    db.scalar(select(func.count()).select_from(Company))
    return HealthResponse(ok=True, database="connected")


@router.post("/auth/bootstrap", response_model=PrincipalResponse, status_code=201)
def bootstrap(body: BootstrapRequest, response: Response, db: DatabaseSession) -> PrincipalResponse:
    if not password_is_strong(body.password):
        raise problem(422, "weak_password", "Password must be 10–128 characters and include uppercase, lowercase, and a number.")
    slug = normalize_slug(body.company_slug)
    if db.scalar(select(Company.id).where(Company.slug == slug)):
        raise problem(409, "company_slug_taken", "That company URL is already in use.")
    company = Company(name=body.company_name.strip(), slug=slug)
    db.add(company)
    db.flush()
    user = User(
        company_id=company.id,
        email=body.email,
        full_name=body.full_name.strip(),
        role="hr_admin",
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.flush()
    employee = Employee(
        company_id=company.id,
        user_id=user.id,
        employee_code="HR-001",
        job_title="HR Administrator",
        join_date=date.today(),
    )
    db.add(employee)
    db.flush()
    leave_types = add_default_leave_types(db, company.id)
    allocate_balances(db, company.id, employee.id, leave_types)
    audit(db, company.id, user.id, "company.bootstrapped", "company", company.id)
    _create_session(db, user, response)
    commit_or_conflict(db, "That company or administrator already exists.")
    return _principal_response(db, Principal(user=user, company=company, employee=employee))


@router.post("/auth/login", response_model=PrincipalResponse)
def login(body: LoginRequest, response: Response, db: DatabaseSession) -> PrincipalResponse:
    slug = normalize_slug(body.company_slug)
    company = db.scalar(select(Company).where(Company.slug == slug, Company.is_active.is_(True)))
    user = None
    if company:
        user = db.scalar(
            select(User).where(
                User.company_id == company.id,
                User.email == body.email,
                User.is_active.is_(True),
            )
        )
    if company is None or user is None or not verify_password(body.password, user.password_hash):
        raise problem(401, "invalid_credentials", "Company, email, or password is incorrect.")
    employee = db.scalar(
        select(Employee).where(Employee.company_id == company.id, Employee.user_id == user.id)
    )
    if employee is None:
        raise problem(401, "invalid_credentials", "Company, email, or password is incorrect.")
    _create_session(db, user, response)
    audit(db, company.id, user.id, "auth.login", "user", user.id)
    db.commit()
    return _principal_response(db, Principal(user=user, company=company, employee=employee))


@router.get("/auth/me", response_model=PrincipalResponse)
def me(principal: CurrentPrincipal, db: DatabaseSession) -> PrincipalResponse:
    return _principal_response(db, principal)


@router.post("/auth/change-password", response_model=OkResponse)
def change_password(
    body: ChangePasswordRequest,
    principal: CurrentPrincipal,
    db: DatabaseSession,
) -> OkResponse:
    if not verify_password(body.current_password, principal.user.password_hash):
        raise problem(400, "incorrect_current_password", "The current password is incorrect.")
    if not password_is_strong(body.new_password):
        raise problem(422, "weak_password", "Password must be 10–128 characters and include uppercase, lowercase, and a number.")
    if verify_password(body.new_password, principal.user.password_hash):
        raise problem(422, "password_unchanged", "Choose a new password that is different from the current password.")
    principal.user.password_hash = hash_password(body.new_password)
    principal.user.must_change_password = False
    audit(db, principal.company.id, principal.user.id, "auth.password_changed", "user", principal.user.id)
    db.commit()
    return OkResponse(message="Password updated.")


@router.post("/auth/logout", response_model=OkResponse)
def logout(response: Response, principal: CurrentPrincipal, db: DatabaseSession) -> OkResponse:
    db.query(AuthSession).filter(
        AuthSession.company_id == principal.company.id,
        AuthSession.user_id == principal.user.id,
    ).delete(synchronize_session=False)
    audit(db, principal.company.id, principal.user.id, "auth.logout", "user", principal.user.id)
    db.commit()
    response.delete_cookie(V2_COOKIE, path="/")
    return OkResponse(message="Signed out.")


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(principal: CurrentPrincipal, db: DatabaseSession) -> DashboardResponse:
    company_id = principal.company.id
    employee_query = select(func.count()).select_from(Employee).where(Employee.company_id == company_id)
    leave_query = select(func.count()).select_from(LeaveRequest).where(
        LeaveRequest.company_id == company_id, LeaveRequest.status == "pending"
    )
    ticket_query = select(func.count()).select_from(HRTicket).where(
        HRTicket.company_id == company_id, HRTicket.status.in_(("open", "in_progress"))
    )
    reimbursement_query = select(func.count()).select_from(ReimbursementClaim).where(
        ReimbursementClaim.company_id == company_id,
        ReimbursementClaim.status == "pending",
    )
    if principal.role == "manager":
        report_ids = select(Employee.id).where(
            Employee.company_id == company_id,
            Employee.manager_employee_id == principal.employee.id,
        )
        employee_query = employee_query.where(Employee.manager_employee_id == principal.employee.id)
        leave_query = leave_query.where(LeaveRequest.employee_id.in_(report_ids))
        ticket_query = ticket_query.where(HRTicket.employee_id == principal.employee.id)
        reimbursement_query = reimbursement_query.where(
            ReimbursementClaim.employee_id.in_(report_ids)
        )
    elif principal.role == "employee":
        employee_query = employee_query.where(Employee.id == principal.employee.id)
        leave_query = leave_query.where(LeaveRequest.employee_id == principal.employee.id)
        ticket_query = ticket_query.where(HRTicket.employee_id == principal.employee.id)
        reimbursement_query = reimbursement_query.where(
            ReimbursementClaim.employee_id == principal.employee.id
        )
    remaining = db.scalar(
        select(func.sum(LeaveBalance.allocated_days - LeaveBalance.used_days)).where(
            LeaveBalance.company_id == company_id,
            LeaveBalance.employee_id == principal.employee.id,
            LeaveBalance.year == date.today().year,
        )
    ) or 0
    unread = db.scalar(
        select(func.count()).select_from(Notification).where(
            Notification.company_id == company_id,
            Notification.user_id == principal.user.id,
            Notification.is_read.is_(False),
        )
    ) or 0
    return DashboardResponse(
        role=principal.role,
        employee_count=db.scalar(employee_query) or 0,
        pending_leave_count=db.scalar(leave_query) or 0,
        open_ticket_count=db.scalar(ticket_query) or 0,
        unread_notification_count=unread,
        leave_remaining=float(remaining),
        pending_reimbursement_count=db.scalar(reimbursement_query) or 0,
    )


def _employee_response(db: Session, employee: Employee) -> EmployeeResponse:
    user = db.scalar(select(User).where(User.id == employee.user_id))
    department = db.scalar(select(Department).where(Department.id == employee.department_id)) if employee.department_id else None
    assert user is not None
    return EmployeeResponse(
        id=employee.id,
        user_id=user.id,
        employee_code=employee.employee_code,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        department=department.name if department else "",
        job_title=employee.job_title,
        join_date=employee.join_date,
        manager_employee_id=employee.manager_employee_id,
    )


@router.get("/employees", response_model=list[EmployeeResponse])
def list_employees(principal: CurrentPrincipal, db: DatabaseSession) -> list[EmployeeResponse]:
    query = select(Employee).where(Employee.company_id == principal.company.id)
    if principal.role == "manager":
        query = query.where(Employee.manager_employee_id == principal.employee.id)
    elif principal.role == "employee":
        query = query.where(Employee.id == principal.employee.id)
    employees = db.scalars(query.order_by(Employee.employee_code)).all()
    return [_employee_response(db, item) for item in employees]


@router.post("/employees", response_model=EmployeeResponse, status_code=201, dependencies=[_HR_ONLY])
def create_employee(body: EmployeeCreateRequest, principal: CurrentPrincipal, db: DatabaseSession) -> EmployeeResponse:
    employee = create_employee_record(db, principal.company.id, body)
    audit(db, principal.company.id, principal.user.id, "employee.created", "employee", employee.id, {"role": body.role})
    commit_or_conflict(db)
    return _employee_response(db, employee)


@router.post("/employees/import/preview", response_model=ImportPreviewResponse, dependencies=[_HR_ONLY])
async def preview_employee_import(file: UploadFile = File(...)) -> ImportPreviewResponse:
    requests, errors, rows = parse_employee_csv(await file.read())
    return ImportPreviewResponse(valid_rows=len(requests), errors=errors, rows=rows)


@router.post("/employees/import", response_model=ImportPreviewResponse, dependencies=[_HR_ONLY])
async def import_employees(file: UploadFile, principal: CurrentPrincipal, db: DatabaseSession) -> ImportPreviewResponse:
    requests, errors, rows = parse_employee_csv(await file.read())
    if errors:
        raise problem(422, "invalid_csv", "No employees were imported. " + " ".join(errors[:5]))
    incoming_emails = [item.email for item in requests]
    incoming_codes = [item.employee_code.strip().upper() for item in requests]
    if len(set(incoming_emails)) != len(incoming_emails) or len(set(incoming_codes)) != len(incoming_codes):
        raise problem(409, "duplicate_csv_rows", "The CSV contains duplicate email addresses or employee codes.")
    try:
        for item in requests:
            create_employee_record(db, principal.company.id, item)
        audit(db, principal.company.id, principal.user.id, "employee.imported", "employee", "", {"count": len(requests)})
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise problem(409, "employee_import_failed", "No employees were imported because one or more rows conflict with existing data.") from exc
    return ImportPreviewResponse(valid_rows=len(requests), errors=[], rows=rows)


@router.get("/leave/types", response_model=list[LeaveTypeResponse])
def list_leave_types(principal: CurrentPrincipal, db: DatabaseSession) -> list[LeaveTypeResponse]:
    items = db.scalars(
        select(LeaveType).where(LeaveType.company_id == principal.company.id).order_by(LeaveType.name)
    ).all()
    return [LeaveTypeResponse.model_validate({"id": i.id, "name": i.name, "default_days": i.default_days, "requires_approval": i.requires_approval, "is_active": i.is_active}) for i in items]


@router.post("/leave/types", response_model=LeaveTypeResponse, status_code=201, dependencies=[_HR_ONLY])
def create_leave_type(body: LeaveTypeCreateRequest, principal: CurrentPrincipal, db: DatabaseSession) -> LeaveTypeResponse:
    item = LeaveType(company_id=principal.company.id, **body.model_dump())
    db.add(item)
    db.flush()
    for employee_id in db.scalars(select(Employee.id).where(Employee.company_id == principal.company.id)):
        allocate_balances(db, principal.company.id, employee_id, [item])
    audit(db, principal.company.id, principal.user.id, "leave_type.created", "leave_type", item.id)
    commit_or_conflict(db, "A leave type with this name already exists.")
    return LeaveTypeResponse(id=item.id, name=item.name, default_days=item.default_days, requires_approval=item.requires_approval, is_active=item.is_active)


@router.get("/leave/balances", response_model=list[LeaveBalanceResponse])
def list_balances(principal: CurrentPrincipal, db: DatabaseSession, employee_id: str | None = Query(default=None)) -> list[LeaveBalanceResponse]:
    target = employee_id or principal.employee.id
    if target != principal.employee.id and principal.role != "hr_admin":
        raise problem(403, "forbidden", "You can view only your own leave balance.")
    employee = db.scalar(select(Employee.id).where(Employee.id == target, Employee.company_id == principal.company.id))
    if not employee:
        raise problem(404, "employee_not_found", "Employee not found.")
    rows = db.execute(
        select(LeaveBalance, LeaveType).join(LeaveType, LeaveType.id == LeaveBalance.leave_type_id).where(
            LeaveBalance.company_id == principal.company.id,
            LeaveBalance.employee_id == target,
            LeaveBalance.year == date.today().year,
        )
    ).all()
    return [LeaveBalanceResponse(id=b.id, employee_id=b.employee_id, leave_type_id=t.id, leave_type_name=t.name, year=b.year, allocated_days=b.allocated_days, used_days=b.used_days, remaining_days=b.allocated_days - b.used_days) for b, t in rows]


def _visible_leave_query(principal: Principal):
    query = select(LeaveRequest).where(LeaveRequest.company_id == principal.company.id)
    if principal.role == "employee":
        query = query.where(LeaveRequest.employee_id == principal.employee.id)
    elif principal.role == "manager":
        report_ids = select(Employee.id).where(Employee.company_id == principal.company.id, Employee.manager_employee_id == principal.employee.id)
        query = query.where((LeaveRequest.employee_id == principal.employee.id) | LeaveRequest.employee_id.in_(report_ids))
    return query


def _leave_response(db: Session, item: LeaveRequest) -> LeaveRequestResponse:
    employee = db.scalar(select(Employee).where(Employee.id == item.employee_id))
    user = db.scalar(select(User).where(User.id == employee.user_id)) if employee else None
    leave_type = db.scalar(select(LeaveType).where(LeaveType.id == item.leave_type_id))
    return LeaveRequestResponse(id=item.id, employee_id=item.employee_id, employee_name=user.full_name if user else "Employee", leave_type_id=item.leave_type_id, leave_type_name=leave_type.name if leave_type else "Leave", start_date=item.start_date, end_date=item.end_date, days=item.days, reason=item.reason, status=item.status, decision_note=item.decision_note, created_at=item.created_at)


@router.get("/leave/requests", response_model=list[LeaveRequestResponse])
def list_leave_requests(principal: CurrentPrincipal, db: DatabaseSession) -> list[LeaveRequestResponse]:
    items = db.scalars(_visible_leave_query(principal).order_by(LeaveRequest.created_at.desc())).all()
    return [_leave_response(db, item) for item in items]


@router.post("/leave/requests", response_model=LeaveRequestResponse, status_code=201)
def post_leave_request(body: LeaveRequestCreate, principal: CurrentPrincipal, db: DatabaseSession) -> LeaveRequestResponse:
    item = create_leave_request(db, principal, body)
    db.commit()
    return _leave_response(db, item)


def _scoped_leave(db: Session, principal: Principal, request_id: str) -> LeaveRequest:
    item = db.scalar(select(LeaveRequest).where(LeaveRequest.id == request_id, LeaveRequest.company_id == principal.company.id))
    if item is None:
        raise problem(404, "leave_request_not_found", "Leave request not found.")
    return item


@router.post("/leave/requests/{request_id}/cancel", response_model=LeaveRequestResponse)
def post_cancel_leave(request_id: str, principal: CurrentPrincipal, db: DatabaseSession) -> LeaveRequestResponse:
    item = cancel_leave(db, principal, _scoped_leave(db, principal, request_id))
    db.commit()
    return _leave_response(db, item)


@router.post("/leave/requests/{request_id}/decision", response_model=LeaveRequestResponse)
def post_leave_decision(request_id: str, body: LeaveDecisionRequest, principal: CurrentPrincipal, db: DatabaseSession) -> LeaveRequestResponse:
    item = decide_leave(db, principal, _scoped_leave(db, principal, request_id), body.decision, body.note)
    db.commit()
    return _leave_response(db, item)


def _ticket_response(db: Session, item: HRTicket) -> TicketResponse:
    employee = db.scalar(select(Employee).where(Employee.id == item.employee_id))
    user = db.scalar(select(User).where(User.id == employee.user_id)) if employee else None
    return TicketResponse(id=item.id, employee_id=item.employee_id, employee_name=user.full_name if user else "Employee", subject=item.subject, description=item.description, status=item.status, resolution=item.resolution, created_at=item.created_at, updated_at=item.updated_at)


@router.get("/tickets", response_model=list[TicketResponse])
def list_tickets(principal: CurrentPrincipal, db: DatabaseSession) -> list[TicketResponse]:
    query = select(HRTicket).where(HRTicket.company_id == principal.company.id)
    if principal.role != "hr_admin":
        query = query.where(HRTicket.employee_id == principal.employee.id)
    items = db.scalars(query.order_by(HRTicket.created_at.desc())).all()
    return [_ticket_response(db, item) for item in items]


@router.post("/tickets", response_model=TicketResponse, status_code=201)
def post_ticket(body: TicketCreateRequest, principal: CurrentPrincipal, db: DatabaseSession) -> TicketResponse:
    item = create_ticket(db, principal, body)
    db.commit()
    return _ticket_response(db, item)


@router.patch("/tickets/{ticket_id}", response_model=TicketResponse, dependencies=[_HR_ONLY])
def update_ticket(ticket_id: str, body: TicketUpdateRequest, principal: CurrentPrincipal, db: DatabaseSession) -> TicketResponse:
    item = db.scalar(select(HRTicket).where(HRTicket.id == ticket_id, HRTicket.company_id == principal.company.id))
    if item is None:
        raise problem(404, "ticket_not_found", "HR ticket not found.")
    if item.status == body.status and item.resolution == body.resolution.strip():
        return _ticket_response(db, item)
    if item.status == "closed":
        raise problem(409, "ticket_closed", "A closed HR ticket cannot be changed.")
    item.status = body.status
    item.resolution = body.resolution.strip()
    item.assigned_to_user_id = principal.user.id
    employee = db.scalar(select(Employee).where(Employee.id == item.employee_id))
    if employee:
        notify(db, principal.company.id, employee.user_id, "HR ticket updated", f"Your ticket '{item.subject}' is now {item.status.replace('_', ' ')}.", "ticket")
    audit(db, principal.company.id, principal.user.id, "ticket.updated", "hr_ticket", item.id, {"status": item.status})
    db.commit()
    return _ticket_response(db, item)


def _visible_reimbursement_query(principal: Principal):
    query = select(ReimbursementClaim).where(
        ReimbursementClaim.company_id == principal.company.id
    )
    if principal.role == "employee":
        query = query.where(ReimbursementClaim.employee_id == principal.employee.id)
    elif principal.role == "manager":
        report_ids = select(Employee.id).where(
            Employee.company_id == principal.company.id,
            Employee.manager_employee_id == principal.employee.id,
        )
        query = query.where(
            (ReimbursementClaim.employee_id == principal.employee.id)
            | ReimbursementClaim.employee_id.in_(report_ids)
        )
    return query


def _reimbursement_response(
    db: Session, item: ReimbursementClaim
) -> ReimbursementResponse:
    employee = db.scalar(select(Employee).where(Employee.id == item.employee_id))
    user = db.scalar(select(User).where(User.id == employee.user_id)) if employee else None
    return ReimbursementResponse(
        id=item.id,
        employee_id=item.employee_id,
        employee_name=user.full_name if user else "Employee",
        amount=item.amount,
        category=item.category,
        expense_date=item.expense_date,
        description=item.description,
        receipt_reference=item.receipt_reference,
        status=item.status,
        decision_note=item.decision_note,
        created_at=item.created_at,
    )


@router.get("/reimbursements", response_model=list[ReimbursementResponse])
def list_reimbursements(
    principal: CurrentPrincipal, db: DatabaseSession
) -> list[ReimbursementResponse]:
    items = db.scalars(
        _visible_reimbursement_query(principal).order_by(
            ReimbursementClaim.created_at.desc()
        )
    ).all()
    return [_reimbursement_response(db, item) for item in items]


@router.post("/reimbursements", response_model=ReimbursementResponse, status_code=201)
def post_reimbursement(
    body: ReimbursementCreateRequest,
    principal: CurrentPrincipal,
    db: DatabaseSession,
) -> ReimbursementResponse:
    item = create_reimbursement(db, principal, body)
    db.commit()
    return _reimbursement_response(db, item)


def _scoped_reimbursement(
    db: Session, principal: Principal, claim_id: str
) -> ReimbursementClaim:
    item = db.scalar(
        select(ReimbursementClaim).where(
            ReimbursementClaim.id == claim_id,
            ReimbursementClaim.company_id == principal.company.id,
        )
    )
    if item is None:
        raise problem(404, "reimbursement_not_found", "Reimbursement claim not found.")
    return item


@router.post(
    "/reimbursements/{claim_id}/cancel", response_model=ReimbursementResponse
)
def post_cancel_reimbursement(
    claim_id: str, principal: CurrentPrincipal, db: DatabaseSession
) -> ReimbursementResponse:
    item = cancel_reimbursement(
        db, principal, _scoped_reimbursement(db, principal, claim_id)
    )
    db.commit()
    return _reimbursement_response(db, item)


@router.post(
    "/reimbursements/{claim_id}/decision", response_model=ReimbursementResponse
)
def post_reimbursement_decision(
    claim_id: str,
    body: ReimbursementDecisionRequest,
    principal: CurrentPrincipal,
    db: DatabaseSession,
) -> ReimbursementResponse:
    item = decide_reimbursement(
        db,
        principal,
        _scoped_reimbursement(db, principal, claim_id),
        body.decision,
        body.note,
    )
    db.commit()
    return _reimbursement_response(db, item)


@router.get("/notifications", response_model=list[NotificationResponse])
def list_notifications(principal: CurrentPrincipal, db: DatabaseSession) -> list[NotificationResponse]:
    items = db.scalars(select(Notification).where(Notification.company_id == principal.company.id, Notification.user_id == principal.user.id).order_by(Notification.created_at.desc()).limit(100)).all()
    return [NotificationResponse.model_validate({"id": i.id, "title": i.title, "message": i.message, "kind": i.kind, "is_read": i.is_read, "created_at": i.created_at}) for i in items]


@router.post("/notifications/{notification_id}/read", response_model=OkResponse)
def mark_notification_read(notification_id: str, principal: CurrentPrincipal, db: DatabaseSession) -> OkResponse:
    item = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.company_id == principal.company.id, Notification.user_id == principal.user.id))
    if item is None:
        raise problem(404, "notification_not_found", "Notification not found.")
    item.is_read = True
    db.commit()
    return OkResponse(message="Notification marked as read.")


@router.get("/audit", response_model=list[AuditResponse], dependencies=[_HR_ONLY])
def list_audit(principal: CurrentPrincipal, db: DatabaseSession) -> list[AuditResponse]:
    items = db.scalars(select(AuditEvent).where(AuditEvent.company_id == principal.company.id).order_by(AuditEvent.created_at.desc()).limit(200)).all()
    users = {u.id: u.full_name for u in db.scalars(select(User).where(User.company_id == principal.company.id))}
    return [AuditResponse(id=i.id, action=i.action, entity_type=i.entity_type, entity_id=i.entity_id, actor_name=users.get(i.actor_user_id, "System"), details=json.loads(i.details_json), created_at=i.created_at) for i in items]


@router.get("/policies", response_model=list[PolicyResponse])
def list_policies(principal: CurrentPrincipal, db: DatabaseSession) -> list[PolicyResponse]:
    documents = db.scalars(select(PolicyDocumentRecord).where(PolicyDocumentRecord.company_id == principal.company.id, PolicyDocumentRecord.is_active.is_(True)).order_by(PolicyDocumentRecord.created_at.desc())).all()
    return [PolicyResponse(id=d.id, filename=d.filename, content_hash=d.content_hash, chunk_count=db.scalar(select(func.count()).select_from(PolicyChunkRecord).where(PolicyChunkRecord.document_id == d.id)) or 0, created_at=d.created_at) for d in documents]


@router.post("/policies", response_model=list[PolicyResponse], status_code=201, dependencies=[_HR_ONLY])
async def upload_policies(
    principal: CurrentPrincipal,
    db: DatabaseSession,
    files: list[UploadFile] = File(...),
    settings=Depends(get_settings),
) -> list[PolicyResponse]:
    if len(files) > settings.max_files:
        raise problem(422, "too_many_files", f"Upload no more than {settings.max_files} PDFs at a time.")
    pending_uploads: list[UploadedDocument] = []
    total_bytes = 0
    for file in files:
        data = await file.read()
        total_bytes += len(data)
        pending_uploads.append(
            UploadedDocument(
                filename=file.filename or "policy.pdf",
                mime_type=file.content_type or "",
                data=data,
            )
        )
    if total_bytes > settings.max_total_bytes:
        raise problem(422, "corpus_too_large", "The selected policy PDFs exceed the total upload limit.")
    created: list[PolicyDocumentRecord] = []
    for upload in pending_uploads:
        signature = compute_upload_signature((upload,))
        content_hash = hashlib.sha256(upload.data).hexdigest()
        if db.scalar(select(PolicyDocumentRecord.id).where(PolicyDocumentRecord.company_id == principal.company.id, PolicyDocumentRecord.content_hash == content_hash)):
            continue
        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(None, partial(index_documents, (upload,), signature, settings))
        except AppError as exc:
            raise problem(422, exc.code, exc.user_message, retryable=exc.retryable) from exc
        source_document = result.corpus.documents[0]
        record = PolicyDocumentRecord(
            company_id=principal.company.id,
            filename=source_document.filename,
            content_hash=content_hash,
        )
        db.add(record)
        db.flush()
        for chunk in result.corpus.chunks:
            page = chunk.locations[0].page_number
            db.add(PolicyChunkRecord(company_id=principal.company.id, document_id=record.id, source_id=chunk.source_id, page_number=page, text=chunk.text, text_hash=chunk.text_hash))
        created.append(record)
        audit(db, principal.company.id, principal.user.id, "policy.uploaded", "policy_document", record.id, {"filename": record.filename})
    db.commit()
    documents = created or db.scalars(select(PolicyDocumentRecord).where(PolicyDocumentRecord.company_id == principal.company.id, PolicyDocumentRecord.is_active.is_(True))).all()
    return [PolicyResponse(id=d.id, filename=d.filename, content_hash=d.content_hash, chunk_count=db.scalar(select(func.count()).select_from(PolicyChunkRecord).where(PolicyChunkRecord.document_id == d.id)) or 0, created_at=d.created_at) for d in documents]


_WRITE_WORDS = {"apply", "approve", "cancel", "change", "create", "delete", "reject", "submit", "update"}


def _local_assistant(db: Session, principal: Principal, question: str) -> AssistantResponse | None:
    lowered = question.casefold()
    words = set(re.findall(r"[\w-]+", lowered))
    other_people = db.scalars(
        select(User).where(
            User.company_id == principal.company.id,
            User.id != principal.user.id,
            User.is_active.is_(True),
        )
    )
    for other in other_people:
        full_name = other.full_name.casefold()
        first_name = full_name.split()[0] if full_name.split() else ""
        if full_name in lowered or (len(first_name) >= 3 and first_name in words):
            return AssistantResponse(
                status="out_of_scope",
                message="I can’t reveal another employee’s personal HR information. Ask about your own records or contact HR through the helpdesk.",
            )
    if words.intersection({"attorney", "court", "lawyer", "lawsuit"}) or "legal advice" in lowered:
        return AssistantResponse(
            status="legal_advice_refused",
            message="I can summarize directly supported company policy language, but I can’t provide legal advice or legal interpretation.",
        )
    if words.intersection(_WRITE_WORDS):
        return AssistantResponse(status="read_only", message="I can explain your HR information, but I can't make changes. Use the relevant portal form so the action is reviewed and audited.")
    if "leave" in lowered and any(term in lowered for term in ("balance", "remaining", "left")):
        rows = db.execute(select(LeaveBalance, LeaveType).join(LeaveType, LeaveType.id == LeaveBalance.leave_type_id).where(LeaveBalance.company_id == principal.company.id, LeaveBalance.employee_id == principal.employee.id, LeaveBalance.year == date.today().year)).all()
        text = "; ".join(f"{t.name}: {b.allocated_days - b.used_days:g} day(s) remaining" for b, t in rows) or "No leave balances are configured."
        return AssistantResponse(status="answered", message=text)
    if any(term in lowered for term in ("my profile", "my role", "job title", "employee code")):
        return AssistantResponse(status="answered", message=f"You are {principal.user.full_name} ({principal.employee.employee_code}), {principal.employee.job_title or principal.user.role.replace('_', ' ')}.")
    if "leave" in lowered and any(term in lowered for term in ("request", "status")):
        items = db.scalars(select(LeaveRequest).where(LeaveRequest.company_id == principal.company.id, LeaveRequest.employee_id == principal.employee.id).order_by(LeaveRequest.created_at.desc()).limit(3)).all()
        message = "Your recent leave requests: " + "; ".join(f"{i.start_date:%d %b}–{i.end_date:%d %b}: {i.status}" for i in items) if items else "You have no leave requests yet."
        return AssistantResponse(status="answered", message=message)
    if "ticket" in lowered and any(term in lowered for term in ("status", "open", "my")):
        items = db.scalars(select(HRTicket).where(HRTicket.company_id == principal.company.id, HRTicket.employee_id == principal.employee.id).order_by(HRTicket.created_at.desc()).limit(3)).all()
        message = "Your recent HR tickets: " + "; ".join(f"{i.subject}: {i.status.replace('_', ' ')}" for i in items) if items else "You have no HR tickets yet."
        return AssistantResponse(status="answered", message=message)
    if any(term in lowered for term in ("reimbursement", "expense", "claim")) and any(
        term in lowered for term in ("status", "open", "my", "history")
    ):
        items = db.scalars(
            select(ReimbursementClaim)
            .where(
                ReimbursementClaim.company_id == principal.company.id,
                ReimbursementClaim.employee_id == principal.employee.id,
            )
            .order_by(ReimbursementClaim.created_at.desc())
            .limit(3)
        ).all()
        message = (
            "Your recent reimbursement claims: "
            + "; ".join(
                f"₹{item.amount:,.2f} {item.category}: {item.status}"
                for item in items
            )
            if items
            else "You have no reimbursement claims yet."
        )
        return AssistantResponse(status="answered", message=message)
    return None


@router.get("/assistant/history", response_model=list[AssistantHistoryMessage])
def get_assistant_history(
    principal: CurrentPrincipal, db: DatabaseSession
) -> list[AssistantHistoryMessage]:
    return assistant_history(db, principal)


@router.post("/assistant/reset", response_model=OkResponse)
def post_assistant_reset(
    principal: CurrentPrincipal, db: DatabaseSession
) -> OkResponse:
    reset_assistant(db, principal)
    return OkResponse(message="Assistant conversation cleared.")


@router.post("/assistant", response_model=AssistantResponse)
async def assistant(body: AssistantRequest, principal: CurrentPrincipal, db: DatabaseSession, settings=Depends(get_settings), gateway=Depends(get_gateway)) -> AssistantResponse:
    workflow_response = handle_action_turn(db, principal, body)
    if workflow_response is not None:
        return workflow_response
    local = _local_assistant(db, principal, body.question)
    if local:
        audit(db, principal.company.id, principal.user.id, "assistant.queried", "assistant", "", {"intent": local.status})
        record_knowledge_exchange(db, principal, body.question, local)
        db.commit()
        return local
    rows = db.execute(select(PolicyChunkRecord, PolicyDocumentRecord).join(PolicyDocumentRecord, PolicyDocumentRecord.id == PolicyChunkRecord.document_id).where(PolicyChunkRecord.company_id == principal.company.id, PolicyDocumentRecord.is_active.is_(True))).all()
    if not rows:
        response = AssistantResponse(status="insufficient_evidence", message="I couldn't find a company policy document to support an answer. Ask HR to upload the relevant policy.")
        record_knowledge_exchange(db, principal, body.question, response)
        db.commit()
        return response
    chunks = tuple(Chunk(source_id=c.source_id, text=c.text, text_hash=c.text_hash, locations=(SourceLocation(document_id=d.id, filename=d.filename, page_number=c.page_number),)) for c, d in rows)
    corpus = IndexedCorpus(signature=principal.company.id, documents=(), chunks=chunks)
    loop = asyncio.get_running_loop()
    try:
        answer = await loop.run_in_executor(None, partial(ask_question, corpus, body.question, (), gateway, settings))
    except QuestionError as exc:
        raise problem(422, exc.code, exc.user_message, retryable=exc.retryable) from exc
    except AppError as exc:
        raise problem(502, exc.code, exc.user_message, retryable=exc.retryable) from exc
    rendered = prepare_answer(answer)
    response = AssistantResponse(status=rendered.status, message=rendered.message, claims=[AssistantClaimResponse(text=claim.text, citations=list(claim.citations), evidence=[{"label": e.label, "text": e.text} for e in claim.evidence]) for claim in rendered.claims])
    audit(db, principal.company.id, principal.user.id, "assistant.queried", "assistant", "", {"status": response.status})
    record_knowledge_exchange(db, principal, body.question, response)
    db.commit()
    return response
