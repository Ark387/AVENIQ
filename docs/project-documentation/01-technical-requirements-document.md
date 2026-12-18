# AVENIQ — Technical Requirements Document (TRD)

**Project:** AVENIQ — Agentic Retail Operations Platform
**Document version:** 1.0
**Date:** 9 December 2026
**Document type:** Technical Requirements Document
**Implementation basis:** Source code in this repository (backend Phase 4 complete, frontend Phase 5 console)

---

## Table of Contents

1. [Purpose and Scope](#1-purpose-and-scope)
2. [System Overview](#2-system-overview)
3. [Technology Stack](#3-technology-stack)
4. [Development Environment](#4-development-environment)
5. [System Requirements](#5-system-requirements)
6. [Dependencies](#6-dependencies)
7. [Runtime Configuration](#7-runtime-configuration)
8. [External Interfaces](#8-external-interfaces)
9. [Security Requirements](#9-security-requirements)
10. [Technical Constraints](#10-technical-constraints)
11. [Non-Functional Requirements](#11-non-functional-requirements)
12. [Build, Run and Test Procedures](#12-build-run-and-test-procedures)
13. [Known Limitations and Future Improvements](#13-known-limitations-and-future-improvements)
14. [Requirement Traceability](#14-requirement-traceability)

---

## 1. Purpose and Scope

This document states the technical requirements that the AVENIQ system meets today. It covers the technologies used, the development and runtime environment, dependencies, configuration, security controls and technical limits.

The document describes **what is implemented**. Where something is not implemented, it is marked **Known limitation** or **Future improvement**.

**In scope**

- A single-page web console built with React and TypeScript.
- A Python FastAPI backend that owns all business rules.
- A local SQLite database for shop records.
- A LangGraph agent workflow with typed tools and human approval.
- A provider layer that supports Groq, Google Gemini and a deterministic offline provider.

**Out of scope of the current build**

- Multi-tenant cloud hosting, horizontal scaling and a distributed job queue.
- Payment gateway integration, email, SMS or WhatsApp messaging.
- Native mobile applications.
- Accounting exports or tax filing.

---

## 2. System Overview

AVENIQ is a local-first retail operations workspace. The shop owner and staff use one web application. The application talks to a REST API. The API reads and writes one SQLite database. An AI assistant sits beside the normal screens and performs the same operations through secured tools.

```mermaid
flowchart LR
    U[Owner / Staff browser] -->|HTTPS or HTTP on loopback| F[React SPA<br/>Vite dev server :5173]
    F -->|REST /api/v1 + JWT| A[FastAPI API :8000]
    A --> S[Service layer<br/>business rules]
    S --> DB[(SQLite<br/>aveniq.db)]
    A --> R[Agent runtime<br/>LangGraph]
    R -->|typed tools| S
    R --> G[LLM gateway]
    G --> M[Mock provider]
    G --> Q[Groq REST API]
    G --> X[Google Gemini REST API]
    R --> C[(SQLite checkpoints<br/>checkpoints.db)]
```

Three rules shape the architecture:

1. HTTP routes validate, authenticate and delegate. Business rules live in `backend/app/services`.
2. Agents never run SQL. They call typed tools. Every tool calls a service.
3. Prices, totals, balances and permissions always come from the server, never from the browser or the model.

---

## 3. Technology Stack

### 3.1 Backend

| Area | Technology | Version in use | Purpose |
| --- | --- | --- | --- |
| Language | Python | 3.15.2 (project virtual environment) | API, services, agents |
| Web framework | FastAPI | `>=0.115` | HTTP routing, validation, dependency injection |
| ASGI server | Uvicorn (`[standard]`) | `>=0.30` | Local application server |
| Data modelling | SQLAlchemy | `>=2.0.30` (2.x typed `Mapped`) | ORM models, transactions |
| Validation | Pydantic + pydantic-settings | `>=2.7`, `>=2.3` | Request/response schemas, configuration |
| Database | SQLite (file) | Bundled with Python | Shop records and checkpoints |
| Authentication | PyJWT | `>=2.9` | HS256 access tokens |
| Password hashing | bcrypt | `>=4.1` | Password hashes with cost 12 |
| Agent orchestration | LangGraph | `>=0.2` | State graph, interrupts, checkpointing |
| Checkpoint store | langgraph-checkpoint-sqlite | `>=2.0` | Persistent graph state |
| Message types | langchain-core | `>=0.3` | System, human and AI messages |
| Hosted providers | langchain-groq, langchain-google-genai | `>=0.2`, `>=2.0` | Declared provider integrations |
| HTTP client | httpx | `>=0.27` | Provider REST calls and API tests |
| Tests | pytest | `>=8.2` | Backend test suite |

Note: the hosted providers are called through AVENIQ's own HTTP layer (`backend/app/llm/groq.py`, `gemini.py`) which maps provider payloads and error categories. The LangChain provider packages are declared in `requirements.txt` and are part of the agreed stack.

### 3.2 Frontend

| Area | Technology | Version in use | Purpose |
| --- | --- | --- | --- |
| UI library | React | 19.3.1 | Component model |
| Language | TypeScript | ~7.0.2 | Typed frontend code |
| Build tool | Vite | 8.4.x | Dev server, production build |
| Styling | Tailwind CSS | 4.3.x (`@tailwindcss/vite`) | Utility-first styling with design tokens |
| Routing | React Router | 7.18.x | Client-side routes and guards |
| HTTP client | Axios | 1.22.x | REST calls, interceptors, error mapping |
| Charts | Recharts | 3.11.x | Sales trend chart |
| Icons | Lucide React | 1.88.x | Interface icons |
| Fonts | @fontsource Inter, @fontsource Archivo | 5.x | UI text and display face, bundled locally |
| Linting | oxlint | 1.94.x | Static checks |
| Tests | Vitest + Testing Library | 5.1.x, 16.3.x | Frontend unit tests |

### 3.3 Tooling

| Tool | Use |
| --- | --- |
| PowerShell scripts (`scripts/setup.ps1`, `scripts/dev.ps1`) | One-command setup and dual-server start on Windows |
| Swagger UI at `/docs` | Interactive API exploration |
| Git Bash / PowerShell | Developer terminal on Windows |

---

## 4. Development Environment

### 4.1 Verified environment

| Item | Value |
| --- | --- |
| Operating system | Windows 11 |
| Shell | Git Bash and PowerShell |
| Python runtime | 3.15.2 inside `backend/.venv` |
| Node.js | v26.13.1 |
| npm | 11.20.0 |
| Editor | Visual Studio Code |
| Working directory | `C:\Users\dell\Documents\AVENIQ` |

### 4.2 Repository layout

```
AVENIQ/
├── backend/
│   ├── app/
│   │   ├── api/routes/     HTTP endpoints (thin)
│   │   ├── core/           config, security, permissions, money, errors
│   │   ├── db/             engine, session, schema init
│   │   ├── models/         SQLAlchemy models (16 tables)
│   │   ├── schemas/        Pydantic request/response models
│   │   ├── services/       business rules and read models
│   │   ├── llm/            provider gateway, Groq, Gemini, mock, structured output
│   │   ├── agents/         LangGraph state, nodes, runtime, approvals, SSE
│   │   └── tools/          typed tool registry
│   ├── scripts/            init_db.py, seed_demo.py, smoke_stack.py
│   ├── tests/              19 pytest modules
│   └── data/               aveniq.db, checkpoints.db (created at runtime)
├── frontend/
│   └── src/
│       ├── api/            typed API clients and error normalisation
│       ├── auth/           session storage, provider, route guards
│       ├── components/     layout, brand, UI primitives
│       ├── pages/          one module per screen
│       ├── lib/            formatting, hooks, class helper
│       └── styles/         design tokens and global CSS
├── scripts/                setup.ps1, dev.ps1
└── docs/                   project documentation
```

### 4.3 Environment separation

There is one runtime mode, `development`, set by `ENVIRONMENT`. The application reads `.env` from the project root first, then `backend/.env`. Every setting has a safe default, so the application starts with no `.env` file at all.

---

## 5. System Requirements

### 5.1 Hardware (local development)

| Resource | Minimum | Recommended |
| --- | --- | --- |
| CPU | 2 cores | 4 cores |
| RAM | 4 GB | 8 GB |
| Free disk | 500 MB | 1 GB (virtual environment plus `node_modules`) |
| Display | 1280 × 720 | 1440 × 900 or wider |

### 5.2 Software

| Requirement | Detail |
| --- | --- |
| Python | 3.11 or newer; verified on 3.15.2 |
| Node.js and npm | Node 20 or newer; verified on Node 26 / npm 11 |
| Browser | Current Chrome, Edge or Firefox |
| Network | Not required in mock mode. Outbound HTTPS only if Groq or Gemini is enabled |
| Ports | 8000 (API) and 5173 (web app) must be free |

### 5.3 Runtime service requirements

| Service | Requirement |
| --- | --- |
| API server | `uvicorn app.main:app --host 127.0.0.1 --port 8000` |
| Web server | `npm run dev` (Vite, host `127.0.0.1`, port 5173, `strictPort`) |
| Database | Writable file at `backend/data/aveniq.db` |
| Checkpoints | Writable file at `backend/data/checkpoints.db` |
| Proxy | Vite proxies `/api` and `/health` to `http://127.0.0.1:8000` |

---

## 6. Dependencies

### 6.1 Backend dependencies (grouped)

| Group | Packages |
| --- | --- |
| Web | `fastapi`, `uvicorn[standard]`, `python-multipart` |
| Data | `sqlalchemy`, `pydantic`, `pydantic-settings`, `email-validator` |
| Security | `PyJWT`, `bcrypt` |
| Agents | `langgraph`, `langgraph-checkpoint-sqlite`, `langchain-core`, `langchain-groq`, `langchain-google-genai` |
| Quality | `pytest`, `httpx` |

Exact resolved versions are recorded in `backend/requirements.lock.txt` and installed by `scripts/setup.ps1`.

### 6.2 Frontend dependencies

Runtime: `react`, `react-dom`, `react-router-dom`, `axios`, `recharts`, `lucide-react`, `@fontsource/inter`, `@fontsource/archivo`.

Development: `vite`, `@vitejs/plugin-react`, `typescript`, `tailwindcss`, `@tailwindcss/vite`, `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/jest-dom`, `oxlint`, type packages.

Fonts are installed as packages, not loaded from a CDN, so the interface renders correctly offline.

### 6.3 Dependency rules

- No frontend library duplicates an existing capability. Charts use Recharts, icons use Lucide, styling uses Tailwind.
- No backend package introduces a second ORM or a second validation library.
- The only third-party network calls are to Groq and Gemini, and only when a hosted mode is selected.

---

## 7. Runtime Configuration

All values come from environment variables or `.env` files and are validated by `app/core/config.py`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `APP_NAME` | `AVENIQ` | Application name shown in health output |
| `APP_VERSION` | `0.1.0` | Version string |
| `ENVIRONMENT` | `development` | Environment label |
| `DATABASE_URL` | `sqlite:///backend/data/aveniq.db` | Business database |
| `CHECKPOINT_DATABASE_URL` | `sqlite:///backend/data/checkpoints.db` | LangGraph checkpoint database |
| `JWT_SECRET` | local development value | Token signing secret; must be replaced outside local use |
| `JWT_ALGORITHM` | `HS256` | Token algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Token lifetime (8 hours) |
| `LLM_MODE` | `mock` | `mock`, `groq`, `gemini` or `auto` |
| `LLM_PRIMARY_PROVIDER` | `groq` | First provider in `auto` mode |
| `LLM_FALLBACK_PROVIDER` | `gemini` | Second provider in `auto`; `none` disables fallback |
| `GROQ_API_KEY` | empty | Groq credential |
| `GEMINI_API_KEY` | empty | Gemini credential |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model identifier |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model identifier |
| `LLM_TIMEOUT_SECONDS` | `20.0` | Per-request network timeout |
| `LLM_MAX_RETRIES` | `1` | Structured-output repairs (0–2), not network retries |
| `FRONTEND_ORIGIN` | `http://127.0.0.1:5173` | The single allowed CORS origin |
| `AGENT_QUEUE_CAPACITY` | `8` | Maximum running plus queued agent turns |
| `AGENT_SSE_POLL_SECONDS` | `0.7` | Event stream poll interval |
| `AGENT_SSE_TIMEOUT_SECONDS` | `900` | Maximum stream lifetime |
| `DEFAULT_CURRENCY` | `PKR` | Fallback currency for agent text |

Mode aliases: `live` is accepted as `auto`; `offline` is accepted as `mock`. An unknown value falls back to `mock` with a warning.

**Implemented behaviour:** `LLM_MODE=auto` with no provider key degrades to `mock`, so the product stays usable. Explicit `groq` or `gemini` never switches provider silently.

---

## 8. External Interfaces

| Interface | Direction | Protocol | Notes |
| --- | --- | --- | --- |
| Browser ↔ web app | Inbound | HTTP on `127.0.0.1:5173` | Vite dev server |
| Browser ↔ API | Inbound | HTTP on `/api/v1` via Vite proxy | Bearer token in `Authorization` header |
| API ↔ Groq | Outbound | HTTPS REST | Only in `groq` or `auto` mode with a key |
| API ↔ Gemini | Outbound | HTTPS REST | Gemini key sent in `x-goog-api-key` header, never a query string |
| API ↔ SQLite | Local | File access | Foreign keys ON, WAL journal, 5 s busy timeout |
| API ↔ checkpoints | Local | SQLite connection | Shared single connection owned by the compiled graph |

No webhook, message queue, cache server, object store or payment provider is used.

---

## 9. Security Requirements

### 9.1 Authentication

| Requirement | Implementation |
| --- | --- |
| Credential login | `POST /api/v1/auth/login` with email and password |
| Password storage | bcrypt hash, cost 12; passwords limited to 72 bytes |
| Token format | JWT, HS256, claims `sub`, `shop_id`, `role`, `iat`, `exp` |
| Token lifetime | 480 minutes by default |
| Token transport | `Authorization: Bearer <token>` |
| Token validation | `exp` and `sub` required; expired or invalid tokens raise 401 |
| Account state | Inactive users are rejected after token decode, so deactivation takes effect immediately |
| Frontend storage | Session object in browser storage with an expiry timestamp; a `401` clears it and redirects to login |

### 9.2 Authorisation

| Rule | Implementation |
| --- | --- |
| Every business endpoint requires a token | `get_current_user` dependency |
| Shop isolation | Every query filters by the authenticated `shop_id` |
| Owner-only actions | `require_owner()` in services and `get_owner` in routes |
| Owner/staff split | Owners approve orders, complete orders, cancel orders, adjust stock, manage products, categories, payments and adjustments; staff can read shop data and create drafts |
| AI conversations | Strictly per user and per shop; another user's conversation or run returns `404` |
| Approvals visibility | Owners see the whole shop; staff see only their own requests |
| Approval decisions | Owners only |
| Tool execution | The registry reloads the user and re-checks role and shop on every tool call |

### 9.3 Data protection

- Money is handled as `Decimal` with two decimal places and `ROUND_HALF_UP`. Floats are never used.
- The ledger is append-only. Rows are not updated or deleted; corrections are new `ADJUSTMENT` or `REVERSAL` rows.
- Stock is deducted with a conditional `UPDATE ... WHERE stock_quantity >= quantity`, so stock cannot go negative.
- Sensitive writes add an `audit_logs` row **in the same transaction** as the change.
- Database constraints (unique SKU per shop, unique phone per shop, non-negative amounts, positive quantities) act as the last line of defence.

### 9.4 Secret handling

| Requirement | Implementation |
| --- | --- |
| Secrets never reach the browser | Provider keys are read only by the backend |
| Secrets never in API responses | Status endpoints return provider name, model and configured flags only |
| Secrets never in logs | Logs carry provider, model, latency, attempt and error category |
| Gemini key placement | Request header, not URL |
| `.env` handling | `.env` is untracked; a safe default exists for every value |

### 9.5 Error handling

| Requirement | Implementation |
| --- | --- |
| Consistent error shape | `{"detail": "...", "code": "..."}` |
| No SQL or stack traces to clients | `IntegrityError` returns a generic 409 |
| Expected business errors typed | `DomainError` subclasses map to 400/401/403/404/409/422/429 |
| Provider failures bounded | `LLMGatewayError` returns 503 with provider categories and attempt metadata only |
| Agent errors sanitised | Only an allow-list of error codes is exposed (`agent_runtime_error`, `approval_stale`, ...) |

### 9.6 Abuse and resource limits

| Control | Value |
| --- | --- |
| Maximum agent turns in flight | `AGENT_QUEUE_CAPACITY` (default 8); extra requests get `429 run_queue_full` |
| Maximum chat message length | 2000 characters |
| Maximum tool calls per run | 10 |
| Graph recursion limit | 20 |
| Agent stream lifetime | 900 seconds, then `stream.timeout` |
| Request body sizes | Bounded by Pydantic field limits (for example 50 order lines, 20 draft items) |
| CORS | One configured origin, credentials allowed |

### 9.7 Security limitations

- No refresh token, password reset, email verification, multi-factor login or session revocation list.
- No account lockout after repeated failed logins.
- The default `JWT_SECRET` is a development value and must be replaced before any shared deployment.
- HTTP on loopback only. TLS is not configured.
- Rate limiting is a local queue bound, not a per-user quota.

---

## 10. Technical Constraints

| Constraint | Reason | Effect |
| --- | --- | --- |
| SQLite only | Local MVP, zero setup | One writer at a time; not suitable for many concurrent users |
| Single API process | Shared SQLite checkpointer connection | Graph runs are serialised through one worker thread |
| In-process agent queue | No broker available | Queued turns are lost if the process crashes |
| `create_all` plus small migrations | No Alembic in the MVP | Schema changes are handled by idempotent steps in `init_db.py` |
| One shop per user | `users.shop_id` is a single foreign key | A user cannot switch between shops |
| Local fonts and assets | Offline demo requirement | No CDN dependency |
| Fixed weekday/date handling | Dates stored as naive UTC | Display is not timezone-converted per shop |
| Mock provider default | Works with no API quota | Offline replies are deterministic but not generative |

### 10.1 Database-level notes

- SQLite foreign keys are disabled by default, so the engine enables `PRAGMA foreign_keys=ON` on every connection.
- WAL journal mode and a 5 s busy timeout are set per connection to keep reads and writes predictable on Windows.
- `shops.owner_id` has no database-level foreign key. The relationship with `users.shop_id` is circular and SQLite cannot add it safely with `ALTER`; the column is indexed and maintained by the registration service.
- Enum columns are stored as `VARCHAR` with Python-side enums (`native_enum=False`).

---

## 11. Non-Functional Requirements

| ID | Requirement | Target | Status |
| --- | --- | --- | --- |
| NFR-01 | Dashboard first paint after login | Under 1 s on a local machine with seed data | Implemented; measured informally only |
| NFR-02 | Typical API read | Under 200 ms locally | Implemented by indexed queries; no formal benchmark |
| NFR-03 | Type safety | `tsc -b` passes with no errors | Implemented |
| NFR-04 | Production build | `npm run build` succeeds | Implemented |
| NFR-05 | Lint | `oxlint` reports no errors | Implemented (7 pre-existing warnings) |
| NFR-06 | Backend tests | Full pytest suite passes | Implemented; README records 167 passing tests across 19 modules |
| NFR-07 | Offline operation | All screens and the assistant work with no API key | Implemented |
| NFR-08 | Recovery | Interrupted runs are marked failed, never replayed | Implemented at startup |
| NFR-09 | Accessibility | Visible focus, labelled controls, reduced-motion support | Implemented; no formal WCAG audit |
| NFR-10 | Responsiveness | Usable from 360 px to 1920 px width | Implemented for main layouts; weekly verification only |
| NFR-11 | Portability | Runs on Windows with Python 3.11+ and Node 20+ | Implemented; verified on Windows 11 |
| NFR-12 | Auditability | Sensitive writes leave an audit row | Implemented |

---

## 12. Build, Run and Test Procedures

### 12.1 First-time setup

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1
```

The script creates `backend/.venv` from the lock file, installs frontend packages, copies `.env.example` to `.env` when missing, and initialises the schema.

### 12.2 Start both servers

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1
```

Or start them separately:

```bash
cd backend
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```bash
cd frontend
npm run dev
```

### 12.3 Seed demo data

```bash
cd backend
./.venv/Scripts/python.exe scripts/init_db.py
./.venv/Scripts/python.exe scripts/seed_demo.py            # add --reset to reseed
```

### 12.4 Checks

| Check | Command | Expected |
| --- | --- | --- |
| Type check | `cd frontend && npx tsc -b` | Exit code 0 |
| Build | `cd frontend && npm run build` | Build output in `dist/` |
| Lint | `cd frontend && npx oxlint` | No errors |
| Frontend tests | `cd frontend && npm test` | Vitest suite passes |
| Backend tests | `cd backend && ./.venv/Scripts/python.exe -m pytest` | All tests pass |
| Health | `GET http://127.0.0.1:8000/health` | `{"status":"ok","database":"ok","llm_mode":"..."}` |

### 12.5 Local URLs

| Service | URL |
| --- | --- |
| Web application | http://127.0.0.1:5173 |
| API root | http://127.0.0.1:8000 |
| Swagger UI | http://127.0.0.1:8000/docs |
| Health | http://127.0.0.1:8000/health |

Note: health is served at the root path. `/api/v1/health` does not exist.

---

## 13. Known Limitations and Future Improvements

### 13.1 Known limitations

| Area | Limitation |
| --- | --- |
| Concurrency | One worker thread runs agent turns; requests beyond the queue capacity receive 429 |
| Durability | A crash loses queued turns. Interrupted runs are failed, not resumed |
| Database | SQLite is a single file with one writer; no replication or backup automation |
| Migrations | No migration framework; only versioned steps in `init_db.py` (currently schema version 2) |
| Multi-shop | A user belongs to exactly one shop |
| Roles | Two roles only; no manager, accountant or read-only auditor |
| Notifications | No email, SMS or push notifications |
| Currency | One currency per shop; no exchange rates |
| Reports | Fixed daily, sales and inventory reports; no custom report builder or export to PDF/Excel |
| Time zones | Timestamps are stored as naive UTC and formatted in the browser |
| Accessibility audit | Not formally tested with assistive technology |
| Tests | No end-to-end browser test suite |

### 13.2 Future improvements

- Move to PostgreSQL and a durable queue (for example Celery or Redis) to allow more than one API process.
- Add refresh tokens, password reset and account lockout.
- Add a manager role with partial approval rights.
- Add CSV/PDF export for orders, Khata statements and reports.
- Add date-range filters and a custom report builder.
- Add audited product stock-take workflow with batch variance approval.
- Add per-shop notification preferences.
- Add automated accessibility checks and an end-to-end test suite.

---

## 14. Requirement Traceability

| Requirement area | Primary code location | Verification |
| --- | --- | --- |
| Authentication | `backend/app/core/security.py`, `api/routes/auth.py`, `frontend/src/auth/` | `tests/test_permissions.py`, frontend auth tests |
| Products and categories | `services/products.py`, `api/routes/products.py` | `tests/test_orders.py`, API tests |
| Inventory | `services/inventory.py`, `api/routes/inventory.py` | `tests/test_orders.py` stock cases |
| Customers and ledger | `services/customers.py`, `services/khata.py` | `tests/test_khata.py` |
| Orders | `services/orders.py`, `api/routes/orders.py` | `tests/test_orders.py` |
| AI turn execution | `agents/runtime.py`, `agents/executor.py`, `api/routes/ai.py` | `tests/test_ai_chat.py`, `test_ai_sse.py` |
| Agent workflow | `agents/graph.py`, `agents/nodes/` | `tests/test_agents.py` |
| Approvals | `agents/approvals.py`, `agents/nodes/approval.py` | `tests/test_ai_approvals_api.py` |
| Provider gateway | `llm/gateway.py`, `llm/groq.py`, `llm/gemini.py`, `llm/mock.py` | `tests/test_llm_*.py` |
| Schema and migration | `models/`, `db/init_db.py` | `tests/test_schema_migration.py` |
| Health | `main.py` | `tests/test_health.py` |
