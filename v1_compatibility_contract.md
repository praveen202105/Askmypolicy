# AskMyPolicy V1 Compatibility Contract

## Purpose

V2 must extend AskMyPolicy without changing the behavior used by the deployed
V1 policy assistant. The Git tag `v1.0.0` is the immutable V1 reference.

## Protected browser behavior

- `/` remains the V1 PDF policy assistant.
- Users can upload up to five searchable PDFs, process them, ask questions,
  inspect filename/page citations, clear chat, and restore corpus status.
- Existing privacy, error, no-evidence, and legal-advice messages remain valid.
- V2 UI is added under `/portal`; it does not replace `/`.

## Protected API behavior

The following routes and response shapes remain backward-compatible:

- `GET /api/health`
- `POST /api/documents`
- `GET /api/documents/status`
- `POST /api/chat`
- `DELETE /api/chat`

V2 endpoints use `/api/v2/*`. V1 schemas must not gain new required request
fields or lose existing response fields.

## Protected runtime behavior

- V1 continues to start when V2 database configuration is absent.
- V1 tests require no database or live Ollama service.
- V2 authentication uses a separate `hrms_session` cookie and cannot read or
  overwrite the V1 `session_id` cookie.
- A V2 failure must not make `/api/health` or the V1 frontend unavailable.

## Required compatibility verification

1. All pre-V2 Python tests pass unchanged.
2. All pre-V2 Playwright tests pass unchanged.
3. V1 API contract tests compare the protected routes and core response keys.
4. `/` renders the V1 interface and `/portal` renders V2 independently.
5. A V2 login/logout cycle does not change V1 corpus or chat state.

