# AskMyPolicy Verification Report

**Verification date:** 2026-07-19
**Environment:** macOS, Python 3.14.5, Node.js 22 build image
**Result:** Complete, locally verified, and deployed successfully to Railway

## Implemented requirements

| Requirement | Implementation evidence | Verification evidence |
|---|---|---|
| Upload, validate, process, and index policy PDFs | `pdf_processing.py`, `chunking.py`, `rag.index_documents` | PDF, chunking, deduplication, limit, and indexing tests pass. |
| Support an in-memory multi-PDF corpus | `IndexedCorpus`, FastAPI `SessionStore`, HTTP-only session cookie, and content signature | Session signature, duplicate, replacement, TTL isolation, and removal behavior are implemented. |
| Retrieve relevant page-aware policy sections | Unicode-aware, exact-phrase-boosted BM25-style ranking with top-k, threshold, synonym handling, context isolation, and exact-text consolidation | Relevance, no-result, synonym, Unicode, multi-page, duplicate, partial-match distractor, and unrelated-history regression tests pass. |
| Answer in simple language through private Ollama | Ollama-compatible chat completions with strict Pydantic JSON Schemas, short request-local source aliases, and typed statuses | Gateway alias mapping, request shape, and all answer-status tests pass with mocked responses. |
| Include filename and page citations | Application-owned `SourceLocation` metadata and `presentation.prepare_answer` | Deterministic single/multi-document page-citation tests pass. |
| Refuse unsupported answers | Retrieval gate, structural source-ID checks, deterministic lexical/numeric support validation, and verbatim evidence fallback | Invalid generated claims are discarded; no evidence, low relevance, unknown citations, changed numbers, and exact fallback tests pass. |
| Handle follow-up context | Last three exchanges, bounded to 1,200 characters and included only for genuine contextual references | Recency, clipping, exclusion of older turns, true-follow-up inclusion, and self-contained-question isolation tests pass. |
| Report conflicts without resolving them | `conflicting_evidence` status requiring at least two validated claims | One-sided conflict fails closed; two-sided conflict preserves both documents/pages. |
| Refuse legal advice | `legal_advice_refused` status and fixed HR/counsel guidance | Legal refusal with and without a supported policy summary passes. |
| Resist user/document prompt injection | Higher-priority instructions, untrusted JSON payloads, structured claims, local citations | User and document injection strings remain data; fabricated sources fail closed. |
| Protect secrets and policy data | No OpenAI credential, private Ollama URL, no sensitive cache/persistence, sanitized names | No-key startup, private-backend UI, request-shape, filename, session-removal, and safe-error tests pass. |
| Deploy on Railway | Combined Next.js static export/FastAPI container plus private Ollama service and persistent model volume | Both deployments report `SUCCESS`; homepage, API health, session cookie, and corpus-status endpoint return HTTP 200. |
| Remain stable across client rerenders | Cookie-scoped server session, explicit indexing request, content signature, and active-corpus guard | Same-signature transitions are no-ops; changed signatures clear stale state. |
| Help first-time users begin a chat | `suggestions.py` derives questions from actual indexed terms/headings and FastAPI restores them with corpus status; the frontend contains no hardcoded production list | Topic-change unit tests, browser workflows, and a real production PDF confirm content-specific suggestions. |
| Provide helpful failure messages | Typed application errors and SDK exception mapping | Missing configuration, timeout, capacity, connection, model-readiness, generation, and parsing tests pass; embeddings have been removed. |

## Acceptance-criteria audit

1. Valid extracted page text produces deterministic page chunks and a local searchable index without a model request.
2. An unchanged upload signature is a no-op, and the UI refuses to re-index an already active signature.
3. Duplicate content hashes are parsed and indexed once, including when filenames differ.
4. Retrieval below the 0.10 default normalized lexical relevance threshold returns deterministic insufficient evidence with no generation call.
5. Uncited claims, fabricated source IDs, malformed conflicts, altered numeric facts, and failed deterministic support checks are never rendered; exact trusted excerpts replace invalid synthesis.
6. Citations are generated locally as `filename.pdf, p. N` from one-based page metadata.
7. Replacing or removing the active document set clears its index and chat before another question.
8. Empty and over-2,000-character questions are rejected before any API request.
9. Missing Ollama configuration and missing/downloading models produce stable safe messages. A configured Ollama generation gets one 30-second attempt with no retries; provider failure after successful retrieval returns exact cited evidence.
10. Scanned/image-only files are rejected as OCR-unsupported; readable pages in partial documents are indexed and empty pages are reported/skipped.
11. The single Ollama answer operation is injected/mocked in tests; the suite passed with 96.30% coverage, above the required 85%.
12. Python compilation/import/dependency checks, the Next.js TypeScript production build, Railway service health, homepage rendering, cookie creation, and API endpoint checks succeeded.
13. Suggested questions are derived from PDF topics/headings, remain hidden without a corpus, appear after indexing, submit immediately, and reappear after chat clearing or reload.
14. A self-contained notice-period question ignores unrelated page-5 chat history, exact phrase ranking selects the page-3 clause, and the visible answer is the concise deterministic fact “Your notice period is 45 working days.” The original clause remains in evidence and no Ollama request is made.
15. A single-topic “leaves?” question prefers the explicit page-2 Leave heading, returns one concise citation, and excludes page-6 CTC and “leave the organization” text.

## Test results

### Automated suite

Command:

```bash
.venv/bin/python -m pytest --cov=askmypolicy --cov-report=term-missing --cov-fail-under=85
```

Actual result:

```text
collected 80 items
80 passed in 0.89s
Required test coverage of 85% reached. Total coverage: 96.30%
```

The suite performs no real Ollama requests, starts no local model, and makes no billable API calls.

### Syntax and imports

Commands:

```bash
.venv/bin/python -m compileall -q askmypolicy backend tests
.venv/bin/python -c "from backend.main import app; print(app.title)"
```

Actual result: both commands exited successfully with no errors.

### Dependency consistency

Command:

```bash
.venv/bin/python -m pip check
```

Actual result:

```text
No broken requirements found.
```

### Frontend and API framework validation

Commands:

```bash
cd frontend
npm ci
NEXT_STATIC_EXPORT=1 npm run build
```

Actual result: Next.js 16.2.10 compiled, TypeScript checked, and four static pages generated successfully. `npm audit` reported two moderate dependency advisories; the production build was not blocked.

### Browser workflow validation

With FastAPI on port 8000 and the Next.js development server on port 3000:

```bash
cd frontend
npm run test:e2e -- --workers=1
```

Actual result: all 13 Playwright Chromium tests passed. Coverage includes health, upload/process/chat/clear, corpus statistics, PDF-provided question visibility/submission/restoration, reload restoration, visible indexing errors, disabled controls, chat API errors, and multiple-file selection. Browser workflow API calls are mocked; separate FastAPI integration and live-production checks exercise real endpoints.

### Railway deployment

Representative commands used:

```bash
railway whoami --json
railway init --name AskMyPolicy --workspace 4844be13-d59f-44a6-8201-37efbd4da160
railway variable set --service askmypolicy --skip-deploys RAG_TOP_K=2 RAG_MIN_SIMILARITY=0.10
railway variable set --service ollama --skip-deploys OLLAMA_CONTEXT_LENGTH=2048 OLLAMA_MAX_LOADED_MODELS=1
railway up . --path-as-root --service askmypolicy --environment production --detach
railway up deploy/ollama --path-as-root --service ollama --detach
railway deployment list --service askmypolicy --limit 1 --json
railway deployment list --service ollama --limit 1 --json
curl --fail https://askmypolicy-production.up.railway.app/api/health
```

Actual result:

- Railway account: `pg44442222@gmail.com`
- Workspace: `Praveen Gupta's Projects` (`4844be13-d59f-44a6-8201-37efbd4da160`)
- Project: `AskMyPolicy` (`d05fb1cb-d447-474d-9a2a-97c9ceb3e22a`)
- Public app service: `askmypolicy` (`a6527ae3-8f48-4943-91d7-db31512d9c9d`), deployment `010065ea-459f-44e5-8867-776786ce2f46`, status `SUCCESS`
- Private model service: `ollama` (`c5cd9167-171a-4e1f-aef8-5ae66cb2f824`), deployment `e909dd84-ae13-4c9c-b96a-521819608e74`, status `SUCCESS`
- Persistent model volume: `ollama-volume` (`7f816d89-7d32-418f-bc97-682609b3d534`), 500 MB, mounted at `/root/.ollama`
- Model runtime: Ollama 0.32.1 on port 8080; 2,048-token context, one loaded model, one inference worker, and chat-model-only bootstrap
- Public URL: `https://askmypolicy-production.up.railway.app`
- Public health response: `{"ok":true,"ollama_configured":true}`
- Public homepage: HTTP 200 with Next.js-rendered AskMyPolicy UI and static assets
- Session endpoint: `GET /api/documents/status` returns HTTP 200 and sets an HTTP-only `session_id` cookie

Only the combined Next.js/FastAPI service has a public domain. Ollama remains reachable only over Railway private networking.

A real production flow on deployment `1210e8b0-caf4-4ed2-8b09-2fabdaeb4e81` uploaded a searchable two-page leave/expense PDF in 10 ms and indexed two chunks. The API returned five questions selected from that PDF’s leave, expense, travel, and page-heading content. The exact question “How do I submit an expense claim and what are the reimbursement limits?” returned HTTP 200 after the single 30-second model deadline, with exact page-2 evidence and the citation `production-flow-policy.pdf, p. 2`. Chat clearing completed in 5 ms, and corpus status plus the same derived suggestions remained available afterward.

The notice-period retrieval regression deployment `bc637c08-b8b7-4986-bbe3-7916149ed89c` was verified with the actual six-page `Appointment Letter - Praveen Gupta (2).pdf` (44 chunks). A fresh production session first asked “relieving documents” and received page-5 evidence, deliberately placing a strong distractor in chat history. The next self-contained question correctly selected page 3 with no page-4/page-5 distractor.

The concise-answer deployment `9ce2afa8-418c-45a2-8f24-c3e19816b131` was then verified with the same PDF. “what is my notice period” returned HTTP 200 in 0.696 seconds with the visible claim “Your notice period is 45 working days.” and citation `Appointment Letter - Praveen Gupta (2).pdf, p. 3`. The complete original clause remained in the evidence payload, while the direct deterministic path made no Ollama request. Public health returned `{"ok":true,"ollama_configured":true}` and the temporary verification chat was cleared.

The leave-disambiguation deployment `010065ea-459f-44e5-8867-776786ce2f46` was verified with the same PDF. “leaves?” returned HTTP 200 in 0.706 seconds with one concise claim: “Your leave entitlement is governed by the company's Leave Policy. This clause does not specify the number of leave days.” The only citation was `Appointment Letter - Praveen Gupta (2).pdf, p. 2`; neither the visible answer nor its evidence contained the page-6 Cost to Company/certification-recovery chunk. Public health remained healthy and the verification chat was cleared.

The first framework-migration deployment, `c44fdbf2-ed99-4250-8448-07dfd6694da9`, built successfully but could not start because a multi-stage `pip --target` install does not copy the `uvicorn` console script. The runtime command was corrected to `python -m uvicorn`; Railway removed the failed rollout and promoted deployment `fd547b4d-fc7b-45de-882b-f430e97affaf` successfully.

Earlier live logs identified two bottlenecks: model-based indexing timed out, and a leave-policy answer spent about 145 seconds evaluating a 2,139-token prompt before reaching the 180-second limit. The optimized deployment removes the embedding request entirely, uses 600-character page chunks, retrieves the strongest two excerpts locally, sends a compact prompt, and replaces the second model-based citation audit with deterministic local validation. A supported question now makes one Ollama request instead of query embedding plus answer plus audit calls.

The first live answer request then exposed a llama.cpp grammar limitation: nested
Pydantic string and array bounds expanded beyond the runtime's safe grammar
complexity. The Ollama-facing schema now omits only those decoding bounds while
the complete Pydantic model validates the returned JSON before any answer is
accepted or displayed.

The production Ollama process now uses a 2,048-token context and loads at most
one model to reduce the previously observed 94.5% memory pressure. Its startup
script pulls only `gemma3:270m`; the unused embedding model is no longer part of
the request path.

A production `leave` request on 2026-07-18 confirmed that Ollama returned HTTP
200 in 54.36 seconds with a 537-token prompt, but the 270M model emitted only
seven output tokens and the local validator correctly rejected its incomplete
claim. The deployed correction uses `S1`/`S2` aliases for specific questions,
returns exact cited sections immediately for single-topic searches, and replaces
any invalid synthesis with exact retrieved evidence instead of an empty refusal.

## Edge cases covered

`edgecase.md` contains all 39 requested scenarios plus an explicit Ollama model-readiness row, for 40 total rows:

- 19 critical cases.
- 19 high-priority cases.
- 2 medium-priority cases.

Automated coverage includes:

- **PDFs:** empty, corrupt, encrypted, scanned, image-only, oversized, total/page/text limits, tables, Unicode, multilingual text, missing page text, duplicates, invalid extension, invalid MIME, and invalid magic bytes.
- **Questions:** missing evidence, ambiguity, empty/long input, true follow-up context, self-contained question isolation from unrelated history, single-topic homonym disambiguation, unrelated requests, conflicts, legal advice, policy-bypass attempts, and malicious prompt injection.
- **Retrieval/citations:** no results, low scores, threshold boundaries, exact phrase versus partial-term distractors, explicit heading preference, focused single-topic evidence, multiple pages, conflicting documents, fabricated/uncited/unsupported claims, duplicate chunks, and document replacement.
- **Technical behavior:** missing/invalid unused key, timeout, provider capacity, eliminated embedding-request path, generation failure, connection failure, malformed model output, rerun idempotence, chat clearing, and document removal.

## Known limitations

- OCR is not included; scanned and image-only PDFs require conversion to searchable PDFs before upload.
- pypdf provides text-layer extraction, so complex table, column, header/footer, and visual reading order may be simplified.
- All data is held in cookie-scoped server memory; restarting the FastAPI container or session TTL expiry removes the index and chat.
- The MVP has no accounts, authorization, persistent audit logs, or managed vector database.
- Railway Ollama uses CPU inference. The Trial deployment uses `gemma3:270m`, which fits the 1 GB RAM limit but provides demo-grade answer quality.
- The 0.10 normalized lexical relevance threshold is a conservative default, not a corpus-specific evaluation result. Lexical retrieval may miss paraphrases that share no normalized terms.
- Deterministic citation validation catches fabricated source IDs, unsupported wording, and changed numbers. If it rejects a valid paraphrase, the application now displays exact cited evidence instead. High-stakes decisions should still verify the excerpts and consult HR or counsel.
- Automated tests intentionally mock Ollama. Production verification exercised real upload, indexing, retrieval, provider timeout, cited fallback, clearing, and session restoration. The 270M CPU model’s synthesized answer quality remains demo-grade, but timeouts no longer cause retries or uncited failure.
- The current frontend dependency audit reports two moderate advisories; they should be reviewed before a broader production launch rather than force-upgrading across potential breaking changes.

## Future improvements

- Add optional OCR with page-image provenance and confidence reporting.
- Add layout-aware table extraction and visual citation previews.
- Build a representative policy evaluation set to tune retrieval thresholds and measure grounded-answer accuracy.
- Add document version/effective-date metadata and explicit conflict precedence configured by administrators.
- Add encrypted persistence, authentication, per-user isolation, retention controls, and organization audit logs.
- Add an optional local/managed semantic retrieval tier for paraphrases, plus latency metrics and deployment health monitoring.
- Pin production generation to an evaluated model snapshot and rerun the grounding evaluation before upgrades.

## Exact commands to verify the application code

From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pytest --cov=askmypolicy --cov-report=term-missing --cov-fail-under=85
python -m compileall -q askmypolicy backend tests
python -m pip check
cd frontend
npm ci
NEXT_STATIC_EXPORT=1 npm run build
```

For the Playwright browser suite, start FastAPI from the project root and Next.js from `frontend` in separate terminals, then run:

```bash
cd frontend
npm run test:e2e -- --workers=1
```

The production app is intended to run only on Railway with:

```dotenv
OLLAMA_BASE_URL=http://ollama.railway.internal:8080
OLLAMA_CHAT_MODEL=gemma3:270m
OLLAMA_REQUEST_TIMEOUT_SECONDS=30
RAG_TOP_K=2
RAG_MIN_SIMILARITY=0.10
OLLAMA_CONTEXT_LENGTH=2048
OLLAMA_MAX_LOADED_MODELS=1
```

The production deployment is available at `https://askmypolicy-production.up.railway.app`. Upload a searchable policy PDF, select **Process documents**, and then ask a question. The private Ollama service may respond slowly on its first CPU inference after an idle period.
