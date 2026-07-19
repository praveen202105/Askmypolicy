# AskMyPolicy Implementation Plan

## Proposed architecture

AskMyPolicy is a layered Next.js 16 and FastAPI application deployed with a private Ollama service on Railway. The Next.js static export owns presentation; FastAPI serves the frontend and same-origin `/api` routes. Uploaded documents, chunks, the lexical index, and chat live in cookie-scoped server memory with TTL eviction. `ollama_gateway.py` contains the single answer-generation path so automated tests can replace it without network access.

```text
Next.js browser UI -> same-origin FastAPI routes
    -> HTTP-only session cookie -> in-memory TTL session store
    -> PDF validation/extraction -> page-aware chunking
    -> local Unicode-aware lexical index
    -> context-isolated query -> phrase-aware BM25-style retrieval
    -> structured answer gateway -> structural citation validation
    -> deterministic claim-support validation -> local citation renderer
```

The pipeline is fail-closed. No answer is presented as grounded unless retrieval passes the relevance threshold, every factual claim references known sources, and deterministic support checks confirm its terms and numeric facts occur in the cited evidence.

## Project structure

```text
AskMyPolicy/
├── askmypolicy/
│   ├── __init__.py
│   ├── config.py
│   ├── errors.py
│   ├── gateway.py
│   ├── models.py
│   ├── pdf_processing.py
│   ├── chunking.py
│   ├── retrieval.py
│   ├── citation_validation.py
│   ├── prompts.py
│   ├── ollama_gateway.py
│   ├── rag.py
│   ├── session.py
│   └── presentation.py
├── backend/
│   ├── main.py
│   ├── dependencies.py
│   ├── schemas.py
│   ├── session_store.py
│   └── routers/
│       ├── documents.py
│       └── chat.py
├── frontend/
│   ├── app/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── layout.tsx
│   │   └── page.tsx
│   ├── package.json
│   ├── package-lock.json
│   ├── next.config.ts
│   └── tsconfig.json
├── tests/
│   ├── conftest.py
│   ├── test_pdf_processing.py
│   ├── test_chunking.py
│   ├── test_retrieval.py
│   ├── test_ollama_gateway.py
│   ├── test_citation_validation.py
│   ├── test_rag.py
│   └── test_session.py
├── deploy/ollama/
│   ├── Dockerfile
│   └── start.sh
├── Dockerfile
├── .dockerignore
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── problemstatement.md
├── edgecase.md
├── implementation_plan.md
└── verification_report.md
```

## Data flow

1. The Next.js client uploads selected PDFs as multipart form data to `POST /api/documents`.
2. FastAPI assigns an HTTP-only `session_id` cookie. The session layer computes an order-independent signature; a changed signature invalidates the active corpus/chat, while an unchanged signature is a no-op.
3. On **Process documents**, the PDF layer validates all inputs and deduplicates them by SHA-256.
4. Page text is normalized and converted to page-bounded chunks with source metadata.
5. The application activates the local chunk index after complete validation and extraction; no model or network call is needed.
6. A validated self-contained question forms its own retrieval query. Bounded recent context is included only for anaphoric or generic follow-ups.
7. The retrieval layer normalizes Unicode terms, ranks chunks with phrase-aware BM25-style lexical relevance, and consolidates duplicate text while merging source locations.
8. If no result passes the threshold, the orchestrator returns deterministic insufficient evidence.
9. After indexing, local topic/heading analysis derives up to five corpus-specific suggested questions; the backend returns the same suggestions after a page reload.
10. A single-topic search prefers an explicit topic heading and returns one focused cited result locally, preventing incidental homonyms from appearing. A unique direct phrase match returns a concise deterministic duration fact when the clause explicitly contains one; otherwise it returns the focused cited sentence. The complete original excerpt remains attached as evidence. Other answer calls receive only the question, relevant bounded history, and delimited retrieved evidence with short aliases (`S1`, `S2`).
11. The gateway maps aliases back to trusted source IDs. The orchestrator validates citations and locally rejects claims whose key terms or numeric facts are absent; invalid, failed, or timed-out generation is replaced by verbatim cited evidence.
12. Presentation code converts trusted source metadata to filename/page citations; FastAPI serializes it and React renders answer/evidence panels.

## RAG pipeline decisions

- No embedding model: indexing and retrieval run locally in the FastAPI process.
- Default generation model: Ollama `gemma3:270m` for the 1 GB Railway Trial RAM limit, configurable by environment.
- Chunk target: 600 characters; overlap: 80; chunks never cross page boundaries.
- Ollama request timeout: one 30-second attempt with no automatic retries; retrieved evidence becomes the cited fallback on timeout or provider failure.
- Retrieval: pure-Python BM25-style relevance, top two unique chunks by default (configurable up to six), minimum normalized score 0.10.
- Generation is capped at 256 tokens; deterministic citation validation adds no second model request.
- Context: current question plus at most three recent exchanges, capped at 1,200 characters.
- Structured statuses: `answered`, `clarification_needed`, `conflicting_evidence`, `insufficient_evidence`, `out_of_scope`, and `legal_advice_refused`.
- Ollama chat-completions calls use strict Pydantic JSON Schemas and temperature zero.
- The schema sent to llama.cpp omits nested string/array repetition bounds that
  exceed its grammar-complexity safeguard; the full Pydantic limits remain
  enforced when parsing every response.
- Citations are never trusted from free-form output. The model sees short request-local aliases, which the application maps back to stable metadata.
- A claim with no citations, an unknown source ID, an empty answer payload, unsupported terms/numbers, or a malformed response is discarded. When retrieval evidence exists, the UI shows only exact cited excerpts as a safe fallback.

## Module responsibilities

- `config.py`: typed environment-backed settings and all limits/defaults.
- `errors.py`: stable error codes and safe messages for documents, configuration, API stages, validation, and verification.
- `gateway.py`: provider-neutral protocol consumed by the RAG orchestrator and test fakes.
- `models.py`: immutable document/chunk/retrieval types and Pydantic answer/audit schemas.
- `pdf_processing.py`: filename/MIME/signature/size validation, SHA-256, pypdf extraction, Unicode cleanup, skipped-page warnings, and corpus limits.
- `chunking.py`: deterministic page-aware overlapping chunks and source IDs.
- `retrieval.py`: Unicode token normalization, phrase-aware BM25-style scoring, thresholding, ranking, and exact-text consolidation with merged locations.
- `citation_validation.py`: deterministic source-ID, lexical-support, and numeric-fact validation.
- `prompts.py`: compact higher-priority grounding, injection resistance, simple-language, conflict, and legal instructions.
- `ollama_gateway.py`: private-service client creation, one strict JSON Schema answer call, local audit delegation, response parsing, and safe provider error mapping.
- `rag.py`: question validation, context building, local retrieval orchestration, structural citation checks, support enforcement, and fail-closed results.
- `session.py`: pure corpus signature/state transition helpers retained for core tests.
- `presentation.py`: local citation formatting and render-ready answer/excerpt structures.
- `suggestions.py`: deterministic PDF-topic/heading detection and content-derived starter questions without model access.
- `backend/main.py`: FastAPI application, session-cookie middleware, lifespan state, CORS, API router registration, and production static-file mount.
- `backend/routers/`: document upload/status/health and chat/clear HTTP endpoints.
- `backend/session_store.py`: thread-safe cookie-scoped in-memory sessions with TTL eviction.
- `frontend/app/`: responsive Next.js/React uploader, corpus status, chat, backend-provided PDF-derived questions, citations, evidence, notices, and API client.

## Security controls

- No OpenAI API key dependency; only the private Railway Ollama URL and model names are configured.
- Raw files and all derived data remain in cookie-scoped application memory.
- No shared frontend or backend caching of sensitive content.
- Strict count/byte/page/text/question/context/chunk limits.
- Extension, MIME, magic-byte, parseability, and encryption validation.
- Sanitized basenames and escaped React rendering only.
- Uploaded/user content is delimited as untrusted data under higher-priority developer instructions.
- Only retrieved excerpts are sent for answer generation; indexing, retrieval, and citation validation remain local, and Ollama is reachable only inside the Railway project.
- Ollama models persist on a volume mounted at `/root/.ollama`; uploaded PDFs and chat are not persisted.
- Application-owned citation mapping and deterministic post-generation support validation.
- Safe typed errors prevent stack traces and raw provider details from reaching users.

## Testing strategy

- Unit-test pure PDF validation, normalization, chunking, retrieval, state, and presentation functions.
- Use pypdf-generated blank/encrypted fixtures and fake readers/pages for extraction edge cases.
- Inject a fake gateway into the RAG service for answer, local-audit, error, and call-count tests.
- Mock Ollama-compatible client methods at the gateway boundary for error mapping and request-shape assertions.
- Verify prompt boundaries and that malicious content remains in low-authority/untrusted fields.
- Cover every critical/high row in `edgecase.md` and the two medium Unicode/language rows.
- Keep network disabled by design: tests instantiate no real Ollama client unless it is fully mocked.
- Require at least 85% line coverage for `askmypolicy`.
- Run Python compilation/import/dependency checks, TypeScript/Next.js production builds, FastAPI health checks, and Playwright browser tests after tests.

## Ordered implementation checklist

- [x] Create the complete problem statement and measurable acceptance criteria.
- [x] Create the complete edge-case behavior/test matrix.
- [x] Create the architecture and implementation plan.
- [x] Add pinned runtime/development configuration and safe environment examples.
- [x] Implement typed configuration, errors, and domain models.
- [x] Implement secure PDF validation, extraction, normalization, deduplication, and limits.
- [x] Implement deterministic page-aware chunking.
- [x] Implement local BM25-style retrieval, thresholds, ranking, and duplicate consolidation.
- [x] Implement a compact security-focused answer prompt and deterministic citation validation.
- [x] Implement the injectable single-call Railway Ollama structured-output gateway and safe error mapping.
- [x] Implement RAG orchestration, contextual follow-ups, citation validation, and fail-closed behavior.
- [x] Implement session transitions and local citation presentation.
- [x] Implement the original Streamlit upload, indexing, chat, citation, clearing, and error UI.
- [x] Add automated coverage for all PDF edge cases.
- [x] Add automated coverage for question, injection, retrieval, citation, and conflict cases.
- [x] Add automated coverage for provider errors and session/idempotence cases.
- [x] Run the full test suite with at least 85% core coverage and fix failures.
- [x] Run compilation, import, dependency, frontend production-build, and API health checks.
- [x] Audit the implementation against `problemstatement.md` and tests against `edgecase.md`.
- [x] Mark this checklist complete and create `verification_report.md` with actual results.
- [x] Migrate the active provider from OpenAI to private Railway Ollama.
- [x] Add application and Ollama production container definitions with model bootstrap.
- [x] Verify the Ollama migration with mocked requests and application health checks.
- [x] Provision Railway services, attach the model volume, and expose the application domain.
- [x] Verify live model readiness and the public application health endpoint.
- [x] Remove remote embeddings and the second model-based citation-audit call.
- [x] Add Unicode-aware local retrieval and numeric/lexical claim-support tests.
- [x] Deploy the optimized single-call pipeline and verify live service health.
- [x] Add short model-facing source aliases and an exact-evidence fallback for invalid structured claims.
- [x] Add zero-model-call handling for generic and single-topic search fragments.
- [x] Deploy and verify the cited-fallback production fix.
- [x] Migrate the web framework from Streamlit to a Next.js static frontend plus FastAPI API/session layer.
- [x] Build and type-check Next.js, compile/import FastAPI, and run the core Python suite.
- [x] Deploy the combined framework image and verify homepage, API health, session cookie, and corpus-status endpoint.
- [x] Add corpus-aware sample questions and restore them after chat clearing.
- [x] Add and pass Playwright coverage for sample questions, the full upload/chat/clear flow, disabled controls, API errors, multiple uploads, and health.
- [x] Fix Python 3.14 multipart upload handling and add a real FastAPI upload/session integration test.
- [x] Normalize nested/non-JSON API failures, display indexing errors, and restore corpus UI state after reload.
- [x] Remove Ollama retries, cap generation at 30 seconds, and return exact cited evidence after provider timeout/failure.
- [x] Replace the hardcoded question list with deterministic questions derived from indexed PDF topics and headings.
- [x] Run and verify a real production upload, generated suggestions, exact expense question, citation, chat clear, and corpus restoration flow.
- [x] Isolate retrieval history to true contextual follow-ups and add exact ordered-phrase ranking.
- [x] Add a no-model focused response for a unique direct phrase match.
- [x] Add notice-period regressions covering unrelated history, partial phrase distractors, page-3 citation, and zero gateway calls.
- [x] Replace raw duration-clause answers with concise deterministic wording while preserving complete cited evidence.
- [x] Add notice-period and probation-period concise-answer regression tests.
- [x] Disambiguate employee leave from “leave the organization” and CTC leave-encashment text.
- [x] Add a real-text regression that keeps only the page-2 Leave heading and excludes page-6 CTC evidence.

## Completion status

Implementation and deployment completed on 2026-07-19. The production web layer is a Next.js 16 static export served by FastAPI with same-origin APIs and cookie-scoped in-memory sessions. The optimized RAG pipeline retains local retrieval, deterministic support checks, short source aliases, and verbatim evidence fallback. Retrieval history is restricted to genuine contextual follow-ups; self-contained questions use phrase-aware ranking, supported numeric durations are rendered as concise deterministic facts, and single-topic searches prefer an explicit matching section heading over incidental homonyms. The complete cited clause remains available in expandable evidence. Suggested questions are derived from the active PDF corpus and restored with its session state; no hardcoded production question list remains. Local verification reports 80 passing Python tests at 96.30% coverage and 13 passing Playwright browser tests; Python compilation/imports/dependencies and the Next.js TypeScript production build pass. Railway app deployment `010065ea-459f-44e5-8867-776786ce2f46` and unchanged Ollama deployment `e909dd84-ae13-4c9c-b96a-521819608e74` both report `SUCCESS`. A real production flow verified that “leaves?” returns one concise page-2 Leave Policy answer in 0.71 seconds and excludes the page-6 CTC/“leave the organization” false positive.
