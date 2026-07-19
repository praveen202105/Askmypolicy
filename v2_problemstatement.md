# AskMyPolicy HRMS V2 Problem Statement

## Overview

AskMyPolicy V2 adds a tenant-aware HRMS portal beside the existing V1 policy
assistant. HR administrators manage company data and policies. Employees use
one conversational HR copilot that can answer permitted questions and guide
them through audited leave, reimbursement, and HR-helpdesk workflows.

## Problem being solved

Small and mid-sized companies often maintain employee records, leave balances,
policy PDFs, approvals, and HR questions across disconnected spreadsheets and
messages. Employees cannot reliably self-serve, managers lack one approval
queue, and HR has limited traceability. V2 centralizes these workflows without
allowing an AI model to bypass permissions or invent company facts.

## Phase-1 users and roles

- **HR administrator:** creates the company workspace, imports employees,
  manages leave settings and policies, reviews tickets, and audits activity.
- **Manager:** views direct reports and approves or rejects their leave.
- **Employee:** views their own profile and balances, requests leave, creates HR
  tickets, reads notifications, and asks the assistant permitted questions.

## Phase-1 journey

1. An HR administrator creates a company workspace and signs in.
2. HR configures leave types and imports employees from a validated CSV file.
3. HR uploads searchable company-policy PDFs into the company knowledge base.
4. Employees sign in with company slug, email, and temporary password.
5. Employees open one AI workspace and describe what they need in ordinary
   English or Hinglish. The assistant extracts supplied details, asks only for
   missing fields, and presents a structured preview.
6. The employee explicitly confirms a preview before a leave request,
   reimbursement claim, or HR ticket is created.
7. Managers approve/reject leave and reimbursement requests only for direct
   reports; HR can review company-wide queues.
8. HR reviews company-wide activity, resolves tickets, and sees immutable audit
   events for sensitive operations.

## Functional requirements

1. Preserve every V1 behavior in `v1_compatibility_contract.md`.
2. Add `/portal` and `/api/v2/*` without replacing existing routes.
3. Persist V2 data through SQLAlchemy with SQLite for local/test use and
   PostgreSQL support through `V2_DATABASE_URL`.
4. Create independent, HTTP-only V2 login sessions with hashed random tokens.
5. Hash passwords using salted PBKDF2-HMAC-SHA256; never store plaintext.
6. Scope every V2 data access by authenticated `company_id` and role.
7. Support roles `hr_admin`, `manager`, and `employee`.
8. Allow HR to create employees individually or import a validated CSV preview.
9. Prevent duplicate company slugs, employee codes, and emails within a company.
10. Support leave types, employee balances, leave requests, cancellation, and
    manager/HR approval or rejection.
11. Reject invalid dates, non-positive durations, insufficient balances,
    overlapping active requests, and unauthorized approvals.
12. Support employee-created HR tickets and HR status updates.
13. Create notifications for employee creation, requests, decisions, and ticket
    updates; allow recipients to mark them read.
14. Record actor, company, action, entity, timestamp, and safe metadata in an
    append-only audit log.
15. Allow HR to upload searchable policy PDFs into a company-scoped persistent
    knowledge base using the trusted V1 processing pipeline.
16. Provide a persistent conversational assistant that answers personal
    profile, leave, reimbursement, request, ticket, and policy questions.
17. Use a LangGraph state machine for `apply_leave`, `cancel_leave`,
    `submit_reimbursement`, `cancel_reimbursement`, and `create_hr_ticket`.
18. Collect missing workflow fields with typed controls, retain a company/user
    scoped draft, and require an explicit confirmation before every write.
19. Execute confirmed actions only through the same authorized transactional
    service functions used by normal HTTP forms; the model receives no database
    connection and cannot bypass validation, permissions, or audit creation.
20. Persist employee assistant history and unfinished workflow state so a normal
    page reload does not lose the conversation; clearing chat removes both.
21. Support reimbursement submission, employee cancellation while pending,
    direct-manager/HR approval or rejection, notifications, and audit events.
22. Never let the model access another employee/company record.
23. Provide a polished responsive employee AI workspace and preserve the
    role-aware HR/manager dashboard with loading,
    empty, success, and error states.

## Non-functional requirements

- **Compatibility:** the full V1 suite remains green.
- **Security:** authorization is enforced in backend services, never only UI.
- **Privacy:** salary data is outside Phase 1; policy and employee data are
  company-scoped and excluded from logs.
- **Reliability:** mutations use database transactions and return stable errors.
- **Accessibility:** keyboard navigation, visible labels, semantic controls, and
  non-color status indicators are required.
- **Performance:** common dashboard reads target under 500 ms locally; policy
  ingestion runs outside the request event loop.
- **Testability:** external Ollama access is injected/mocked; tests use isolated
  temporary databases and make no network requests.
- **Determinism:** sensitive intent routing, slot validation, confirmation, and
  writes are deterministic; the model is used only for grounded policy wording.
- **Resilience:** assistant state is server-persisted and action confirmations
  are idempotent or safely rejected when the underlying record changes.

## Phase-1 acceptance criteria

1. V1 Python and browser suites pass without changed V1 assertions.
2. HR can bootstrap a company, login, create/import employees, and logout.
3. An employee cannot read another employee or company record.
4. A manager can approve a direct report request but not an unrelated request.
5. Leave balances change exactly once after approval and cannot become negative.
6. Ticket and notification state is visible only to authorized users.
7. Every tested mutation creates the expected company-scoped audit event.
8. HR-uploaded policy content can be answered by an employee with trusted page
   citations, and missing evidence fails closed.
9. Assistant personal-data answers are computed from structured records without
   model invention or model database access.
10. `/portal` works on desktop and mobile widths and all role flows have passing
    automated tests.
11. An employee can complete leave, reimbursement, and HR-ticket workflows from
    the chat without opening separate employee forms.
12. Partial requests such as “I want leave for 2 days” prompt for only the
    missing date/type, then show a preview and require confirmation.
13. Cancelling or resetting a draft creates no business record; reloading the
    page restores its server-side conversation state.
14. HR and direct managers can see and decide only reimbursement claims allowed
    by role and reporting relationship; repeat decisions do not duplicate work.
15. The complete Python and browser suites pass, core branch-aware coverage is
    at least 85%, the production build succeeds, and a recorded production
    Playwright journey verifies login, AI actions, and HR approvals.

## Outside Phase 1

- Payroll calculation, salary changes, termination, disciplinary automation,
  performance scoring, attendance hardware, biometric data, recruitment, and
  benefits administration.
- Payroll/attendance changes, document uploads as chat attachments, manager
  reassignment, profile editing, and arbitrary free-form database actions.
- Receipt binary storage; the MVP records an optional receipt reference while
  object-storage upload is reserved for a later release.
- SSO/SAML, MFA, email delivery, object storage, PostgreSQL row-level security,
  background queues, and third-party HR/payroll connectors.
