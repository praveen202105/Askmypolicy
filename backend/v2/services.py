"""Transactional HRMS business rules shared by thin API routes."""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import Principal
from .models import (
    AuditEvent,
    Company,
    Department,
    Employee,
    HRTicket,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    Notification,
    ReimbursementClaim,
    User,
    utcnow,
)
from .schemas import (
    EmployeeCreateRequest,
    LeaveRequestCreate,
    ReimbursementCreateRequest,
    TicketCreateRequest,
)
from .security import hash_password, password_is_strong


def problem(status: int, code: str, message: str, *, retryable: bool = False) -> HTTPException:
    return HTTPException(
        status_code=status,
        detail={"error_code": code, "message": message, "retryable": retryable},
    )


def normalize_slug(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.strip().casefold()).strip("-")
    if len(normalized) < 2:
        raise problem(422, "invalid_company_slug", "Use at least two letters or numbers for the company URL.")
    return normalized[:80]


def audit(
    db: Session,
    company_id: str,
    actor_user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, object] | None = None,
) -> None:
    db.add(
        AuditEvent(
            company_id=company_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=json.dumps(details or {}, ensure_ascii=False, sort_keys=True),
        )
    )


def notify(
    db: Session,
    company_id: str,
    user_id: str,
    title: str,
    message: str,
    kind: str,
) -> None:
    db.add(
        Notification(
            company_id=company_id,
            user_id=user_id,
            title=title,
            message=message,
            kind=kind,
        )
    )


def ensure_department(db: Session, company_id: str, name: str) -> Department | None:
    cleaned = name.strip()
    if not cleaned:
        return None
    existing = db.scalar(
        select(Department).where(
            Department.company_id == company_id,
            func.lower(Department.name) == cleaned.casefold(),
        )
    )
    if existing:
        return existing
    department = Department(company_id=company_id, name=cleaned)
    db.add(department)
    db.flush()
    return department


def add_default_leave_types(db: Session, company_id: str) -> list[LeaveType]:
    types = [
        LeaveType(company_id=company_id, name="Annual Leave", default_days=18),
        LeaveType(company_id=company_id, name="Sick Leave", default_days=10),
    ]
    db.add_all(types)
    db.flush()
    return types


def allocate_balances(
    db: Session, company_id: str, employee_id: str, leave_types: list[LeaveType] | None = None
) -> None:
    active = leave_types or list(
        db.scalars(
            select(LeaveType).where(
                LeaveType.company_id == company_id, LeaveType.is_active.is_(True)
            )
        )
    )
    current_year = date.today().year
    for leave_type in active:
        db.add(
            LeaveBalance(
                company_id=company_id,
                employee_id=employee_id,
                leave_type_id=leave_type.id,
                year=current_year,
                allocated_days=leave_type.default_days,
            )
        )


def _validate_manager(db: Session, company_id: str, manager_id: str | None) -> None:
    if not manager_id:
        return
    manager = db.scalar(
        select(Employee).where(
            Employee.id == manager_id, Employee.company_id == company_id
        )
    )
    if manager is None:
        raise problem(422, "invalid_manager", "The selected manager does not belong to this company.")
    manager_user = db.scalar(
        select(User).where(User.id == manager.user_id, User.company_id == company_id)
    )
    if manager_user is None or manager_user.role not in {"manager", "hr_admin"}:
        raise problem(422, "invalid_manager_role", "Select an employee with the Manager or HR admin role.")


def create_employee_record(
    db: Session,
    company_id: str,
    body: EmployeeCreateRequest,
    *,
    must_change_password: bool = True,
) -> Employee:
    manager_employee_id = body.manager_employee_id or None
    if not password_is_strong(body.temporary_password):
        raise problem(
            422,
            "weak_password",
            "Password must be 10–128 characters and include uppercase, lowercase, and a number.",
        )
    _validate_manager(db, company_id, manager_employee_id)
    if db.scalar(
        select(User.id).where(User.company_id == company_id, User.email == body.email)
    ):
        raise problem(409, "duplicate_email", "An employee with this email already exists.")
    code = body.employee_code.strip().upper()
    if db.scalar(
        select(Employee.id).where(
            Employee.company_id == company_id, Employee.employee_code == code
        )
    ):
        raise problem(409, "duplicate_employee_code", "This employee code is already in use.")
    department = ensure_department(db, company_id, body.department)
    user = User(
        company_id=company_id,
        email=body.email,
        full_name=body.full_name.strip(),
        role=body.role,
        password_hash=hash_password(body.temporary_password),
        must_change_password=must_change_password,
    )
    db.add(user)
    db.flush()
    employee = Employee(
        company_id=company_id,
        user_id=user.id,
        employee_code=code,
        department_id=department.id if department else None,
        manager_employee_id=manager_employee_id,
        job_title=body.job_title.strip(),
        join_date=body.join_date,
    )
    db.add(employee)
    db.flush()
    allocate_balances(db, company_id, employee.id)
    notify(
        db,
        company_id,
        user.id,
        "Welcome to your HR workspace",
        "Your employee profile and leave balances are ready. Change your temporary password when you first sign in.",
        "account",
    )
    return employee


CSV_COLUMNS = {
    "full_name",
    "email",
    "employee_code",
    "role",
    "temporary_password",
    "department",
    "job_title",
    "join_date",
}


def parse_employee_csv(data: bytes) -> tuple[list[EmployeeCreateRequest], list[str], list[dict[str, str]]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], ["CSV must be UTF-8 encoded."], []
    reader = csv.DictReader(io.StringIO(text))
    headers = {str(item).strip() for item in (reader.fieldnames or [])}
    missing = sorted(CSV_COLUMNS - headers)
    if missing:
        return [], [f"Missing columns: {', '.join(missing)}."], []
    requests: list[EmployeeCreateRequest] = []
    errors: list[str] = []
    rows: list[dict[str, str]] = []
    for index, raw in enumerate(reader, start=2):
        row = {str(key).strip(): (value or "").strip() for key, value in raw.items()}
        try:
            payload = EmployeeCreateRequest.model_validate(row)
            if not password_is_strong(payload.temporary_password):
                raise ValueError("password is not strong enough")
            requests.append(payload)
            rows.append({key: row.get(key, "") for key in sorted(CSV_COLUMNS)})
        except Exception as exc:
            errors.append(f"Row {index}: {str(exc).splitlines()[0]}")
    if not rows and not errors:
        errors.append("The CSV has no employee rows.")
    emails = [item.email for item in requests]
    codes = [item.employee_code.strip().upper() for item in requests]
    if len(set(emails)) != len(emails):
        errors.append("The CSV contains duplicate email addresses.")
    if len(set(codes)) != len(codes):
        errors.append("The CSV contains duplicate employee codes.")
    return requests, errors, rows


def working_days(start: date, end: date) -> int:
    if end < start:
        raise problem(422, "invalid_date_range", "End date must be on or after start date.")
    count = 0
    cursor = start
    while cursor <= end:
        if cursor.weekday() < 5:
            count += 1
        cursor += timedelta(days=1)
    if count == 0:
        raise problem(422, "no_working_days", "Select a date range containing at least one weekday.")
    return count


def create_leave_request(
    db: Session, principal: Principal, body: LeaveRequestCreate
) -> LeaveRequest:
    days = working_days(body.start_date, body.end_date)
    if body.start_date < date.today():
        raise problem(422, "leave_date_in_past", "Leave cannot start in the past.")
    leave_type = db.scalar(
        select(LeaveType).where(
            LeaveType.id == body.leave_type_id,
            LeaveType.company_id == principal.company.id,
            LeaveType.is_active.is_(True),
        )
    )
    if leave_type is None:
        raise problem(404, "leave_type_not_found", "The selected leave type is unavailable.")
    balance = db.scalar(
        select(LeaveBalance).where(
            LeaveBalance.company_id == principal.company.id,
            LeaveBalance.employee_id == principal.employee.id,
            LeaveBalance.leave_type_id == leave_type.id,
            LeaveBalance.year == body.start_date.year,
        )
    )
    if balance is None:
        raise problem(409, "leave_balance_missing", "No leave balance is configured for that year.")
    if balance.allocated_days - balance.used_days < days:
        raise problem(409, "insufficient_leave_balance", "You do not have enough leave balance for these dates.")
    overlap = db.scalar(
        select(LeaveRequest.id).where(
            LeaveRequest.company_id == principal.company.id,
            LeaveRequest.employee_id == principal.employee.id,
            LeaveRequest.status.in_(("pending", "approved")),
            LeaveRequest.start_date <= body.end_date,
            LeaveRequest.end_date >= body.start_date,
        )
    )
    if overlap:
        raise problem(409, "overlapping_leave", "These dates overlap an existing pending or approved leave request.")
    request = LeaveRequest(
        company_id=principal.company.id,
        employee_id=principal.employee.id,
        leave_type_id=leave_type.id,
        start_date=body.start_date,
        end_date=body.end_date,
        days=float(days),
        reason=body.reason.strip(),
        status="pending" if leave_type.requires_approval else "approved",
    )
    db.add(request)
    db.flush()
    if not leave_type.requires_approval:
        balance.used_days += days
    approver_ids = list(
        db.scalars(
            select(User.id)
            .join(Employee, Employee.user_id == User.id)
            .where(
                User.company_id == principal.company.id,
                or_(
                    User.role == "hr_admin",
                    Employee.id == principal.employee.manager_employee_id,
                ),
            )
        )
    )
    for user_id in set(approver_ids):
        notify(
            db,
            principal.company.id,
            user_id,
            "Leave request submitted",
            f"{principal.user.full_name} requested {days} day(s) of {leave_type.name}.",
            "leave",
        )
    audit(db, principal.company.id, principal.user.id, "leave.requested", "leave_request", request.id, {"days": days})
    return request


def can_decide_leave(db: Session, principal: Principal, request: LeaveRequest) -> bool:
    if principal.role == "hr_admin":
        return True
    if principal.role != "manager":
        return False
    employee = db.scalar(
        select(Employee).where(
            Employee.id == request.employee_id,
            Employee.company_id == principal.company.id,
        )
    )
    return bool(employee and employee.manager_employee_id == principal.employee.id)


def decide_leave(
    db: Session, principal: Principal, request: LeaveRequest, decision: str, note: str
) -> LeaveRequest:
    if not can_decide_leave(db, principal, request):
        raise problem(403, "forbidden", "Only the employee's manager or HR can decide this request.")
    if request.status != "pending":
        if request.status == decision:
            return request
        raise problem(409, "leave_already_decided", "This leave request has already been decided.")
    claimed = db.execute(
        update(LeaveRequest)
        .where(LeaveRequest.id == request.id, LeaveRequest.status == "pending")
        .values(
            status=decision,
            decided_by_user_id=principal.user.id,
            decided_at=utcnow(),
            decision_note=note.strip(),
        )
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.refresh(request)
        if request.status == decision:
            return request
        raise problem(409, "leave_already_decided", "This leave request has already been decided.")
    if decision == "approved":
        balance = db.scalar(
            select(LeaveBalance).where(
                LeaveBalance.company_id == principal.company.id,
                LeaveBalance.employee_id == request.employee_id,
                LeaveBalance.leave_type_id == request.leave_type_id,
                LeaveBalance.year == request.start_date.year,
            )
        )
        if balance is None or balance.allocated_days - balance.used_days < request.days:
            raise problem(409, "insufficient_leave_balance", "The employee no longer has enough leave balance.")
        balance.used_days += request.days
    request.status = decision
    request.decided_by_user_id = principal.user.id
    request.decided_at = utcnow()
    request.decision_note = note.strip()
    employee = db.scalar(select(Employee).where(Employee.id == request.employee_id))
    if employee:
        notify(db, principal.company.id, employee.user_id, f"Leave {decision}", f"Your leave request was {decision}.", "leave")
    audit(db, principal.company.id, principal.user.id, f"leave.{decision}", "leave_request", request.id)
    return request


def cancel_leave(db: Session, principal: Principal, request: LeaveRequest) -> LeaveRequest:
    if request.employee_id != principal.employee.id:
        raise problem(403, "forbidden", "You can cancel only your own leave request.")
    if request.status != "pending":
        raise problem(409, "leave_not_cancellable", "Only pending leave requests can be cancelled.")
    request.status = "cancelled"
    audit(db, principal.company.id, principal.user.id, "leave.cancelled", "leave_request", request.id)
    return request


def create_ticket(db: Session, principal: Principal, body: TicketCreateRequest) -> HRTicket:
    ticket = HRTicket(
        company_id=principal.company.id,
        employee_id=principal.employee.id,
        subject=body.subject.strip(),
        description=body.description.strip(),
    )
    db.add(ticket)
    db.flush()
    hr_users = db.scalars(
        select(User).where(User.company_id == principal.company.id, User.role == "hr_admin")
    )
    for user in hr_users:
        notify(db, principal.company.id, user.id, "New HR ticket", body.subject.strip(), "ticket")
    audit(db, principal.company.id, principal.user.id, "ticket.created", "hr_ticket", ticket.id)
    return ticket


def create_reimbursement(
    db: Session, principal: Principal, body: ReimbursementCreateRequest
) -> ReimbursementClaim:
    if body.expense_date > date.today():
        raise problem(422, "expense_date_in_future", "Expense date cannot be in the future.")
    if body.expense_date < date.today() - timedelta(days=365):
        raise problem(422, "expense_too_old", "Expenses older than one year cannot be submitted here.")
    claim = ReimbursementClaim(
        company_id=principal.company.id,
        employee_id=principal.employee.id,
        amount=Decimal(body.amount).quantize(Decimal("0.01")),
        category=body.category,
        expense_date=body.expense_date,
        description=body.description.strip(),
        receipt_reference=body.receipt_reference.strip(),
    )
    db.add(claim)
    db.flush()
    approver_ids = list(
        db.scalars(
            select(User.id)
            .join(Employee, Employee.user_id == User.id)
            .where(
                User.company_id == principal.company.id,
                or_(
                    User.role == "hr_admin",
                    Employee.id == principal.employee.manager_employee_id,
                ),
            )
        )
    )
    for user_id in set(approver_ids):
        notify(
            db,
            principal.company.id,
            user_id,
            "Reimbursement submitted",
            f"{principal.user.full_name} submitted a {body.category} claim for ₹{claim.amount:,.2f}.",
            "reimbursement",
        )
    audit(
        db,
        principal.company.id,
        principal.user.id,
        "reimbursement.submitted",
        "reimbursement",
        claim.id,
        {"amount": str(claim.amount), "category": claim.category},
    )
    return claim


def can_decide_reimbursement(
    db: Session, principal: Principal, claim: ReimbursementClaim
) -> bool:
    if principal.role == "hr_admin":
        return True
    if principal.role != "manager":
        return False
    employee = db.scalar(
        select(Employee).where(
            Employee.id == claim.employee_id,
            Employee.company_id == principal.company.id,
        )
    )
    return bool(employee and employee.manager_employee_id == principal.employee.id)


def decide_reimbursement(
    db: Session,
    principal: Principal,
    claim: ReimbursementClaim,
    decision: str,
    note: str,
) -> ReimbursementClaim:
    if not can_decide_reimbursement(db, principal, claim):
        raise problem(403, "forbidden", "Only the employee's manager or HR can decide this claim.")
    if claim.status != "pending":
        if claim.status == decision:
            return claim
        raise problem(409, "reimbursement_already_decided", "This claim has already been decided.")
    claimed = db.execute(
        update(ReimbursementClaim)
        .where(ReimbursementClaim.id == claim.id, ReimbursementClaim.status == "pending")
        .values(
            status=decision,
            decided_by_user_id=principal.user.id,
            decided_at=utcnow(),
            decision_note=note.strip(),
        )
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.refresh(claim)
        if claim.status == decision:
            return claim
        raise problem(409, "reimbursement_already_decided", "This claim has already been decided.")
    claim.status = decision
    claim.decided_by_user_id = principal.user.id
    claim.decided_at = utcnow()
    claim.decision_note = note.strip()
    employee = db.scalar(select(Employee).where(Employee.id == claim.employee_id))
    if employee:
        notify(
            db,
            principal.company.id,
            employee.user_id,
            f"Reimbursement {decision}",
            f"Your ₹{claim.amount:,.2f} reimbursement claim was {decision}.",
            "reimbursement",
        )
    audit(
        db,
        principal.company.id,
        principal.user.id,
        f"reimbursement.{decision}",
        "reimbursement",
        claim.id,
    )
    return claim


def cancel_reimbursement(
    db: Session, principal: Principal, claim: ReimbursementClaim
) -> ReimbursementClaim:
    if claim.employee_id != principal.employee.id:
        raise problem(403, "forbidden", "You can cancel only your own reimbursement claim.")
    if claim.status != "pending":
        raise problem(409, "reimbursement_not_cancellable", "Only pending claims can be cancelled.")
    claim.status = "cancelled"
    audit(
        db,
        principal.company.id,
        principal.user.id,
        "reimbursement.cancelled",
        "reimbursement",
        claim.id,
    )
    return claim


def commit_or_conflict(db: Session, message: str = "This record already exists.") -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise problem(409, "duplicate_record", message) from exc
