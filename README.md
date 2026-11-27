# Document Intelligence

Document Intelligence is a full-stack retrieval-augmented generation (RAG) application for asking grounded questions about PDF and TXT documents. Authenticated users can upload documents, persistently browse their document library, search across all eligible documents or scope a question to one document, and review the source passages returned with each answer.

The project demonstrates a practical RAG workflow rather than claiming universal answer accuracy: retrieval is semantic, broad-question detection is heuristic, and generated answers remain dependent on the source text, chunking, embedding model, and external LLM.

## Key features

- React and TypeScript interface with registration, login, upload, persistent document listing, search-scope selection, chat, source cards, and safe Markdown answer rendering
- FastAPI API with JWT bearer authentication and Argon2 password hashing
- PDF and UTF-8 TXT ingestion with a 10 MB upload limit
- Stable UUID document identities, including support for separate documents with identical filenames
- PostgreSQL persistence and 384-dimensional pgvector embeddings
- User-scoped and optional document-scoped retrieval
- Focused and broad retrieval paths tuned for different evidence needs
- Bounded adjacent-chunk expansion for focused questions
- Source-aware context containing document names, page information when available, and passage boundaries
- Append-only, checksum-validated database migrations
- Automated backend retrieval, API, database, authorization, and failure-path tests

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router, `react-markdown`, `remark-gfm` |
| API | Python 3.12, FastAPI, Uvicorn, Pydantic |
| RAG | LangChain, LangChain Postgres |
| Embeddings | Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions) |
| Generation | Groq API, `openai/gpt-oss-20b`, temperature 0 |
| Data | PostgreSQL 17, pgvector, Psycopg 3 |
| Authentication | JWT (`PyJWT`), Argon2 (`pwdlib`) |
| Tooling | uv, npm, pytest, Docker Compose for local PostgreSQL/API |

## System architecture

```mermaid
flowchart LR
    Browser[React + TypeScript SPA]
    API[FastAPI API]
    Auth[JWT authentication]
    RAG[RAG service]
    Files[(User document files)]
    DB[(PostgreSQL + pgvector)]
    Embed[MiniLM embeddings]
    Groq[Groq-hosted LLM]

    Browser -->|/api via Vite proxy| API
    API --> Auth
    API --> RAG
    RAG --> Files
    RAG --> Embed
    RAG --> DB
    RAG --> Groq
    DB -->|documents, ownership, chunks, vectors| RAG
    RAG -->|answer + sources| Browser
```

The Vite development server proxies `/api/*` to `http://localhost:8000/*`. FastAPI serves the API independently; the current Docker image does not build or serve the React frontend.

## End-to-end RAG pipeline

```mermaid
flowchart TD
    Upload[Upload PDF or TXT] --> Validate[Validate type, name, size]
    Validate --> Pending[Create pending document record]
    Pending --> Load[Extract text and page metadata]
    Load --> Chunk[Split: 500 characters, 50 overlap]
    Chunk --> Metadata[Attach user_id, document_id, chunk_index]
    Metadata --> Vectorize[Generate MiniLM embeddings]
    Vectorize --> Store[Store chunks and vectors in PostgreSQL]
    Store --> Complete[Mark document completed]

    Question[Submit question + optional document_id] --> Scope[Apply owner and eligibility filters]
    Scope --> Classify{Broad question?}
    Classify -->|No| Focused[Cosine top 10]
    Focused --> Expand[Expand ±2 around top 3 hits; max 22]
    Classify -->|Yes| Broad[Cosine top 19; no expansion]
    Expand --> Context[Source-aware context]
    Broad --> Context
    Context --> Generate[Groq grounded generation]
    Generate --> Result[Answer + retrieved sources]
```

### Document ingestion and embeddings

An upload is first written beneath `data/documents/<user_id>/<document_id>/`. The service creates a `pending` document row, extracts text with a plain-text loader or `PyPDFLoader`, and uses LangChain's `RecursiveCharacterTextSplitter` with a 500-character chunk size and 50-character overlap.

Each chunk receives `user_id`, `document_id`, and zero-based `chunk_index` metadata before the application generates a 384-dimensional MiniLM embedding and writes both content and vector data to `document_embeddings`. The document becomes retrieval-eligible only after ingestion completes. Failed ingestion removes the incomplete database state and uploaded file through the application's failure handling.

### Retrieval strategies

Both paths use standard cosine similarity search and always retain the authenticated user's ownership filter.

| Question class | Initial retrieval | Adjacent expansion | Maximum returned |
| --- | ---: | --- | ---: |
| Focused | `k=10` | ±2 chunks around the top 3 registered hits | 22 chunks |
| Broad | `k=19` | Disabled | 19 chunks |

Broad questions are identified with a small phrase-based classifier for requests such as an overview, main topics, or the entire document. This is deliberately simple and deterministic.

Focused retrieval expands around the strongest hits because answers frequently cross fixed chunk boundaries. Neighbours are fetched by stable `(document_id, chunk_index)` positions, bounded to avoid uncontrolled context growth, de-duplicated, and ordered into coherent passages. The neighbour query independently enforces ownership and completed-document eligibility.

### Document-scoped retrieval

The default scope searches every completed document owned by the current user. A client may instead submit a `document_id`; the API verifies that the selected document is completed and belongs to that user, then adds both `user_id` and `document_id` to the vector filter. An unavailable or foreign document returns `404` and is never silently replaced by an all-documents search.

Context passed to the model labels every passage with its source filename and page when available. Source and page boundaries are also returned to the frontend for inspection.

## Authentication and user isolation

- Registration normalizes email addresses and stores only Argon2 password hashes.
- Login returns a signed JWT bearer token; protected routes derive the user UUID from its `sub` claim.
- Document records have an owning user UUID.
- Uploaded files are stored below user- and document-specific directories.
- Vector records carry explicit `user_id` and `document_id` columns in addition to metadata.
- Retrieval, document listing, document selection, and adjacent-chunk expansion all apply server-side ownership checks.
- Pending documents are excluded from retrieval.

These controls provide application-level tenant isolation. They are not a substitute for production controls such as TLS termination, secret rotation, rate limiting, database role hardening, malware scanning, or a broader security review.

## API overview

| Method | Endpoint | Authentication | Purpose |
| --- | --- | --- | --- |
| `GET` | `/` | No | Basic API status |
| `GET` | `/health` | No | Health response |
| `POST` | `/auth/register` | No | Create an account |
| `POST` | `/auth/login` | No | Obtain a bearer token |
| `GET` | `/documents` | Yes | List completed documents owned by the user |
| `POST` | `/documents/upload` | Yes | Validate, store, chunk, embed, and register a PDF or TXT document |
| `POST` | `/ask` | Yes | Ask across all eligible documents or one selected document |

All-documents question:

```json
{
  "question": "What are the main topics?"
}
```

Document-scoped question:

```json
{
  "question": "Summarize the conclusions.",
  "document_id": "00000000-0000-0000-0000-000000000000"
}
```

Successful answers contain the original question, generated answer, and source passages. Interactive API documentation is available at `/docs` and `/redoc` while the backend is running.

## Repository structure

```text
.
├── frontend/                         React/TypeScript application
│   ├── src/api/                      Typed API clients
│   ├── src/auth/                     Authentication context and token storage
│   ├── src/components/               Chat, upload, layout, and Markdown UI
│   └── src/pages/                    Login, registration, and assistant pages
├── src/rag_document_assistant/
│   ├── migrations/                   Append-only SQL migrations
│   ├── auth.py                       Password and JWT handling
│   ├── chunking.py                   Text splitting configuration
│   ├── database.py                   Migration runner and schema validation
│   ├── documents.py                  Document persistence and neighbour queries
│   ├── embeddings.py                 Hugging Face embedding configuration
│   ├── loaders.py                    PDF/TXT loaders
│   ├── main.py                       FastAPI routes
│   ├── rag_service.py                Ingestion, retrieval, context, and generation
│   ├── schemas.py                    API schemas
│   ├── users.py                      User persistence
│   └── vectorstore.py                LangChain PostgreSQL vector store
├── tests/                            Backend API, database, and retrieval tests
├── docker-compose.yml                PostgreSQL/pgvector and backend services
├── Dockerfile                        Backend image
├── pyproject.toml / uv.lock          Python dependencies
└── README.md
```

Runtime uploads, virtual environments, caches, frontend dependencies, and build output are intentionally ignored by Git.

## Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm
- PostgreSQL with the pgvector extension, or Docker Desktop/Engine with Compose
- Groq API key
- Hugging Face token for loading the embedding model

## Local setup

### 1. Install dependencies

```powershell
uv sync
Set-Location .\frontend
npm.cmd install
Set-Location ..
```

### 2. Start PostgreSQL and pgvector

The included Compose configuration exposes PostgreSQL on host port `5433`:

```powershell
docker compose up -d postgres
```

For a separately managed PostgreSQL instance, create a database/user with suitable schema privileges and ensure pgvector is available. Migration `001_initial_schema.sql` executes:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

The database role therefore needs permission to enable the extension, or an administrator must enable it first.

### 3. Configure environment variables

Copy the backend example and replace its placeholders. The resulting `.env` file is ignored by Git.

```powershell
Copy-Item .\.env.example .\.env
```

```dotenv
DATABASE_URL=postgresql+psycopg://raguser:ragpassword@localhost:5433/ragdb
JWT_SECRET_KEY=replace-with-a-long-random-secret
GROQ_API_KEY=replace-with-your-groq-key
HF_TOKEN=replace-with-your-hugging-face-token
```

The frontend example file defaults to the development proxy:

```powershell
Copy-Item .\frontend\.env.example .\frontend\.env
```

```dotenv
VITE_API_BASE_URL=/api
```

Never commit real environment files or credentials. The Compose file contains local-development database defaults only; use separate secrets and hardened settings outside local development.

### 4. Apply and validate migrations

Migrations are ordered SQL resources under `src/rag_document_assistant/migrations/`. The runner records a SHA-256 checksum in `schema_migrations`, takes a PostgreSQL advisory transaction lock, applies pending migrations atomically, and rejects changes to an already-recorded migration.

```powershell
uv run python -m rag_document_assistant.database
```

Applied migrations are append-only. Add a new numbered migration for future schema changes; do not edit migrations that have already been applied.

### 5. Start the backend

```powershell
uv run python -m uvicorn rag_document_assistant.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:

- API: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`

To run the PostgreSQL and backend containers together instead:

```powershell
docker compose up -d --build
```

### 6. Start the frontend

In another PowerShell window:

```powershell
Set-Location .\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open `http://localhost:5173`. The development proxy expects the backend at `http://localhost:8000`.

## Testing

Backend suite:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
uv run python -m pytest -p no:cacheprovider
Remove-Item Env:PYTHONDONTWRITEBYTECODE
```

Frontend type checking and production build:

```powershell
Set-Location .\frontend
npm.cmd run typecheck
npm.cmd run build
```

The backend suite covers authentication, API validation, migration integrity, schema validation, ingestion lifecycle, document ownership and eligibility, scoped retrieval, adjacent expansion, context construction, and LLM/application fallback behavior. External model calls are mocked in automated tests.

## Known limitations

- Generated output can still be incomplete or incorrect; source cards should be used to review the retrieved evidence.
- Broad-question classification is phrase-based rather than learned or intent-model driven.
- Retrieval uses dense cosine similarity only; there is no hybrid keyword search, reranker, or formal evaluation benchmark.
- Chunking is fixed at 500 characters with 50-character overlap and may split some semantic units.
- Adjacent expansion applies only to newly registered chunks with stable document and chunk metadata.
- Scanned/image-only PDFs require OCR before useful ingestion.
- Ingestion and embedding generation are synchronous; there is no background queue or progress API.
- There is no document deletion endpoint, conversation history, streaming response, password reset, or administrative interface.
- Uploaded files use local/volume storage; the application does not provide object-storage replication or distributed processing.
- The frontend stores the access token in browser storage, which is appropriate for this portfolio application but should be reconsidered alongside a production threat model.
- Automated browser end-to-end tests, deployment automation, production monitoring, and rate limiting are not included.

## Attribution

Created by **Amrit Maharjan** as a software engineering and applied AI portfolio project. Existing upstream attribution and licensing terms remain applicable; third-party packages retain their respective licenses.
