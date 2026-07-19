# AskMyPolicy HRMS V2 Verification Report

## Verification status

**Passed and deployed — 19 July 2026**

The interactive employee copilot is deployed at
`https://askmypolicy-production.up.railway.app/portal`. V1 remains available at
`/`; the change is additive. The final Railway deployment is
`b4bcc034-555d-4153-9e04-d8dc69de8e09`.

## Implemented requirements

- One responsive employee AI workspace for personal HR reads, grounded policy
  questions, leave, reimbursements, cancellations, and HR tickets.
- LangGraph routing and persisted company/user-scoped conversation state.
- Typed follow-up controls that request only missing workflow values.
- Human-readable previews and explicit confirmation before every chat write.
- Confirmed actions dispatched through the existing authorized transactional
  service layer; the model has no SQL/database tool.
- Reimbursement persistence, employee cancellation, direct-manager/HR review,
  notifications, dashboard counts, and append-only audit events.
- Server-restored conversation history and draft state after page reload, plus a
  scoped clear-conversation operation.
- HR/manager dashboards and existing V1/V2 workflows remain available.
- An offline-safe frontend build that no longer downloads Google fonts during
  compilation.

## Acceptance evidence

| Acceptance criterion | Evidence | Result |
|---|---|---|
| V1 compatibility | Original PDF/RAG/API and 13 V1 browser checks pass | Pass |
| Employee AI-only workspace | Role-aware mocked and real-browser assertions | Pass |
| Missing-field conversation | Leave, expense, and ticket typed-control tests | Pass |
| Confirmation before writes | API and browser previews; cancel creates no row | Pass |
| Duplicate confirmation safety | Closed confirmation cannot reopen/duplicate a request | Pass |
| Persistent draft/history | Browser reload restores the pending leave step | Pass |
| Authorized execution | Employee/company and unrelated-manager isolation tests | Pass |
| Reimbursement integrity | Boundary, cancellation, direct-report, HR, and repeat-decision tests | Pass |
| Grounded policy behavior | Citation/no-evidence/legal/privacy tests remain green | Pass |
| Production full flow | Recorded Playwright onboarding/action/approval journey | Pass |
| Production health | V1 and V2 health endpoints plus Railway health check | Pass |

## Automated results

### Python

```text
96 passed, 1 dependency deprecation warning
Branch-aware coverage: 89.37%
Required coverage: 85%
```

Every external Ollama request is mocked in automated Python tests. The warning
is Starlette's current `TestClient` compatibility notice and is not an
application failure.

### Frontend production build

```text
Next.js 16.2.10
Compiled successfully
TypeScript passed
Static routes generated: / and /portal
```

### Local browser suite

```text
21 passed; 1 production-only test skipped by default
```

This includes a real FastAPI/SQLite journey covering company setup, employee
creation, forced password replacement, persisted LangGraph leave,
reimbursement, HR ticket, HR approvals, and V1 compatibility.

### Recorded production browser suite

```text
1 passed in 31.3s
```

The run used a uniquely named `prod-verify-*` tenant so no existing production
company, employee, credential, or workflow was changed. The recording is saved
as `artifacts/askmypolicy-production-verification.webm`.

## Production verification

- Final deployment: `b4bcc034-555d-4153-9e04-d8dc69de8e09` (`SUCCESS`).
- V1 health: `{"ok":true,"ollama_configured":true}`.
- V2 health: `{"ok":true,"database":"connected"}`.
- Ten-minute post-deploy window: 187 requests, 0 HTTP 5xx, 0% server-error
  rate, 32 ms p50, 115 ms p95, and 294 ms p99.
- Resource window: 0.0% current CPU and 15.5% memory utilization at the final
  sample, both far below Railway service limits.
- Deployment error log query returned no application errors.

The first live verification attempt identified a PostgreSQL-only optional
manager bug: an HTML empty string reached a foreign key column. The service now
normalizes an empty manager to SQL `NULL`; a regression test was added, all
tests were rerun, and the fix was redeployed before the passing recorded run.

## Critical/high edge cases covered

- Orphan or repeated confirmation, edit, and cancellation UI events.
- Missing, invalid, past, weekend, future, and over-limit workflow values.
- Cancel/reset before confirmation and persisted state after a rerun.
- Cross-company, cross-employee, and unrelated-manager record probing.
- Reimbursement future/one-year-old boundaries, pending-only cancellation,
  direct-report authorization, and repeat decisions.
- Empty optional manager assignment on PostgreSQL.
- Missing policy evidence, legal requests, prompt injection, fabricated source
  IDs, unsupported citations, provider errors, and confidential-person queries.
- PDF corruption, encryption, scanning/images, type/signature, size, Unicode,
  multilingual, table, duplicate, and partial-text cases through V1 coverage.
- Production login/session cookies, forced password replacement, real writes,
  approvals, page reload, static assets, database connectivity, and logs.

## Known limitations

- Reimbursement stores an optional receipt reference; binary receipt upload and
  object storage are not included yet.
- Action intent recognition is deliberately bounded to supported workflows and
  English/Hinglish vocabulary; arbitrary database actions remain unavailable.
- OCR and exact complex-table reconstruction are not included.
- Email delivery, password reset, MFA, SSO, payroll, attendance, recruitment,
  performance, and benefits administration remain outside this release.
- Startup schema creation is additive and suitable for the controlled pilot;
  future schema changes should move to Alembic migrations and PostgreSQL RLS.
- Production verification tenants are isolated and retained as auditable test
  records because no destructive tenant-delete workflow exists.

## Exact commands

### Run locally

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000/portal`.

### Re-run local verification

```bash
source .venv/bin/activate
python -m pytest --cov=askmypolicy --cov=backend --cov-report=term-missing --cov-branch --cov-fail-under=85
python -m compileall -q askmypolicy backend tests
python -m pip check
git diff --check

cd frontend
NEXT_STATIC_EXPORT=1 npm run build
npx playwright test --project=chromium
```

### Re-run recorded production verification

```bash
cd frontend
PLAYWRIGHT_BASE_URL=https://askmypolicy-production.up.railway.app \
PLAYWRIGHT_VIDEO=1 RUN_PRODUCTION_E2E=1 \
npx playwright test e2e/production-agent.spec.ts \
  --project=chromium --output=production-test-results
```

`PLAYWRIGHT_HOST_IP` is optional and is used only when the local DNS resolver
cannot resolve the Railway hostname.
