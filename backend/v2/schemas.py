"""Validated HTTP contracts for HRMS V2."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Role = Literal["hr_admin", "manager", "employee"]


def _normalize_email(value: str) -> str:
    normalized = value.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


class BootstrapRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=160)
    company_slug: str = Field(min_length=2, max_length=80)
    full_name: str = Field(min_length=2, max_length=160)
    email: str
    password: str = Field(min_length=10, max_length=128)

    _email = field_validator("email")(_normalize_email)


class LoginRequest(BaseModel):
    company_slug: str = Field(min_length=2, max_length=80)
    email: str
    password: str = Field(min_length=1, max_length=128)

    _email = field_validator("email")(_normalize_email)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class PrincipalResponse(BaseModel):
    user_id: str
    company_id: str
    company_name: str
    company_slug: str
    employee_id: str
    employee_code: str
    full_name: str
    email: str
    role: Role
    job_title: str
    must_change_password: bool


class DashboardResponse(BaseModel):
    role: Role
    employee_count: int
    pending_leave_count: int
    open_ticket_count: int
    unread_notification_count: int
    leave_remaining: float
    pending_reimbursement_count: int = 0


class EmployeeCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str
    employee_code: str = Field(min_length=1, max_length=40)
    role: Role = "employee"
    temporary_password: str = Field(min_length=10, max_length=128)
    department: str = Field(default="", max_length=120)
    job_title: str = Field(default="", max_length=120)
    join_date: date = Field(default_factory=date.today)
    manager_employee_id: str | None = None

    _email = field_validator("email")(_normalize_email)


class EmployeeResponse(BaseModel):
    id: str
    user_id: str
    employee_code: str
    full_name: str
    email: str
    role: Role
    department: str
    job_title: str
    join_date: date
    manager_employee_id: str | None


class ImportPreviewResponse(BaseModel):
    valid_rows: int
    errors: list[str]
    rows: list[dict[str, str]]


class LeaveTypeCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    default_days: float = Field(ge=0, le=365)
    requires_approval: bool = True


class LeaveTypeResponse(BaseModel):
    id: str
    name: str
    default_days: float
    requires_approval: bool
    is_active: bool


class LeaveBalanceResponse(BaseModel):
    id: str
    employee_id: str
    leave_type_id: str
    leave_type_name: str
    year: int
    allocated_days: float
    used_days: float
    remaining_days: float


class LeaveRequestCreate(BaseModel):
    leave_type_id: str
    start_date: date
    end_date: date
    reason: str = Field(default="", max_length=1_000)


class LeaveDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=1_000)


class LeaveRequestResponse(BaseModel):
    id: str
    employee_id: str
    employee_name: str
    leave_type_id: str
    leave_type_name: str
    start_date: date
    end_date: date
    days: float
    reason: str
    status: str
    decision_note: str
    created_at: datetime


class TicketCreateRequest(BaseModel):
    subject: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=3, max_length=4_000)


class TicketUpdateRequest(BaseModel):
    status: Literal["open", "in_progress", "resolved", "closed"]
    resolution: str = Field(default="", max_length=4_000)


class TicketResponse(BaseModel):
    id: str
    employee_id: str
    employee_name: str
    subject: str
    description: str
    status: str
    resolution: str
    created_at: datetime
    updated_at: datetime


ReimbursementCategory = Literal["travel", "meals", "medical", "office", "training", "other"]


class ReimbursementCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0, le=1_000_000, max_digits=12, decimal_places=2)
    category: ReimbursementCategory
    expense_date: date
    description: str = Field(default="", max_length=2_000)
    receipt_reference: str = Field(default="", max_length=255)


class ReimbursementDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=1_000)


class ReimbursementResponse(BaseModel):
    id: str
    employee_id: str
    employee_name: str
    amount: Decimal
    category: ReimbursementCategory
    expense_date: date
    description: str
    receipt_reference: str
    status: str
    decision_note: str
    created_at: datetime


class NotificationResponse(BaseModel):
    id: str
    title: str
    message: str
    kind: str
    is_read: bool
    created_at: datetime


class AuditResponse(BaseModel):
    id: str
    action: str
    entity_type: str
    entity_id: str
    actor_name: str
    details: dict[str, object]
    created_at: datetime


class PolicyResponse(BaseModel):
    id: str
    filename: str
    content_hash: str
    chunk_count: int
    created_at: datetime


class AssistantRequest(BaseModel):
    question: str = Field(default="", max_length=2_000)
    action: Literal["provide_fields", "confirm", "edit", "cancel", "reset"] | None = None
    values: dict[str, str | int | float] = Field(default_factory=dict)


class AssistantClaimResponse(BaseModel):
    text: str
    citations: list[str] = Field(default_factory=list)
    evidence: list[dict[str, str]] = Field(default_factory=list)


class AssistantControlOption(BaseModel):
    value: str
    label: str
    description: str = ""


class AssistantControlResponse(BaseModel):
    name: str
    kind: Literal["date", "number", "text", "select", "confirmation"]
    label: str
    placeholder: str = ""
    required: bool = True
    options: list[AssistantControlOption] = Field(default_factory=list)


class AssistantActionResult(BaseModel):
    kind: str
    id: str
    status: str
    label: str


class AssistantResponse(BaseModel):
    status: str
    message: str
    claims: list[AssistantClaimResponse] = Field(default_factory=list)
    thread_id: str = ""
    workflow: str = ""
    stage: str = "idle"
    controls: list[AssistantControlResponse] = Field(default_factory=list)
    draft: dict[str, str | int | float] = Field(default_factory=dict)
    action_result: AssistantActionResult | None = None


class AssistantHistoryMessage(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    text: str
    response: AssistantResponse | None = None
    created_at: datetime


class OkResponse(BaseModel):
    ok: bool = True
    message: str = ""


class HealthResponse(BaseModel):
    ok: bool
    database: str
