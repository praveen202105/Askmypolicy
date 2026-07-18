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
- [ ] Build responsive `/portal` login, onboarding, dashboards, workflows, and
  assistant UI.
- [ ] Add V1 compatibility tests.
- [ ] Add critical/high V2 backend tests with isolated databases and mocked AI.
- [ ] Add Playwright role, workflow, error, empty, and mobile tests.
- [ ] Run Python coverage, compilation/import, dependency, frontend build, and
  full V1/V2 browser suites.
- [ ] Update README and create `v2_verification_report.md` with actual evidence.
- [ ] Commit V2 work in feature-scoped commits without changing `v1.0.0`.

## Completion gate

Phase 1 is complete only when every checklist item is checked, all V1 tests pass,
all critical/high V2 edge cases have automated coverage, core Python coverage is
at least 85%, frontend production build passes, and no real external model call
is made by tests.
