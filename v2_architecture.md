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
    ├── reimbursements
    ├── tickets
    ├── notifications
    ├── policies
    ├── assistant/history/reset
    └── audit
          |
          +--> SQLAlchemy --> SQLite local / PostgreSQL production
          +--> V1 PDF processing and local retrieval
          +--> LangGraph deterministic action orchestration
          +--> Private Ollama only for supported policy synthesis
```

## Module boundaries

- `backend/v2/database.py`: engine/session lifecycle and schema initialization.
- `backend/v2/models.py`: tenant-aware persistence models.
- `backend/v2/security.py`: password/session hashing and cookie settings.
- `backend/v2/auth.py`: authenticated principal and role dependencies.
- `backend/v2/schemas.py`: Pydantic request/response contracts.
- `backend/v2/services.py`: transactional business rules and audit creation.
- `backend/v2/agent.py`: LangGraph intent, slot, preview, confirmation, and
  dispatch graph; it never writes business rows directly.
- `backend/v2/router.py`: thin authenticated HTTP adapters.
- `frontend/app/portal/`: role-aware portal entry point.
- `frontend/app/v2/`: V2 API client, hooks, types, and components.

## Authorization rules

| Resource | Employee | Manager | HR admin |
|---|---|---|---|
| Own profile/balance | Read | Read own | Read company |
| Employee directory | No | Direct reports | Company |
| Leave request | Create/read/cancel own | Own + decide direct reports | Company + decide |
| Reimbursement | Create/read/cancel own | Own + decide direct reports | Company + decide |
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

## AI and action boundary

The assistant classifies personal read intents locally:

- profile summary
- leave balances
- leave request status
- HR ticket status
- reimbursement status
- unread notifications

Employee action intents enter a compiled LangGraph state machine. Each node
performs one bounded operation: route an intent, merge validated slots, request
missing fields, present a preview, or dispatch a confirmed operation. Workflow
state and messages are scoped by `company_id` and `user_id` in PostgreSQL.

The graph dispatches confirmed writes to existing service functions, so API and
chat actions share authorization, validation, transaction, notification, and
audit rules. No LLM decides permissions or calls SQL. Policy questions alone
are routed to the authenticated company's corpus; the private model receives
selected excerpts only and citations remain backend-owned.

```text
employee message
      |
      v
LangGraph router --> knowledge read --> local data / grounded policy RAG
      |
      +--> collect missing typed fields
                |
                v
          preview + confirm
                |
                v
       authorized service function --> transaction + audit + notification
```

## Persistence and migrations

Phase 1 creates the initial schema idempotently at startup. Before production
rollout beyond a controlled pilot, Alembic migrations and PostgreSQL row-level
security become mandatory. SQLite is only the local/test default.
