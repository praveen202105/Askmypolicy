# AskMyPolicy HRMS V2 Implementation Plan

## Delivery strategy

V1 is frozen at Git tag `v1.0.0`. V2 is developed on
`v2/hrms-foundation`, uses additive routes/files, and cannot modify protected V1
contracts without a dedicated compatibility decision.

## Ordered checklist

- [x] Tag the verified V1 code as `v1.0.0`.
- [x] Create the `v2/hrms-foundation` branch.
- [x] Define V1 compatibility, V2 requirements, architecture, data model, edge
  cases, and acceptance criteria.
- [x] Add pinned SQLAlchemy/PostgreSQL dependencies and database configuration.
- [x] Implement V2 database models and isolated session lifecycle.
- [x] Implement password hashing, opaque sessions, authentication, and roles.
- [x] Implement company bootstrap and role-aware dashboard summary.
- [x] Implement employee create/list and atomic CSV import.
- [x] Implement leave types, balances, requests, cancellation, and decisions.
- [x] Implement HR tickets and status transitions.
- [x] Implement notifications and append-only audit events.
- [x] Implement company policy upload/index persistence.
- [x] Implement read-only structured-data and policy AI assistant.
- [x] Build responsive `/portal` login, onboarding, dashboards, workflows, and
  assistant UI.
- [x] Add V1 compatibility tests.
- [x] Add critical/high V2 backend tests with isolated databases and mocked AI.
- [x] Add Playwright role, workflow, error, empty, and mobile tests.
- [x] Run Python coverage, compilation/import, dependency, frontend build, and
  full V1/V2 browser suites.
- [x] Update README and create `v2_verification_report.md` with actual evidence.
- [x] Commit V2 work in feature-scoped commits without changing `v1.0.0`.

## Interactive employee copilot expansion

- [x] Add pinned LangGraph runtime without changing V1 routes or behavior.
- [x] Add company/user-scoped agent thread and message persistence.
- [x] Add reimbursement records, validation, cancellation, direct-manager/HR
  decisions, notifications, audit events, and dashboard counts.
- [x] Implement deterministic LangGraph workflows for leave, reimbursement,
  HR tickets, cancellation, knowledge reads, and reset.
- [x] Require typed missing-field collection, a human-readable preview, and
  explicit employee confirmation before writes.
- [x] Dispatch confirmed graph actions through existing transactional services.
- [x] Replace employee module navigation with one responsive AI-first workspace.
- [x] Preserve HR/manager modules and add a reimbursement approval queue.
- [x] Add server-persisted history, quick actions, inline controls, status cards,
  loading/error states, and conversation reset.
- [x] Add unit/API authorization and idempotency tests for all graph actions.
- [x] Add real full-stack Playwright coverage for first login, leave,
  reimbursement, ticket, HR approval, and responsive UI.
- [x] Rerun the complete verification matrix and update actual results.
- [x] Deploy the additive schema/application changes to Railway production.
- [x] Run a recorded production Playwright journey and inspect service logs.
- [x] Add a visually verified searchable sample policy PDF and deterministic
  generator.
- [x] Route topic-only policy questions to knowledge retrieval instead of write
  workflows.
- [x] Verify real PDF upload, grounded response, supporting evidence, and exact
  filename/page citation in local and production Playwright journeys.
- [x] Record one readable, zero-skip production journey for a realistic
  fictional company covering HR, manager, and employee functionality end to
  end.
- [x] Prevent stale success-message timers from dismissing newer operation
  notifications during rapid HR workflows.

## Completion gate

The expansion is complete only when every checklist item is checked, all V1 tests pass,
all critical/high V2 edge cases have automated coverage, core Python coverage is
at least 85%, frontend production build passes, and no real external model call
is made by tests.
