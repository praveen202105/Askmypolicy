# AskMyPolicy

AskMyPolicy is a privacy-conscious policy Q&A application. Upload one or more
searchable company-policy PDFs, ask a question in plain language, and receive a
grounded answer with filename and page citations.

**Live application:** https://askmypolicy-production.up.railway.app

> AskMyPolicy helps locate and summarize policy text. It is not a replacement
> for HR guidance or legal advice.

## What it does

1. Validates and extracts page-level text from uploaded PDFs.
2. Splits the text into page-aware chunks with trusted source metadata.
3. Builds an in-memory lexical index without an external embedding service.
4. Retrieves the strongest policy evidence for each question.
5. Returns a concise local fact when the evidence is unambiguous, or asks a
   private Ollama model to produce a structured answer.
6. Validates every generated claim against the retrieved evidence.
7. Displays application-generated citations such as `policy.pdf, p. 3`.
8. Refuses to invent an answer when supporting evidence is missing or invalid.

## Key features

- Upload and index up to five searchable PDFs.
- Page-aware citations and expandable supporting evidence.
- Unicode-aware, phrase-boosted BM25-style local retrieval.
- Heading-aware disambiguation for terms with multiple meanings.
- Bounded chat context used only for genuine follow-up questions.
- Concise deterministic answers for supported facts such as notice periods.
- PDF-derived suggested questions instead of a hardcoded prompt list.
- Structured Ollama responses with deterministic citation validation.
- Exact cited evidence fallback when generation fails or times out.
- Cookie-scoped, in-memory sessions with no document database.
- Responsive Next.js interface backed by same-origin FastAPI endpoints.

Example:

```text
Question: What is my notice period?
Answer:   Your notice period is 45 working days.
Source:   Appointment Letter.pdf, p. 3
```

## Architecture

```text
Next.js browser interface
        |
        v
FastAPI document and chat APIs
        |
        +--> PDF validation and pypdf extraction
        +--> Page-aware chunking and local BM25 retrieval
        +--> Concise deterministic fact, when safely supported
        |
        +--> Private Ollama structured answer, when needed
                         |
                         v
              Local support validation
                         |
                         v
             Answer + filename/page citations
```

Indexing, retrieval, and citation construction run inside the application
service. Only selected evidence excerpts are sent to the private Ollama service
when model-based simplification is required.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Backend | Python 3.14, FastAPI, Uvicorn, Pydantic |
| PDF processing | pypdf |
| Retrieval | In-memory Unicode-aware BM25-style ranking |
| Model runtime | Ollama with `gemma3:270m` |
| Testing | pytest, pytest-cov, Playwright |
| Deployment | Docker and Railway |

The application does not require an OpenAI API key, external vector database,
Mem0, or persistent document storage.

## Project structure

```text
AskMyPolicy/
├── askmypolicy/          # PDF processing, retrieval, RAG, validation, models
├── backend/              # FastAPI application, routes, schemas, sessions
├── frontend/             # Next.js interface and Playwright tests
├── deploy/ollama/        # Private Railway Ollama service
├── tests/                # Python unit and integration tests
├── Dockerfile            # Combined Next.js static export + FastAPI image
├── problemstatement.md   # Product requirements and acceptance criteria
├── edgecase.md           # Required edge-case behavior and tests
├── implementation_plan.md
└── verification_report.md
```

## Local development

### Prerequisites

- Python 3.14
- Node.js 22 and npm
- Ollama, required only for questions that need model-based simplification

### 1. Install Python dependencies

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

### 2. Configure the application

```bash
cp .env.example .env
```

For a locally running Ollama server, set these values in `.env`:

```dotenv
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_CHAT_MODEL=gemma3:270m
OLLAMA_REQUEST_TIMEOUT_SECONDS=30
RAG_MIN_SIMILARITY=0.10
RAG_TOP_K=2
SESSION_TTL_SECONDS=1800
```

Never commit `.env`; it is intentionally ignored by Git.

### 3. Start Ollama

Start the server in one terminal:

```bash
ollama serve
```

Then download the model from another terminal:

```bash
ollama pull gemma3:270m
```

The application can still start without a reachable model. Local indexing and
supported deterministic answers continue to work, while model-dependent answers
fall back to exact cited evidence.

### 4. Start FastAPI

From the project root:

```bash
source .venv/bin/activate
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation is available at http://localhost:8000/docs.

### 5. Start Next.js

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. During development, Next.js proxies `/api/*` to the
FastAPI service on port 8000.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Application and model-configuration health |
| `POST` | `/api/documents` | Validate, process, and index uploaded PDFs |
| `GET` | `/api/documents/status` | Restore active corpus status and suggestions |
| `POST` | `/api/chat` | Ask a grounded policy question |
| `DELETE` | `/api/chat` | Clear chat while keeping the indexed corpus |

## Testing and verification

All automated Ollama calls are mocked. Tests do not require a real model and do
not make billable requests.

```bash
source .venv/bin/activate
python -m pytest --cov=askmypolicy --cov-report=term-missing --cov-fail-under=85
python -m compileall -q askmypolicy backend tests
python -m pip check
```

Build and type-check the frontend:

```bash
cd frontend
npm ci
NEXT_STATIC_EXPORT=1 npm run build
```

With FastAPI on port 8000 and Next.js on port 3000, run the browser suite:

```bash
cd frontend
npm run test:e2e -- --workers=1
```

The latest recorded results are available in
[`verification_report.md`](verification_report.md).

## Default safety limits

| Limit | Default |
|---|---:|
| Active PDFs | 5 |
| Per-file size | 20 MiB |
| Total upload size | 50 MiB |
| Pages per file | 500 |
| Extracted characters per corpus | 1,000,000 |
| Question length | 2,000 characters |
| Recent context | 3 exchanges / 1,200 characters |
| Retrieved chunks | 2 |
| Ollama deadline | 30 seconds, no retries |

## Security and privacy

- Uploaded bytes, extracted text, indexes, and chat remain in server memory.
- Sessions are isolated using an HTTP-only, same-site cookie identifier.
- Filenames are sanitized before display or prompt construction.
- User questions and PDF contents are treated as untrusted data.
- Citations are generated from backend-owned metadata, not model-written text.
- Unsupported claims, fabricated source IDs, and altered numeric facts fail
  closed.
- The Railway Ollama service uses private networking and has no public domain.

## Known limitations

- OCR is not included; scanned and image-only PDFs must be converted to
  searchable PDFs before upload.
- Complex tables, columns, and visual reading order may be simplified by PDF
  text extraction.
- Session data is lost when the application restarts or the session expires.
- The deployed 270M model is intentionally small and provides demo-grade
  synthesis quality.
- Pure lexical retrieval may miss a paraphrase that shares no normalized terms
  with the document.
- Authentication, durable storage, policy versioning, and organization-level
  authorization are outside the MVP.

## Specification documents

- [Problem statement](problemstatement.md)
- [Edge-case specification](edgecase.md)
- [Implementation plan](implementation_plan.md)
- [Verification report](verification_report.md)
