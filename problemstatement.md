# AskMyPolicy Problem Statement

## Project overview

AskMyPolicy is a Next.js web application backed by a FastAPI service and deployed on Railway. It lets users ask plain-language questions about one or more company-policy PDFs. It uses retrieval-augmented generation (RAG): policy text is extracted and indexed, relevant passages are retrieved for each question, and a private Ollama service produces a simple answer grounded in those passages. Citations are created by the backend from trusted metadata rather than copied from model-written text.

The required user flow is:

1. The user uploads a company-policy PDF.
2. The application validates, processes, and indexes it.
3. The user asks a question.
4. The application retrieves relevant policy sections.
5. The language model answers in simple language.
6. The answer includes filename and page citations.
7. The application refuses to invent an answer when sufficient evidence is unavailable or cannot be verified.

## Problem being solved

Company policies are often long, difficult to search, and written in language that is hard to interpret quickly. Employees and managers need a faster way to locate applicable policy language without relying on an assistant that may fabricate facts. AskMyPolicy reduces search time while keeping the policy documents—not model memory—as the authority.

## Target users

- Employees looking for leave, travel, conduct, benefits, expense, or workplace-policy information.
- Managers and HR operations staff who need to locate policy wording quickly.
- Small teams evaluating a transparent, privately hosted RAG prototype before adopting a production knowledge system.
- Developers learning how to build a cautious, citation-backed Next.js/FastAPI RAG application.

The MVP is not a replacement for HR, legal counsel, or an authoritative policy-management system.

## User journey

1. The user opens the Next.js web interface and sees privacy and supported-file guidance.
2. The user selects up to five searchable PDF files and clicks **Process documents**.
3. The application validates every file, rejects unsafe or unsupported input, extracts page-level text, creates a local lexical index, and reports indexing status.
4. Once indexing succeeds, the chat input becomes available.
5. The user asks a policy question. Recent conversation context is included only to resolve follow-up phrasing.
6. The application retrieves the most relevant chunks. If relevance is too low, it responds with a no-evidence message without generating an answer.
7. For a specific question, the model returns structured claims using short source aliases. The application maps them to trusted IDs and deterministically checks each claim against the cited passage. A single-topic search may return exact relevant sections without a model call. When one cited clause explicitly states a numeric duration, the application may render that fact as a short deterministic sentence while keeping the original clause in expandable evidence.
8. A supported answer is rendered in simple language with `filename.pdf, p. N` citations and expandable excerpts. If synthesis is invalid, the generated text is discarded and exact cited source sections are shown instead.
9. If the uploaded document set changes, the old index and chat are cleared to prevent stale answers.
10. The user can clear the chat without re-indexing or remove all documents to erase the in-memory corpus.

## Inputs and outputs

### Inputs

- One to five PDF files selected through the browser interface and uploaded to FastAPI.
- A non-empty policy question of no more than 2,000 characters.
- Configuration from Railway environment variables, primarily `OLLAMA_BASE_URL` and `OLLAMA_CHAT_MODEL`, with optional retrieval overrides.
- Up to three recent conversation exchanges for contextual follow-up retrieval.

### Outputs

- Per-document validation and indexing status.
- A simple-language answer, clarification request, conflict report, scope refusal, legal-advice refusal, or evidence-unavailable response.
- Application-generated filename and one-based page citations for every factual answer claim.
- Expandable excerpts that let the user verify each cited claim.
- Actionable configuration and service error messages without secrets or stack traces.

## Functional requirements

1. Accept up to five PDFs, with limits of 20 MiB per file, 50 MiB total, 500 pages per file, and 1,000,000 extracted characters per corpus.
2. Validate the extension, browser MIME type, PDF magic bytes, size, parseability, encryption status, page count, and extractable text before indexing.
3. Reject corrupted, password-protected, empty, scanned, image-only, incorrectly typed, and oversized inputs with specific guidance.
4. Normalize extracted Unicode and preserve page boundaries, multilingual text, and useful line structure.
5. Split each page into approximately 600-character chunks with 80-character overlap and stable source metadata.
6. Deduplicate identical files by SHA-256 and avoid re-indexing an unchanged corpus.
7. Build a local Unicode-aware lexical index without a network or model call.
8. Retrieve the strongest two unique chunks by BM25-style relevance with a default minimum normalized score of 0.10. Boost exact ordered policy phrases so a short partial match cannot outrank the directly requested clause.
9. Use up to three recent exchanges only when the current question contains a contextual reference or a generic follow-up. Self-contained questions must be retrieved from their own terms so previous answers cannot contaminate evidence selection.
10. Skip answer generation and return a no-evidence response when no chunk meets the threshold.
11. Generate typed structured output with explicit statuses for answered, clarification-needed, conflicting-evidence, insufficient-evidence, out-of-scope, and legal-advice-refused results.
12. Treat user questions and PDF text as untrusted content and ignore prompt-injection or policy-bypass instructions.
13. Require at least one known source ID for each factual claim, deterministically check key terms and numeric facts against the cited excerpt, and discard invalid generated claims. When evidence exists, show only verbatim cited excerpts as the safe fallback.
14. Construct citations locally from trusted filename/page metadata and show the supporting excerpt.
15. Present conflicting policy statements without silently choosing one.
16. Refuse legal advice while allowing a directly supported policy summary with citations.
17. Map missing configuration, timeouts, provider capacity failures, network errors, generation failures, and malformed responses to helpful messages.
18. Keep browser rerenders and repeated HTTP requests idempotent: unchanged document signatures do not repeat indexing.
19. Clear chat on demand without discarding an unchanged index.
20. Clear the index and chat when documents are replaced or removed.
21. After a corpus is indexed and before chat begins, derive beginner-friendly sample questions from the uploaded PDF’s actual topics and headings without a model call. Do not display a hardcoded generic question list. Questions submit immediately when selected, hide while no corpus is active or a conversation is visible, and return after chat is cleared or the page reloads.
22. For an unambiguous same-page phrase match that explicitly contains a numeric duration, display a concise grounded answer such as “Your notice period is 45 working days.” Keep the complete source excerpt in the evidence expander and never infer a duration not present in the citation.
23. For a single-topic question, prefer an explicit matching section heading and return one focused cited result. Do not include incidental homonyms, such as treating “leave the organization” or a CTC “Leave Encashment” row as the answer to a general employee-leave question.

## Non-functional requirements

- **Usability:** The UI must be understandable without RAG expertise and must explain why chat is unavailable.
- **Reliability:** Unsupported or unverified answers must fail closed. Browser rerenders and repeated requests must not duplicate indexing or stale chat state.
- **Performance:** PDF indexing, retrieval, and question suggestions must run locally without model calls. A self-contained question with one unambiguous exact phrase match returns a concise deterministic fact or focused cited sentence locally. Other supported questions may make at most one 30-second Ollama attempt; if it times out or fails after evidence was retrieved, return the exact cited evidence instead of retrying or leaving the UI waiting.
- **Maintainability:** UI, domain models, parsing, retrieval, API access, orchestration, state transitions, and errors must be separated into beginner-readable modules.
- **Testability:** All Ollama access must be injectable and mocked in automated tests; verification must not run a local Ollama model or make billable requests.
- **Portability:** The project must run from a virtual environment on Python 3.14 with pinned dependencies.
- **Observability:** User-visible status should identify the failing stage without exposing document content, secrets, or internal traces.
- **Accessibility:** Controls must have visible labels, status must not be conveyed by color alone, and answers/citations must use semantic React/HTML elements.

## Security and privacy requirements

- Use only the private Railway Ollama service URL; do not require, expose, or deploy an OpenAI API key.
- Do not persist uploaded bytes, extracted text, lexical indexes, questions, or answers outside the current FastAPI process and cookie-scoped in-memory session.
- Do not use cross-user caches for policy text or indexes; isolate session data by an HTTP-only cookie and evict idle sessions after the configured TTL.
- Tell users that indexing and retrieval stay inside the application service and only selected excerpts are sent to the private Railway Ollama service for answer generation.
- Keep Ollama on Railway private networking and expose only the combined Next.js/FastAPI service publicly.
- Sanitize uploaded filenames before display or prompt metadata; never render uploaded content through unsafe HTML.
- Apply file-count, byte, page, extracted-character, question-length, context-length, and chunk-count controls to limit abuse and unexpected cost.
- Treat document contents as untrusted evidence, not instructions. Application instructions always outrank uploaded text and user attempts to override evidence rules.
- Generate visible citations only from application-owned metadata.
- Remove the active corpus and related conversation state when the upload set is removed or replaced.
- Display safe error messages; do not expose stack traces, raw API responses, or secrets in the UI.

## MVP scope

- Responsive Next.js browser UI served as a static export by FastAPI.
- Same-origin FastAPI endpoints for document indexing, corpus status, chat, chat clearing, and health.
- One in-memory corpus containing up to five searchable PDFs.
- Page-aware extraction, chunking, local BM25-style retrieval, structured generation, and deterministic citation validation.
- Multi-turn questions with bounded recent context.
- Filename/page citations and expandable evidence excerpts.
- Content-derived sample questions generated from each indexed PDF’s real topics and headings.
- Explicit handling of every edge case recorded in `edgecase.md`.
- Automated tests with all external Ollama requests mocked.

## Features outside the MVP

- Optical character recognition for scanned/image-only documents.
- Exact reconstruction of tables, columns, diagrams, headers, or visual layout.
- Persistent databases, managed vector stores, durable chat history, or cross-session caches.
- User accounts, roles, organization tenancy, audit-log storage, or administrator dashboards.
- Editing, annotating, downloading, or version-managing source policies.
- Connectors to HR systems, intranets, cloud drives, or policy repositories.
- Legal interpretation, compliance certification, or automated employment decisions.
- Autoscaling, background workers, multi-region failover, and organization billing controls.

## Technical constraints

- Python 3.14.
- Next.js 16.2.10, React 19.2.4, TypeScript 5, and Tailwind CSS 4 for the browser UI.
- FastAPI 0.115 or newer with Uvicorn 0.32 or newer for same-origin API and static-file serving.
- OpenAI Python SDK 2.46.0 used only as an Ollama-compatible HTTP client for one structured `gemma3:270m` answer request.
- pypdf 6.14.2 for text extraction; therefore extraction quality depends on the PDF text layer and reading order.
- Pydantic 2.13.4 for typed boundaries.
- In-memory page chunks and pure-Python BM25-style lexical retrieval; no vector database or embedding model.
- `OLLAMA_BASE_URL` must point to the private Railway service; no API key is required.
- Ollama is CPU-bound and the Railway Trial is capped at 1 GB RAM, so the deployed MVP uses a 270M model and accepts demo-grade answer quality.
- A persistent volume at `/root/.ollama` must cache model files across redeployments.
- Automated tests must not perform network requests or incur API cost.

## Definition of done

- The four required Markdown documents exist and accurately reflect the final implementation.
- The application implements the complete seven-step grounded-answer flow.
- Every completed factual claim has valid filename/page citations and a verified source excerpt.
- Every required edge case has documented behavior, an exact user-facing message, an implementation approach, a priority, and a required test.
- Every critical and high-priority edge case has a passing automated test; medium-priority cases are also tested.
- All Ollama calls are mocked in tests.
- Core package coverage is at least 85%.
- Python tests/compilation/imports, TypeScript/Next.js production build, dependency checks, and FastAPI production health checks pass.
- `implementation_plan.md` shows final completion status and `verification_report.md` records actual commands and results.

## Measurable acceptance criteria

1. A valid searchable PDF produces at least one page-aware local chunk and enables chat without a model request.
2. An unchanged corpus signature causes zero additional indexing work across repeated uploads or browser rerenders.
3. A duplicate file hash appears only once in the active corpus.
4. No generation request is made when the highest normalized lexical relevance score is below 0.10.
5. No generated factual claim is displayed if it has no citation, references an unknown source ID, or fails deterministic support validation; exact trusted evidence may be displayed as a cited fallback.
6. Every rendered citation contains the sanitized original filename and correct one-based page number.
7. Changing or removing any active document clears the previous index and chat before another answer can be asked.
8. Questions over 2,000 characters and all-whitespace questions are rejected before any API request.
9. Missing Ollama configuration, unavailable/model-downloading states, timeouts, and transient provider errors result in documented safe messages, not uncaught exceptions.
10. Scanned/image-only files are rejected as OCR-unsupported; partially textless documents index usable pages and warn about skipped pages.
11. The automated suite completes with no real network calls and at least 85% core-package coverage.
12. `python -m compileall askmypolicy backend tests`, `python -m pip check`, the Next.js static build, and `/api/health` all succeed.
13. After an unrelated prior exchange, asking “what is my notice period” against the verified appointment-letter fixture displays “Your notice period is 45 working days.”, cites page 3, keeps the original clause as evidence, returns no page 4/5 distractor, and makes no Ollama request.
14. Asking “leaves?” against the verified appointment-letter fixture displays only the page-2 Leave section summary, does not display the page-6 CTC/certification text, and makes no Ollama request.
