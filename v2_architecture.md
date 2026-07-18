# AskMyPolicy HRMS V2 Architecture

## Architectural style

V2 remains a modular monolith so V1 compatibility, transactions, and deployment
stay understandable. V2 modules have independent routes/services but share one
FastAPI process and database.

```text
Next.js
├── /                 V1 policy assistant
└── /portal           V2 HRMS portal
          |
          v
FastAPI
├── /api/*            protected V1 contract
└── /api/v2/*
    ├── auth
    ├── dashboard
    ├── employees
    ├── leave
    ├── tickets
    ├── notifications
    ├── policies
    ├── assistant
    └── audit
          |
          +--> SQLAlchemy --> SQLite local / PostgreSQL production
          +--> V1 PDF processing and local retrieval
          +--> Private Ollama only for supported policy synthesis
```

## Module boundaries

- `backend/v2/database.py`: engine/session lifecycle and schema initialization.
- `backend/v2/models.py`: tenant-aware persistence models.
- `backend/v2/security.py`: password/session hashing and cookie settings.
- `backend/v2/auth.py`: authenticated principal and role dependencies.
- `backend/v2/schemas.py`: Pydantic request/response contracts.
- `backend/v2/services/`: transactional business rules and audit creation.
- `backend/v2/routers/`: thin HTTP adapters.
- `frontend/app/portal/`: role-aware portal entry point.
- `frontend/app/v2/`: V2 API client, hooks, types, and components.

## Authorization rules

| Resource | Employee | Manager | HR admin |
|---|---|---|---|
| Own profile/balance | Read | Read own | Read company |
| Employee directory | No | Direct reports | Company |
| Leave request | Create/read/cancel own | Own + decide direct reports | Company + decide |
| Ticket | Create/read own | Create/read own | Company + update |
| Notifications | Own | Own | Own |
| Policies/assistant | Read | Read | Upload/read |
| Audit | No | No | Company read |

All queries include `company_id`; employee-scoped queries also include the
principal employee ID. Role checks are repeated in service functions.

## Authentication

The `hrms_session` cookie contains an opaque random token. Only its SHA-256 hash
is stored. Passwords use unique salts and PBKDF2-HMAC-SHA256. Login rotates the
session token; logout deletes the server session and cookie. V1 `session_id` is
independent.

## AI boundary

The Phase-1 assistant first classifies safe read-only intents locally:

- profile summary
- leave balances
- leave request status
- HR ticket status
- unread notifications

Other questions are routed to the authenticated company's policy corpus. The
model receives selected policy excerpts only. It never receives a database
connection, arbitrary SQL tool, write tool, salary field, or cross-tenant data.

## Persistence and migrations

Phase 1 creates the initial schema idempotently at startup. Before production
rollout beyond a controlled pilot, Alembic migrations and PostgreSQL row-level
security become mandatory. SQLite is only the local/test default.

