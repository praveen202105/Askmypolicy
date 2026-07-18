# AskMyPolicy HRMS V2 Problem Statement

## Overview

AskMyPolicy V2 adds a tenant-aware HRMS portal beside the existing V1 policy
assistant. HR administrators manage company data and policies; employees and
managers use role-appropriate dashboards and a grounded AI assistant.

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
5. Employees view personal data, request leave, raise HR tickets, and use the
   assistant for their own HR data or company-policy questions.
6. Managers approve/reject requests only for their direct reports.
7. HR reviews company-wide activity, resolves tickets, and sees immutable audit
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
16. Provide a read-only AI assistant that can answer personal leave/profile/
    request/ticket questions and company-policy questions with citations.
17. Never let the model directly execute database writes or access another
    employee/company record.
18. Provide a polished responsive dashboard, role-aware navigation, loading,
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

## Outside Phase 1

- Payroll calculation, salary changes, termination, disciplinary automation,
  performance scoring, attendance hardware, biometric data, recruitment, and
  benefits administration.
- AI-executed write actions; Phase 1 assistant is read-only.
- SSO/SAML, MFA, email delivery, object storage, PostgreSQL row-level security,
  background queues, and third-party HR/payroll connectors.

