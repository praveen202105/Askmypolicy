# AskMyPolicy HRMS V2 Verification Report

## Verification status

**Passed — 19 July 2026**

V2 Phase 1 is implemented on branch `v2/hrms-foundation`. V1 remains frozen at
annotated tag `v1.0.0`; the public V1 deployment was not changed during this
work.

## Implemented requirements

- Additive `/portal` and `/api/v2/*` surfaces; V1 `/` and `/api/*` contracts are
  unchanged.
- SQLAlchemy persistence with SQLite for local/test use and psycopg-backed
  PostgreSQL configuration for production.
- Company bootstrap, login, logout, hashed opaque sessions, PBKDF2 passwords,
  expiry/disabled-user checks, and mandatory temporary-password replacement.
- Company-scoped `hr_admin`, `manager`, and `employee` authorization.
- Employee directory, individual creation, manager assignment, CSV preview, and
  all-or-nothing import.
- Default and HR-configurable leave types, yearly balances, weekday calculation,
  overlap/insufficient-balance protection, cancellation, direct-manager/HR
  decisions, and atomic idempotent balance deduction.
- Private HR tickets, HR status/resolution updates, personal notifications, and
  append-only company audit events.
- Persistent company policy documents and page-aware chunks with duplicate hash
  protection and V1 PDF safety limits.
- Read-only assistant for the signed-in employee's profile, balances, request
  status, tickets, and company policies.
- Policy answers retain application-generated filename/page citations and fail
  closed when evidence is unavailable. Legal advice, write requests, and another
  employee's personal-data questions are refused.
- Responsive desktop/mobile HR portal with role-aware navigation and real API
  loading, empty, success, and failure states.

## Acceptance evidence

| Acceptance criterion | Verification evidence | Result |
|---|---|---|
| V1 remains compatible | All original Python and 13 V1 browser tests pass | Pass |
| HR company/employee lifecycle | Real API integration tests and non-mocked browser onboarding | Pass |
| Company and employee isolation | Two-company, role, ticket, notification, and ID-probing tests | Pass |
| Direct-manager leave approval | Direct-report success and unrelated-manager denial tests | Pass |
| Balance changes once | Repeat decision and stale concurrent-decision branch tests | Pass |
| Private tickets/notifications | Owner-scoped list and mark-read denial tests | Pass |
| Audit mutations | Company-scoped event assertions and duplicate-update idempotency | Pass |
| Grounded policy answers | Persistent chunk reconstruction and page-citation test | Pass |
| No-evidence refusal | Missing-policy, unrelated, legal, cross-person, and write-refusal tests | Pass |
| Desktop/mobile portal | Role, workflow, empty-state, and 390 px viewport Playwright tests | Pass |

## Automated test results

### Python

```text
93 passed, 1 deprecation warning in 2.19s
Total branch-aware coverage: 93.40%
Required coverage: 85%
```

The warning comes from FastAPI's current `TestClient` compatibility shim and
does not represent an application failure. No real Ollama/OpenAI request occurs
in the Python suite.

### Frontend production build

```text
Next.js 16.2.10
Compiled successfully
TypeScript passed
Static routes generated: / and /portal
```

### Browser tests

```text
20 passed in 12.3s
```

The browser suite contains 13 protected V1 tests and 7 V2 tests. One V2 test is
a non-mocked full-stack journey through FastAPI and SQLite: company setup,
employee creation, logout, employee login, forced password replacement, and
employee dashboard access.

### Runtime and dependency checks

```text
V1 health: {"ok":true,"ollama_configured":true}
V2 health: {"ok":true,"database":"connected"}
Static /portal export: present
compileall: passed
pip check: No broken requirements found.
git diff --check: passed
```

Docker was not installed in the verification environment, so an image build was
not executed locally. The existing multi-stage Dockerfile includes both the
verified static export and FastAPI package; container build remains a deployment
gate before promoting V2.

## Critical/high edge cases covered

- Duplicate company, email, code, CSV rows, and policy document.
- Wrong password, expired/revoked session, disabled user, weak/temporary
  password, V1/V2 cookie separation, and logout.
- Cross-company access, employee-to-HR endpoint calls, unrelated-manager leave
  decisions, private ticket access, and private notification updates.
- UTF-8/header/row CSV errors and atomic rollback when any row conflicts.
- Reversed dates, weekends-only dates, past dates, insufficient balance,
  overlap, approved cancellation, repeat approval, and stale concurrent approval.
- Empty/corrupt/wrong-type/protected/scanned/image-only/oversized PDFs through
  the shared V1 ingestion suite; V2 corrupt and duplicate upload integration.
- Missing evidence, fabricated/unsupported citations, provider failure fallback,
  legal advice, policy bypass/prompt injection, AI write requests, and named
  cross-employee questions.
- Database startup failure with V1 health remaining available.
- Desktop and mobile navigation, browser empty states, API errors, CSV preview,
  leave setup/request, cited assistant answer, and first-login password flow.

## Known Phase-1 limitations

- OCR, exact complex-table reconstruction, email delivery, password-reset email,
  MFA, SSO, payroll, recruitment, benefits administration, and AI write actions
  are outside Phase 1.
- SQLite is suitable for local evaluation, not horizontally scaled production.
- Startup schema creation is intentionally simple for Phase 1. Production
  promotion requires Alembic migrations, managed PostgreSQL backups, row-level
  security, observability, and load/concurrency testing against PostgreSQL.
- Uploaded policy bytes are transformed into persistent text/chunks, but object
  storage and document version/retention workflows are future work.
- The browser-control surface used for manual interactive visual inspection was
  unavailable. Rendered desktop/mobile behavior was verified through 20 real
  Chromium tests, including a full-stack journey.

## Future improvements

- PostgreSQL row-level security and Alembic migration history.
- MFA/SSO, account recovery, invitation email, and forced session revocation.
- Object storage, policy versioning, retention schedules, and OCR workers.
- Pagination, search filters, manager reassignment, balance adjustment workflows,
  holiday calendars, half-day leave, and configurable accrual.
- Payroll/attendance/benefit modules only after separate requirements, privacy,
  and authorization reviews.
- Larger private model or provider abstraction with measured retrieval/answer
  evaluation, while keeping all AI actions read-only until explicit approval
  workflows exist.

## Exact commands

### Run locally

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000/portal`.

### Re-run verification

```bash
source .venv/bin/activate
python -m pytest --cov=askmypolicy --cov=backend.v2 --cov-report=term-missing --cov-fail-under=85
python -m compileall -q askmypolicy backend tests
python -m pip check
git diff --check

cd frontend
NEXT_STATIC_EXPORT=1 npm run build
npm run test:e2e
```

The browser command expects FastAPI on port 8000 and Next.js on port 3000.

