"""LangGraph orchestration for safe, conversational employee actions.

The graph decides what information is missing and when a draft is ready.  It
never writes directly to the database.  Confirmed actions are dispatched to the
same transactional service functions used by the normal HTTP forms.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .auth import Principal
from .models import (
    AgentMessage,
    AgentThread,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    ReimbursementClaim,
)
from .schemas import (
    AssistantActionResult,
    AssistantControlOption,
    AssistantControlResponse,
    AssistantHistoryMessage,
    AssistantRequest,
    AssistantResponse,
    LeaveRequestCreate,
    ReimbursementCreateRequest,
    TicketCreateRequest,
)
from .services import (
    audit,
    cancel_leave,
    cancel_reimbursement,
    create_leave_request,
    create_reimbursement,
    create_ticket,
    problem,
)


WorkflowName = Literal[
    "apply_leave",
    "cancel_leave",
    "submit_reimbursement",
    "cancel_reimbursement",
    "create_hr_ticket",
]


class WorkflowState(TypedDict, total=False):
    question: str
    action: str
    values: dict[str, str | int | float]
    workflow: str
    stage: str
    slots: dict[str, str | int | float]
    context: dict[str, Any]
    route: str
    response: dict[str, Any]
    execute: dict[str, Any]


_REIMBURSEMENT_CATEGORIES = (
    ("travel", "Travel", "Cab, fuel, flights, or local transport"),
    ("meals", "Meals", "Approved business meals"),
    ("medical", "Medical", "Eligible medical expenses"),
    ("office", "Office", "Work supplies or equipment"),
    ("training", "Training", "Courses and certifications"),
    ("other", "Other", "Another approved business expense"),
)


def _control(
    name: str,
    kind: str,
    label: str,
    *,
    placeholder: str = "",
    required: bool = True,
    options: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    return AssistantControlResponse(
        name=name,
        kind=kind,
        label=label,
        placeholder=placeholder,
        required=required,
        options=[AssistantControlOption(**item) for item in options or []],
    ).model_dump(mode="json")


def _reply(
    status: str,
    message: str,
    workflow: str,
    stage: str,
    *,
    controls: list[dict[str, Any]] | None = None,
    draft: dict[str, str | int | float] | None = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "message": message,
        "workflow": workflow,
        "stage": stage,
        "controls": controls or [],
        "draft": draft or {},
    }


def _parse_date(value: object) -> date | None:
    if not value:
        return None
    text = str(value).strip().casefold()
    if text == "today":
        return date.today()
    if text == "tomorrow":
        return date.today() + timedelta(days=1)
    for pattern, order in (
        (r"\b(\d{4})-(\d{2})-(\d{2})\b", "ymd"),
        (r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", "dmy"),
    ):
        match = re.search(pattern, text)
        if not match:
            continue
        parts = [int(item) for item in match.groups()]
        try:
            return date(parts[0], parts[1], parts[2]) if order == "ymd" else date(parts[2], parts[1], parts[0])
        except ValueError:
            return None
    return None


def _parse_duration(text: str) -> int | None:
    match = re.search(r"\b(\d{1,2})\s*(?:working\s*)?days?\b", text.casefold())
    return int(match.group(1)) if match else None


def _parse_amount(text: str) -> Decimal | None:
    cleaned = text.casefold().replace(",", "")
    match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)", cleaned)
    if not match:
        return None
    try:
        return Decimal(match.group(1)).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _working_days(start: date, end: date) -> int:
    if end < start:
        return 0
    return sum(1 for offset in range((end - start).days + 1) if (start + timedelta(days=offset)).weekday() < 5)


def _end_for_duration(start: date, duration: int) -> date | None:
    if duration < 1 or duration > 30 or start.weekday() >= 5:
        return None
    cursor = start
    remaining = duration
    while remaining > 0:
        if cursor.weekday() < 5:
            remaining -= 1
        if remaining:
            cursor += timedelta(days=1)
    return cursor


def _display_date(value: date) -> str:
    return value.strftime("%d %b %Y")


def _detect_node(state: WorkflowState) -> dict[str, Any]:
    current = state.get("workflow", "")
    action = state.get("action", "")
    lowered = state.get("question", "").strip().casefold()
    if action == "reset":
        return {"route": "reset"}
    if not action and (
        any(term in lowered for term in ("legal advice", "lawyer", "attorney", "lawsuit"))
        or any(term in lowered for term in ("my profile", "my role", "job title", "employee code"))
        or (
            any(term in lowered for term in ("status", "balance", "remaining", "history"))
            and any(term in lowered for term in ("leave", "ticket", "claim", "expense", "reimbursement"))
        )
    ):
        return {"route": "knowledge"}
    if current:
        return {"route": current}
    if action in {"provide_fields", "confirm", "edit", "cancel"}:
        return {"route": "orphan_action"}

    leave_words = ("leave", "time off", "chutti", "holiday")
    reimbursement_words = ("reimburse", "reimbursement", "expense", "claim", "kharcha")
    ticket_words = ("ticket", "helpdesk", "hr help", "hr issue", "problem", "issue")
    status_words = ("status", "balance", "remaining", "left", "show", "list", "history")
    wants_cancel = any(word in lowered for word in ("cancel", "withdraw"))

    # Topic words alone are questions, not permission to mutate HR records.  An
    # employee asking "leave?" or "what is the reimbursement limit?" should be
    # sent to grounded policy retrieval.  Start a workflow only when the user
    # expresses an action (or supplies the compact amount/duration shorthand the
    # interactive assistant advertises).
    wants_leave_action = bool(
        re.search(r"\b(?:apply|book|request|take|want|need)\b", lowered)
        or _parse_duration(lowered)
    )
    wants_reimbursement_action = bool(
        re.search(r"\b(?:reimburse|claim|file|submit|create)\b", lowered)
        or "reimburse me" in lowered
    )
    wants_ticket_action = bool(
        re.search(r"\b(?:raise|create|open|submit|want|need)\b", lowered)
    )

    if any(word in lowered for word in leave_words) and wants_cancel:
        return {"route": "cancel_leave", "workflow": "cancel_leave", "stage": "collecting", "slots": {}}
    if any(word in lowered for word in reimbursement_words) and wants_cancel:
        return {"route": "cancel_reimbursement", "workflow": "cancel_reimbursement", "stage": "collecting", "slots": {}}
    if (
        any(word in lowered for word in leave_words)
        and wants_leave_action
        and not any(word in lowered for word in status_words)
    ):
        duration = _parse_duration(lowered)
        slots: dict[str, str | int | float] = {}
        if duration:
            slots["duration"] = duration
        return {"route": "apply_leave", "workflow": "apply_leave", "stage": "collecting", "slots": slots}
    if (
        any(word in lowered for word in reimbursement_words)
        and wants_reimbursement_action
        and not any(word in lowered for word in status_words)
    ):
        amount = _parse_amount(lowered)
        slots = {"amount": float(amount)} if amount else {}
        return {"route": "submit_reimbursement", "workflow": "submit_reimbursement", "stage": "collecting", "slots": slots}
    if (
        any(word in lowered for word in ticket_words)
        and wants_ticket_action
        and not any(word in lowered for word in status_words)
    ):
        return {"route": "create_hr_ticket", "workflow": "create_hr_ticket", "stage": "collecting", "slots": {}}
    return {"route": "knowledge"}


def _abort_if_requested(state: WorkflowState) -> dict[str, Any] | None:
    if state.get("action") != "cancel":
        return None
    return {
        "workflow": "",
        "stage": "idle",
        "slots": {},
        "response": _reply("workflow_cancelled", "Okay — I discarded that draft. What would you like to do next?", "", "idle"),
    }


def _merge_values(state: WorkflowState) -> dict[str, str | int | float]:
    slots = dict(state.get("slots") or {})
    if state.get("action") in {"provide_fields", "edit"}:
        slots.update({key: value for key, value in (state.get("values") or {}).items() if value not in (None, "")})
    return slots


def _leave_node(state: WorkflowState) -> dict[str, Any]:
    aborted = _abort_if_requested(state)
    if aborted:
        return aborted
    slots = _merge_values(state)
    question = state.get("question", "")
    if "duration" not in slots:
        duration = _parse_duration(question)
        if duration:
            slots["duration"] = duration
    if "start_date" not in slots:
        parsed = _parse_date((state.get("values") or {}).get("start_date") or question)
        if parsed:
            slots["start_date"] = parsed.isoformat()
    if "end_date" not in slots:
        parsed_end = _parse_date((state.get("values") or {}).get("end_date"))
        if parsed_end:
            slots["end_date"] = parsed_end.isoformat()

    duration = int(slots.get("duration", 0) or 0)
    start = _parse_date(slots.get("start_date"))
    end = _parse_date(slots.get("end_date"))
    if start and duration and not end:
        calculated = _end_for_duration(start, duration)
        if calculated:
            end = calculated
            slots["end_date"] = end.isoformat()
    if start and end and not duration:
        duration = _working_days(start, end)
        if duration:
            slots["duration"] = duration

    if not duration or duration > 30:
        return {
            "slots": slots,
            "stage": "collecting_duration",
            "response": _reply(
                "needs_input",
                "How many working days of leave do you need?",
                "apply_leave",
                "collecting_duration",
                controls=[_control("duration", "number", "Number of working days", placeholder="2")],
            ),
        }
    if not start or start < date.today() or start.weekday() >= 5:
        message = "Choose the first working day of your leave."
        if start and start < date.today():
            message = "Leave cannot start in the past. Please choose a future working day."
        elif start and start.weekday() >= 5:
            message = "That date is a weekend. Please choose a working day."
        return {
            "slots": {key: value for key, value in slots.items() if key not in {"start_date", "end_date"}},
            "stage": "collecting_start_date",
            "response": _reply(
                "needs_input",
                message,
                "apply_leave",
                "collecting_start_date",
                controls=[_control("start_date", "date", "Leave start date")],
                draft={"duration": duration},
            ),
        }
    if not end:
        return {
            "slots": slots,
            "stage": "collecting_end_date",
            "response": _reply(
                "needs_input",
                "What is the last date of your leave?",
                "apply_leave",
                "collecting_end_date",
                controls=[_control("end_date", "date", "Leave end date")],
            ),
        }

    leave_types = state.get("context", {}).get("leave_types", [])
    selected = str(slots.get("leave_type_id", ""))
    if not selected:
        lowered = question.casefold()
        for item in leave_types:
            if item["name"].casefold() in lowered:
                selected = item["id"]
                slots["leave_type_id"] = selected
                break
    selected_type = next((item for item in leave_types if item["id"] == selected), None)
    if selected_type is None:
        options = [
            {
                "value": item["id"],
                "label": item["name"],
                "description": f"{item['remaining']:g} day(s) available",
            }
            for item in leave_types
        ]
        if not options:
            return {
                "workflow": "",
                "stage": "idle",
                "slots": {},
                "response": _reply("unavailable", "No active leave balance is configured. Please contact HR.", "", "idle"),
            }
        return {
            "slots": slots,
            "stage": "selecting_leave_type",
            "response": _reply(
                "needs_input",
                f"I calculated {duration} working day(s), {_display_date(start)} to {_display_date(end)}. Which leave type should I use?",
                "apply_leave",
                "selecting_leave_type",
                controls=[_control("leave_type_id", "select", "Leave type", options=options)],
                draft={"start_date": start.isoformat(), "end_date": end.isoformat(), "duration": duration},
            ),
        }

    if state.get("action") == "confirm" and state.get("stage") == "awaiting_confirmation":
        return {
            "slots": slots,
            "execute": {
                "operation": "apply_leave",
                "payload": {
                    "leave_type_id": selected_type["id"],
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "reason": str(slots.get("reason", "")),
                },
            },
        }
    if state.get("action") == "edit":
        slots = {"duration": duration}
        return {
            "slots": slots,
            "stage": "collecting_start_date",
            "response": _reply(
                "needs_input",
                "No problem. Choose a new start date.",
                "apply_leave",
                "collecting_start_date",
                controls=[_control("start_date", "date", "Leave start date")],
            ),
        }

    remaining_after = float(selected_type["remaining"]) - duration
    draft = {
        "leave_type": selected_type["name"],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "working_days": duration,
        "balance_after": max(remaining_after, 0),
    }
    return {
        "slots": slots,
        "stage": "awaiting_confirmation",
        "response": _reply(
            "confirmation_required",
            f"Ready to submit {duration} working day(s) of {selected_type['name']} from {_display_date(start)} to {_display_date(end)}. Your projected balance will be {remaining_after:g} day(s).",
            "apply_leave",
            "awaiting_confirmation",
            controls=[_control("confirmation", "confirmation", "Submit this leave request?")],
            draft=draft,
        ),
    }


def _reimbursement_node(state: WorkflowState) -> dict[str, Any]:
    aborted = _abort_if_requested(state)
    if aborted:
        return aborted
    slots = _merge_values(state)
    question = state.get("question", "")
    if "amount" not in slots:
        amount = _parse_amount(question)
        if amount:
            slots["amount"] = float(amount)
    try:
        amount_value = Decimal(str(slots.get("amount", "0"))).quantize(Decimal("0.01"))
    except InvalidOperation:
        amount_value = Decimal("0")
    if amount_value <= 0 or amount_value > Decimal("1000000"):
        return {
            "slots": {key: value for key, value in slots.items() if key != "amount"},
            "stage": "collecting_amount",
            "response": _reply(
                "needs_input",
                "What amount would you like to claim?",
                "submit_reimbursement",
                "collecting_amount",
                controls=[_control("amount", "number", "Claim amount (₹)", placeholder="1500")],
            ),
        }
    category = str(slots.get("category", ""))
    if not category:
        lowered = question.casefold()
        category = next((value for value, label, _ in _REIMBURSEMENT_CATEGORIES if value in lowered or label.casefold() in lowered), "")
        if category:
            slots["category"] = category
    if category not in {item[0] for item in _REIMBURSEMENT_CATEGORIES}:
        options = [{"value": value, "label": label, "description": description} for value, label, description in _REIMBURSEMENT_CATEGORIES]
        return {
            "slots": slots,
            "stage": "selecting_category",
            "response": _reply(
                "needs_input",
                f"What kind of expense is this ₹{amount_value:,.2f} claim?",
                "submit_reimbursement",
                "selecting_category",
                controls=[_control("category", "select", "Expense category", options=options)],
                draft={"amount": float(amount_value)},
            ),
        }
    expense_date = _parse_date(slots.get("expense_date") or (state.get("values") or {}).get("expense_date"))
    if expense_date is None or expense_date > date.today():
        return {
            "slots": {key: value for key, value in slots.items() if key != "expense_date"},
            "stage": "collecting_expense_date",
            "response": _reply(
                "needs_input",
                "When did you make this expense?",
                "submit_reimbursement",
                "collecting_expense_date",
                controls=[_control("expense_date", "date", "Expense date")],
                draft={"amount": float(amount_value), "category": category},
            ),
        }
    slots["expense_date"] = expense_date.isoformat()
    if state.get("action") == "confirm" and state.get("stage") == "awaiting_confirmation":
        return {
            "slots": slots,
            "execute": {
                "operation": "submit_reimbursement",
                "payload": {
                    "amount": str(amount_value),
                    "category": category,
                    "expense_date": expense_date.isoformat(),
                    "description": str(slots.get("description", "")),
                    "receipt_reference": str(slots.get("receipt_reference", "")),
                },
            },
        }
    if state.get("action") == "edit":
        return {
            "slots": {},
            "stage": "collecting_amount",
            "response": _reply(
                "needs_input",
                "Sure. Enter the corrected claim amount.",
                "submit_reimbursement",
                "collecting_amount",
                controls=[_control("amount", "number", "Claim amount (₹)")],
            ),
        }
    category_label = next(label for value, label, _ in _REIMBURSEMENT_CATEGORIES if value == category)
    return {
        "slots": slots,
        "stage": "awaiting_confirmation",
        "response": _reply(
            "confirmation_required",
            f"Ready to submit a ₹{amount_value:,.2f} {category_label.lower()} claim for {_display_date(expense_date)}. HR or your manager will review it.",
            "submit_reimbursement",
            "awaiting_confirmation",
            controls=[_control("confirmation", "confirmation", "Submit this reimbursement claim?")],
            draft={"amount": float(amount_value), "category": category_label, "expense_date": expense_date.isoformat()},
        ),
    }


def _ticket_node(state: WorkflowState) -> dict[str, Any]:
    aborted = _abort_if_requested(state)
    if aborted:
        return aborted
    slots = _merge_values(state)
    question = state.get("question", "").strip()
    if state.get("stage") == "collecting_subject" and question and state.get("action") != "provide_fields":
        slots["subject"] = question
    if state.get("stage") == "collecting_description" and question and state.get("action") != "provide_fields":
        slots["description"] = question
    subject = str(slots.get("subject", "")).strip()
    description = str(slots.get("description", "")).strip()
    if len(subject) < 3:
        return {
            "slots": slots,
            "stage": "collecting_subject",
            "response": _reply(
                "needs_input",
                "What should I call this HR request?",
                "create_hr_ticket",
                "collecting_subject",
                controls=[_control("subject", "text", "Ticket subject", placeholder="Payroll correction")],
            ),
        }
    if len(description) < 3:
        return {
            "slots": slots,
            "stage": "collecting_description",
            "response": _reply(
                "needs_input",
                "Please share the details HR will need to help you.",
                "create_hr_ticket",
                "collecting_description",
                controls=[_control("description", "text", "Request details", placeholder="Describe what happened and what you need")],
                draft={"subject": subject},
            ),
        }
    if state.get("action") == "confirm" and state.get("stage") == "awaiting_confirmation":
        return {
            "slots": slots,
            "execute": {"operation": "create_hr_ticket", "payload": {"subject": subject, "description": description}},
        }
    if state.get("action") == "edit":
        return {
            "slots": {},
            "stage": "collecting_subject",
            "response": _reply(
                "needs_input",
                "Sure. Enter the updated ticket subject.",
                "create_hr_ticket",
                "collecting_subject",
                controls=[_control("subject", "text", "Ticket subject")],
            ),
        }
    return {
        "slots": slots,
        "stage": "awaiting_confirmation",
        "response": _reply(
            "confirmation_required",
            f"Ready to create the HR ticket “{subject}”. HR will see the details you provided.",
            "create_hr_ticket",
            "awaiting_confirmation",
            controls=[_control("confirmation", "confirmation", "Create this HR ticket?")],
            draft={"subject": subject, "description": description},
        ),
    }


def _cancel_leave_node(state: WorkflowState) -> dict[str, Any]:
    aborted = _abort_if_requested(state)
    if aborted:
        return aborted
    slots = _merge_values(state)
    options = state.get("context", {}).get("pending_leaves", [])
    if not options:
        return {
            "workflow": "",
            "stage": "idle",
            "slots": {},
            "response": _reply("answered", "You have no pending leave request that can be cancelled.", "", "idle"),
        }
    request_id = str(slots.get("request_id", ""))
    selected = next((item for item in options if item["id"] == request_id), None)
    if selected is None:
        return {
            "slots": slots,
            "stage": "selecting_request",
            "response": _reply(
                "needs_input",
                "Which pending leave request should I cancel?",
                "cancel_leave",
                "selecting_request",
                controls=[_control("request_id", "select", "Pending leave request", options=options)],
            ),
        }
    if state.get("action") == "confirm" and state.get("stage") == "awaiting_confirmation":
        return {"slots": slots, "execute": {"operation": "cancel_leave", "payload": {"request_id": request_id}}}
    return {
        "slots": slots,
        "stage": "awaiting_confirmation",
        "response": _reply(
            "confirmation_required",
            f"Cancel {selected['label']}? This cannot be undone from chat.",
            "cancel_leave",
            "awaiting_confirmation",
            controls=[_control("confirmation", "confirmation", "Cancel this leave request?")],
            draft={"request": selected["label"]},
        ),
    }


def _cancel_reimbursement_node(state: WorkflowState) -> dict[str, Any]:
    aborted = _abort_if_requested(state)
    if aborted:
        return aborted
    slots = _merge_values(state)
    options = state.get("context", {}).get("pending_reimbursements", [])
    if not options:
        return {
            "workflow": "",
            "stage": "idle",
            "slots": {},
            "response": _reply("answered", "You have no pending reimbursement claim that can be cancelled.", "", "idle"),
        }
    claim_id = str(slots.get("claim_id", ""))
    selected = next((item for item in options if item["id"] == claim_id), None)
    if selected is None:
        return {
            "slots": slots,
            "stage": "selecting_claim",
            "response": _reply(
                "needs_input",
                "Which pending reimbursement claim should I cancel?",
                "cancel_reimbursement",
                "selecting_claim",
                controls=[_control("claim_id", "select", "Pending claim", options=options)],
            ),
        }
    if state.get("action") == "confirm" and state.get("stage") == "awaiting_confirmation":
        return {"slots": slots, "execute": {"operation": "cancel_reimbursement", "payload": {"claim_id": claim_id}}}
    return {
        "slots": slots,
        "stage": "awaiting_confirmation",
        "response": _reply(
            "confirmation_required",
            f"Cancel {selected['label']}?",
            "cancel_reimbursement",
            "awaiting_confirmation",
            controls=[_control("confirmation", "confirmation", "Cancel this reimbursement claim?")],
            draft={"claim": selected["label"]},
        ),
    }


def _reset_node(_state: WorkflowState) -> dict[str, Any]:
    return {
        "workflow": "",
        "stage": "idle",
        "slots": {},
        "response": _reply("reset", "Fresh start. How can I help?", "", "idle"),
    }


def _knowledge_node(_state: WorkflowState) -> dict[str, Any]:
    return {"route": "knowledge"}


def _orphan_action_node(_state: WorkflowState) -> dict[str, Any]:
    return {
        "workflow": "",
        "stage": "idle",
        "slots": {},
        "response": _reply(
            "needs_input",
            "That draft is already closed. Tell me what you would like to do next.",
            "",
            "idle",
        ),
    }


def _build_graph():
    builder = StateGraph(WorkflowState)
    builder.add_node("detect", _detect_node)
    builder.add_node("apply_leave", _leave_node)
    builder.add_node("cancel_leave", _cancel_leave_node)
    builder.add_node("submit_reimbursement", _reimbursement_node)
    builder.add_node("cancel_reimbursement", _cancel_reimbursement_node)
    builder.add_node("create_hr_ticket", _ticket_node)
    builder.add_node("reset", _reset_node)
    builder.add_node("knowledge", _knowledge_node)
    builder.add_node("orphan_action", _orphan_action_node)
    builder.add_edge(START, "detect")
    builder.add_conditional_edges(
        "detect",
        lambda state: state["route"],
        {
            "apply_leave": "apply_leave",
            "cancel_leave": "cancel_leave",
            "submit_reimbursement": "submit_reimbursement",
            "cancel_reimbursement": "cancel_reimbursement",
            "create_hr_ticket": "create_hr_ticket",
            "reset": "reset",
            "knowledge": "knowledge",
            "orphan_action": "orphan_action",
        },
    )
    for node in (
        "apply_leave",
        "cancel_leave",
        "submit_reimbursement",
        "cancel_reimbursement",
        "create_hr_ticket",
        "reset",
        "knowledge",
        "orphan_action",
    ):
        builder.add_edge(node, END)
    return builder.compile()


ACTION_GRAPH = _build_graph()


def _thread(db: Session, principal: Principal) -> AgentThread:
    item = db.scalar(
        select(AgentThread).where(
            AgentThread.company_id == principal.company.id,
            AgentThread.user_id == principal.user.id,
        )
    )
    if item:
        return item
    item = AgentThread(company_id=principal.company.id, user_id=principal.user.id)
    db.add(item)
    db.flush()
    return item


def _load_slots(thread: AgentThread) -> dict[str, str | int | float]:
    try:
        value = json.loads(thread.state_json or "{}")
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        return {}


def _context(db: Session, principal: Principal) -> dict[str, Any]:
    leave_rows = db.execute(
        select(LeaveType, LeaveBalance)
        .join(LeaveBalance, LeaveBalance.leave_type_id == LeaveType.id)
        .where(
            LeaveType.company_id == principal.company.id,
            LeaveType.is_active.is_(True),
            LeaveBalance.employee_id == principal.employee.id,
            LeaveBalance.year == date.today().year,
        )
        .order_by(LeaveType.name)
    ).all()
    pending_leaves = db.execute(
        select(LeaveRequest, LeaveType)
        .join(LeaveType, LeaveType.id == LeaveRequest.leave_type_id)
        .where(
            LeaveRequest.company_id == principal.company.id,
            LeaveRequest.employee_id == principal.employee.id,
            LeaveRequest.status == "pending",
        )
        .order_by(LeaveRequest.created_at.desc())
    ).all()
    pending_claims = db.scalars(
        select(ReimbursementClaim)
        .where(
            ReimbursementClaim.company_id == principal.company.id,
            ReimbursementClaim.employee_id == principal.employee.id,
            ReimbursementClaim.status == "pending",
        )
        .order_by(ReimbursementClaim.created_at.desc())
    ).all()
    return {
        "leave_types": [
            {"id": leave_type.id, "name": leave_type.name, "remaining": balance.allocated_days - balance.used_days}
            for leave_type, balance in leave_rows
        ],
        "pending_leaves": [
            {
                "id": request.id,
                "value": request.id,
                "label": f"{leave_type.name}: {_display_date(request.start_date)}–{_display_date(request.end_date)}",
                "description": f"{request.days:g} working day(s)",
            }
            for request, leave_type in pending_leaves
        ],
        "pending_reimbursements": [
            {
                "id": claim.id,
                "value": claim.id,
                "label": f"₹{claim.amount:,.2f} {claim.category.title()} · {_display_date(claim.expense_date)}",
                "description": "Pending review",
            }
            for claim in pending_claims
        ],
    }


def _save_exchange(
    db: Session,
    principal: Principal,
    thread: AgentThread,
    question: str,
    response: AssistantResponse,
) -> None:
    if question.strip():
        db.add(
            AgentMessage(
                company_id=principal.company.id,
                user_id=principal.user.id,
                thread_id=thread.id,
                role="user",
                text=question.strip(),
            )
        )
    db.add(
        AgentMessage(
            company_id=principal.company.id,
            user_id=principal.user.id,
            thread_id=thread.id,
            role="assistant",
            text=response.message,
            response_json=response.model_dump_json(),
        )
    )


def _execute(
    db: Session, principal: Principal, operation: str, payload: dict[str, Any]
) -> tuple[str, AssistantActionResult]:
    if operation == "apply_leave":
        item = create_leave_request(db, principal, LeaveRequestCreate.model_validate(payload))
        return (
            f"Done — your {item.days:g}-day leave request was submitted for approval.",
            AssistantActionResult(kind="leave_request", id=item.id, status=item.status, label=f"Leave · {item.start_date:%d %b}–{item.end_date:%d %b}"),
        )
    if operation == "cancel_leave":
        item = db.scalar(
            select(LeaveRequest).where(
                LeaveRequest.id == payload["request_id"],
                LeaveRequest.company_id == principal.company.id,
            )
        )
        if item is None:
            raise problem(404, "leave_request_not_found", "That leave request is no longer available.")
        cancel_leave(db, principal, item)
        return (
            "Done — your pending leave request was cancelled.",
            AssistantActionResult(kind="leave_request", id=item.id, status=item.status, label="Cancelled leave request"),
        )
    if operation == "submit_reimbursement":
        item = create_reimbursement(db, principal, ReimbursementCreateRequest.model_validate(payload))
        return (
            f"Done — your ₹{item.amount:,.2f} reimbursement claim was submitted for review.",
            AssistantActionResult(kind="reimbursement", id=item.id, status=item.status, label=f"{item.category.title()} reimbursement"),
        )
    if operation == "cancel_reimbursement":
        item = db.scalar(
            select(ReimbursementClaim).where(
                ReimbursementClaim.id == payload["claim_id"],
                ReimbursementClaim.company_id == principal.company.id,
            )
        )
        if item is None:
            raise problem(404, "reimbursement_not_found", "That reimbursement claim is no longer available.")
        cancel_reimbursement(db, principal, item)
        return (
            "Done — your pending reimbursement claim was cancelled.",
            AssistantActionResult(kind="reimbursement", id=item.id, status=item.status, label="Cancelled reimbursement"),
        )
    if operation == "create_hr_ticket":
        item = create_ticket(db, principal, TicketCreateRequest.model_validate(payload))
        return (
            f"Done — HR ticket “{item.subject}” is now open.",
            AssistantActionResult(kind="hr_ticket", id=item.id, status=item.status, label=item.subject),
        )
    raise problem(422, "unsupported_assistant_action", "That assistant action is not supported.")


def handle_action_turn(
    db: Session, principal: Principal, body: AssistantRequest
) -> AssistantResponse | None:
    if not body.question.strip() and body.action is None:
        return AssistantResponse(status="needs_input", message="Type a question or choose an action.")
    thread = _thread(db, principal)
    initial: WorkflowState = {
        "question": body.question,
        "action": body.action or "",
        "values": body.values,
        "workflow": thread.active_workflow,
        "stage": thread.stage,
        "slots": _load_slots(thread),
        "context": _context(db, principal),
    }
    state = ACTION_GRAPH.invoke(initial)
    if state.get("route") == "knowledge" and not state.get("response"):
        return None

    response_data = state.get("response")
    if state.get("execute"):
        operation = state["execute"]["operation"]
        message, result = _execute(db, principal, operation, state["execute"]["payload"])
        response = AssistantResponse(
            status="action_completed",
            message=message,
            thread_id=thread.id,
            action_result=result,
        )
        thread.active_workflow = ""
        thread.stage = "idle"
        thread.state_json = "{}"
    else:
        response = AssistantResponse.model_validate(response_data or {})
        response.thread_id = thread.id
        thread.active_workflow = state.get("workflow", "")
        thread.stage = state.get("stage", "idle")
        thread.state_json = json.dumps(state.get("slots", {}), ensure_ascii=False, sort_keys=True)

    audit(
        db,
        principal.company.id,
        principal.user.id,
        "assistant.workflow_turn",
        "assistant_thread",
        thread.id,
        {"workflow": response.workflow or state.get("workflow", ""), "stage": response.stage, "status": response.status},
    )
    _save_exchange(db, principal, thread, body.question, response)
    db.commit()
    return response


def record_knowledge_exchange(
    db: Session,
    principal: Principal,
    question: str,
    response: AssistantResponse,
) -> AssistantResponse:
    thread = _thread(db, principal)
    response.thread_id = thread.id
    _save_exchange(db, principal, thread, question, response)
    return response


def assistant_history(db: Session, principal: Principal) -> list[AssistantHistoryMessage]:
    thread = _thread(db, principal)
    items = db.scalars(
        select(AgentMessage)
        .where(
            AgentMessage.thread_id == thread.id,
            AgentMessage.company_id == principal.company.id,
            AgentMessage.user_id == principal.user.id,
        )
        .order_by(AgentMessage.created_at.desc())
        .limit(100)
    ).all()
    result: list[AssistantHistoryMessage] = []
    for item in reversed(items):
        response = None
        if item.role == "assistant" and item.response_json not in {"", "{}"}:
            try:
                response = AssistantResponse.model_validate_json(item.response_json)
            except (ValueError, json.JSONDecodeError):
                response = None
        result.append(
            AssistantHistoryMessage(
                id=item.id,
                role=item.role,
                text=item.text,
                response=response,
                created_at=item.created_at,
            )
        )
    return result


def reset_assistant(db: Session, principal: Principal) -> None:
    thread = _thread(db, principal)
    db.execute(delete(AgentMessage).where(AgentMessage.thread_id == thread.id))
    thread.active_workflow = ""
    thread.stage = "idle"
    thread.state_json = "{}"
    audit(db, principal.company.id, principal.user.id, "assistant.reset", "assistant_thread", thread.id)
    db.commit()
