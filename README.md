# AskMyPolicy

AskMyPolicy is a privacy-conscious policy assistant and HRMS portal. V1 answers
questions from uploaded policy PDFs with filename/page citations. V2 adds a
tenant-aware HR workspace for employees, managers, and HR administrators without
changing the verified V1 application.

- V1 policy assistant: `/`
- V2 HR portal: `/portal`
- V1 release tag: `v1.0.0`
- V2 development branch: `v2/hrms-foundation`
- Production: https://askmypolicy-production.up.railway.app

V1 remains available at `/` and the deployed V2 HR portal is available at
`/portal`. AskMyPolicy can summarize company policy, but it does not provide
legal advice.

## What V2 adds

- Company workspaces with isolated employee and policy data.
- HR administrator, manager, and employee roles enforced by the backend.
- Salted PBKDF2 password hashes and independent hashed-token HRMS sessions.
- Company setup, sign-in, logout, and mandatory temporary-password replacement.
- Employee creation plus previewed, all-or-nothing CSV import.
- Departments, managers, leave types, yearly balances, requests, and approvals.
- Employee HR tickets, HR status updates, and private notifications.
- Append-only company audit events for sensitive actions.
- Persistent, company-scoped searchable policy documents.
- One LangGraph-powered employee copilot that answers personal HR/policy
  questions and guides leave, reimbursement, and HR-ticket actions.
- Typed follow-up controls, persisted conversation drafts, preview/confirmation,
  and audited execution through the same protected HR service layer.
- A responsive Next.js portal with real loading, empty, success, and error
  states. No dashboard data or AI answers are hardcoded.

The assistant cannot run arbitrary SQL, disclose another employee’s information,
invent unsupported policy answers, or bypass confirmation, authorization,
validation, or the audit trail.

## V1 policy assistant

V1 remains available and behaviorally frozen. It:

1. Validates and extracts page-level text from searchable PDFs.
2. Creates page-aware chunks and a local Unicode-aware BM25 index.
3. Retrieves the strongest policy evidence for a question.
4. Produces a concise deterministic fact when evidence is unambiguous, or asks a
   private Ollama model for structured simplification.
5. Validates claims and renders backend-owned citations such as
   `policy.pdf, p. 3`.
6. Refuses to invent an answer when supporting evidence is unavailable.

Example:

```text
Question: What is my notice period?
Answer:   Your notice period is 45 working days.
Source:   Appointment Letter.pdf, p. 3
```

## Reproducible sample policy

The repository includes a polished, searchable, fictional policy fixture at
`output/pdf/AskMyPolicy-Sample-Employee-Policy.pdf`. It contains leave, remote
work, travel/meal reimbursement, notice-period, confidentiality, and security
incident rules across three pages. It is safe for demos and automated QA; it is
not a real company policy.

Regenerate it deterministically with:

```bash
source .venv/bin/activate
python scripts/generate_sample_policy_pdf.py
```

The real full-stack and production Playwright journeys upload this PDF, ask
`What is the travel reimbursement limit?`, verify `INR 2,500 per approved trip`
in the answer, and require the application-owned citation
`AskMyPolicy-Sample-Employee-Policy.pdf, p. 2`.

## Architecture

```text
Next.js static interface
├── /                         V1 policy assistant
└── /portal                   V2 role-aware HR workspace
          |
          v
FastAPI
├── /api/*                    protected V1 contract
└── /api/v2/*                 HRMS API
    ├── auth / dashboard / employees
    ├── leave / reimbursements / tickets / notifications / audit
    ├── persistent company policies
    └── LangGraph employee action and knowledge assistant
          |
          +--> SQLAlchemy --> SQLite local / PostgreSQL production
          +--> LangGraph deterministic action workflows
          +--> local PDF extraction and lexical retrieval
          └--> private Ollama for supported policy synthesis
```

Only retrieved policy excerpts are sent to Ollama. The model receives no
database connection, write tool, arbitrary query tool, or cross-company data.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS, Lucide icons |
| Backend | Python 3.14, FastAPI, Uvicorn, Pydantic |
| Persistence | SQLAlchemy 2, SQLite locally, PostgreSQL via psycopg in production |
| Agent orchestration | LangGraph with server-persisted workflow state |
| PDF processing | pypdf |
| Retrieval | Local Unicode-aware BM25-style ranking |
| Optional model runtime | Private Ollama with `gemma3:270m` |
| Testing | pytest, pytest-cov, Playwright |
| Packaging/deployment | Multi-stage Docker image; Railway-ready |

No OpenAI API key, Mem0 service, or external vector database is required.

## Project structure

```text
AskMyPolicy/
├── askmypolicy/              # Trusted V1 PDF, retrieval, RAG, citations
├── backend/
│   ├── routers/              # V1 API
│   └── v2/                   # HRMS database, auth, services, routes
├── frontend/
│   ├── app/                  # V1 UI
│   ├── app/portal/           # V2 route
│   ├── app/v2/               # V2 portal, API client, types
│   └── e2e/                  # V1 + V2 browser tests
├── output/pdf/               # Searchable fictional policy QA fixture
├── scripts/                  # Deterministic fixture generators
├── tests/                    # Python unit/integration/security tests
├── deploy/ollama/            # Private Railway Ollama service
├── problemstatement.md       # V1 specification
├── v1_compatibility_contract.md
├── v2_problemstatement.md
├── v2_architecture.md
├── v2_data_model.md
├── v2_edgecase.md
├── v2_implementation_plan.md
└── v2_verification_report.md # Created after final V2 verification
```

## Local development

### Prerequisites

- Python 3.14
- Node.js 22 and npm
- Ollama only for questions that require model-based policy simplification

### Install

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
cd frontend
npm ci
cd ..
cp .env.example .env
```

The local HRMS database defaults to `askmypolicy_v2.db`, which is ignored by
Git. Relevant configuration:

```dotenv
V2_DATABASE_URL=sqlite:///./askmypolicy_v2.db
V2_SESSION_TTL_SECONDS=28800
V2_COOKIE_SECURE=false

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_CHAT_MODEL=gemma3:270m
OLLAMA_REQUEST_TIMEOUT_SECONDS=30
RAG_MIN_SIMILARITY=0.10
RAG_TOP_K=2
SESSION_TTL_SECONDS=1800
```

Use `V2_COOKIE_SECURE=true` behind production HTTPS. For durable production
storage, set `V2_DATABASE_URL` to a `postgresql://...` or
`postgresql+psycopg://...` connection string.

### Run

Terminal 1, from the project root:

```bash
source .venv/bin/activate
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm run dev
```

Open:

- V1: http://localhost:3000
- V2: http://localhost:3000/portal
- API docs: http://localhost:8000/docs

Next.js proxies `/api/*` to FastAPI during development. The combined production
image serves the static export from FastAPI.

## API overview

V1 contracts remain unchanged: `/api/health`, `/api/documents`,
`/api/documents/status`, and `/api/chat`.

V2 resources are under `/api/v2`:

| Area | Endpoints |
|---|---|
| Authentication | `/auth/bootstrap`, `/auth/login`, `/auth/me`, `/auth/change-password`, `/auth/logout` |
| Workspace | `/health`, `/dashboard` |
| People | `/employees`, `/employees/import/preview`, `/employees/import` |
| Leave | `/leave/types`, `/leave/balances`, `/leave/requests`, request decision/cancel routes |
| Helpdesk | `/tickets` and `/tickets/{id}` |
| Reimbursements | `/reimbursements`, cancellation, and decision routes |
| Updates/governance | `/notifications`, `/audit` |
| Knowledge/AI | `/policies`, `/assistant`, `/assistant/history`, `/assistant/reset` |

Interactive request/response schemas are documented in FastAPI’s `/docs` page.

## Testing and verification

Tests mock every Ollama call and make no billable model requests.

```bash
source .venv/bin/activate
python -m pytest --cov=askmypolicy --cov=backend.v2 --cov-report=term-missing --cov-fail-under=85
python -m compileall -q askmypolicy backend tests scripts
python -m pip check

cd frontend
NEXT_STATIC_EXPORT=1 npm run build
```

With FastAPI on port 8000 and Next.js on port 3000:

```bash
cd frontend
npm run test:e2e
```

The suite verifies V1 compatibility, multi-tenant access isolation, password and
session behavior, atomic imports, leave balance integrity, direct-report
authorization, private tickets and notifications, audit events, policy
deduplication, fail-closed AI answers, a real searchable PDF response with an
exact page citation, and desktop/mobile portal flows.

The opt-in production recording uses a unique realistic fictional company and
one continuous HR → employee → manager → HR → employee journey. Set
`PLAYWRIGHT_SLOW_MO=100` with `PLAYWRIGHT_VIDEO=1` for a readable video; the
exact command and covered sections are recorded in `v2_verification_report.md`.

## Security and privacy

- Every V2 business record is company-scoped; employee-level queries apply an
  additional authenticated subject/direct-report check.
- Passwords use unique salts and PBKDF2-HMAC-SHA256. Session cookies contain
  opaque random tokens; only SHA-256 token hashes are stored.
- V1 and V2 use separate HTTP-only, same-site cookies.
- Temporary passwords block HRMS access until changed.
- Mutations use transactions; CSV import is all-or-nothing.
- Leave approval uses a conditional state transition so repeated/concurrent
  decisions cannot deduct a balance twice.
- Policy text and user questions are untrusted data. Citations come from trusted
  backend metadata, not model-written references.
- Chat writes require a deterministic workflow preview and explicit confirmation;
  confirmed actions reuse protected service functions and refuse cross-employee
  data access.
- Raw policy files, passwords, session tokens, and personal data are not logged.

## Current Phase-1 limits

- Searchable PDFs are supported; OCR and visual table reconstruction are not.
- Email delivery, password-reset email, MFA, and SSO are not yet included.
- SQLite is for local evaluation. A durable production rollout should use
  PostgreSQL, managed backups, Alembic migrations, and row-level security.
- Payroll, attendance hardware, performance scoring, recruitment, benefits
  administration, receipt object storage, and arbitrary AI-executed database
  actions remain outside the current scope.
- The private 270M model is intentionally small; deterministic retrieval and
  exact evidence fallback remain the source of truth.

## Source-of-truth documents

- [V1 problem statement](problemstatement.md)
- [V1 edge cases](edgecase.md)
- [V1 implementation plan](implementation_plan.md)
- [V1 verification](verification_report.md)
- [V1 compatibility contract](v1_compatibility_contract.md)
- [V2 problem statement](v2_problemstatement.md)
- [V2 architecture](v2_architecture.md)
- [V2 data model](v2_data_model.md)
- [V2 edge cases](v2_edgecase.md)
- [V2 implementation plan](v2_implementation_plan.md)
- [V2 verification](v2_verification_report.md)
