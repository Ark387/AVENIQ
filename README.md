# AVENIQ

Agentic AI retail operations copilot for small shops: orders, customer credit
(Khata), inventory and business reports, driven through a supervisor +
specialist-agent LangGraph workflow with human approval for sensitive actions.

**Status: Phase 4 complete (AI interaction API + SSE).** Phase 1 business
rules, Phase 2 provider infrastructure and Phase 3 agents are unchanged and
fully tested. The agent workflow is now exposed over `/api/v1/ai/*` with
asynchronous turn execution, live Server-Sent Events, owner approvals and
strict per-user/shop isolation. The app runs on the deterministic mock provider
by default and needs no API key.

## What works right now

- 16-table SQLite schema with foreign-key enforcement, WAL and non-negative
  stock/money constraints (§8 of the blueprint).
- JWT authentication, owner/staff roles, per-shop data isolation.
- Products + categories, customers, order lifecycle with server-side totals,
  Khata ledger (append-only), stock movements, dashboard and reports.
- Owner-only approvals for completing/cancelling orders, payments and stock
  adjustments, all captured in audit logs.
- Idempotent order creation and Khata payments.
- 167 backend tests covering stock, ledger, permissions, isolation,
  idempotency, provider fallback, structured-output validation, agent routing,
  approvals, duplicate resumes, stale-record rejection, checkpoint restart,
  AI API authorization, queue limits, interrupted-run recovery and SSE
  reconnect/disconnect behaviour.
- LangGraph supervisor + Order/Khata/Inventory/Analytics specialists with typed
  tools, deterministic database-derived answers and parallel reporting.
- Owner approval interrupts for Khata payments, order completion and order
  cancellation, with atomic execution claims and stale-record revalidation.
- Provider-independent LLM layer: Groq (primary), Google Gemini (fallback) and a
  deterministic offline mock provider, all behind one gateway interface.
- Typed structured outputs validated with Pydantic, with bounded repair attempts.
- Bounded AUTO fallback, per-provider status reporting and an owner-only probe.
- AI interaction API: async chat submission, conversation history, run status,
  event timeline, live SSE with polling fallback, pending approvals and
  owner-only approve/reject.

## Architecture

```
React UI (Phase 5)
   │  Axios + JWT
   ▼
FastAPI  /api/v1        authentication, validation, authorization, routing
   │  (no business rules here)
   ▼
Services (app/services) retail rules, transactions, audit, Decimal money
   │
   ▼
SQLAlchemy models ──► SQLite (aveniq.db)

Phase 2 provider layer (app/llm):

FastAPI /system/providers/*  ──► LLMGateway
                                   ├── MockProvider   (offline, deterministic)
                                   ├── GroqProvider   (httpx → Groq REST)
                                   └── GeminiProvider (httpx → Gemini REST)

Phase 3 agents, exposed by the Phase 4 API:

FastAPI /api/v1/ai/chat ──► single-worker executor ──► AgentRuntime
                                                         │
                                    LangGraph supervisor ──► specialist agents
                                                         │ typed tools
                                                         ▼
                                                same service layer (never SQL)
                                                and the same LLM gateway
```

Rules this architecture enforces:

1. Agents never touch the database; they call typed tools that call services.
2. FastAPI is the only entry point for auth, validation and authorization.
3. Prices and totals are always computed server-side from database records.
4. The ledger is append-only; corrections are reversal/adjustment entries.
5. Stock is deducted exactly once, atomically, when an order is completed.
6. Every sensitive write is owner-authorized and audit-logged.

## AI provider infrastructure (Phase 2)

`backend/app/llm/` is isolated from the business layer: routes, services and
(future) agents only ever see `LLMGateway`/`LLMProvider`, never a provider SDK
or HTTP call.

| File | Responsibility |
| ---- | -------------- |
| `base.py` | `LLMProvider` interface, response type, prompt/validation pipeline |
| `groq.py` / `gemini.py` | Provider-specific REST payloads and error mapping |
| `mock.py` | Deterministic offline provider (schema-aware structured output) |
| `structured.py` | JSON extraction, Pydantic validation, repair prompts |
| `gateway.py` | Mode selection, one bounded fallback, last-error memory |
| `factory.py` | Builds providers and the cached default gateway from settings |
| `errors.py` | Error taxonomy used for fallback and status reporting |
| `log.py` | Redacting logger (metadata only; never prompts or keys) |

### Modes

| `LLM_MODE` | Behaviour |
| ---------- | --------- |
| `mock` (default) | Deterministic offline provider. No network, no keys, no quota. |
| `groq` | Groq only. **Never** switches provider, even on failure. |
| `gemini` | Gemini only. **Never** switches provider, even on failure. |
| `auto` | Configured primary first, then at most one fallback attempt. With no keys it degrades to `mock`. |
| `live` | Accepted as an alias for `auto` (Phase 0 compatibility). |

### Fallback rules

- A gateway call makes at most two model attempts: primary, then fallback.
- Explicit `groq`/`gemini` modes are treated as a deliberate test/selection and
do not fall back.
- No network retries happen inside a provider; `LLM_MAX_RETRIES` (0–2) only
controls structured-output repair attempts.
- Timeouts (`LLM_TIMEOUT_SECONDS`), rate limits, auth failures, network errors,
malformed responses and upstream 5xx errors have distinct categories.
- `AUTO` with no key configured for either provider uses the mock provider.

### Structured outputs

Callers pass a Pydantic model: `gateway.generate(messages, schema=MyModel)`.
The provider must return one JSON object; it is extracted (allowing fences or
prose), parsed, and validated. Invalid output gets at most the configured number
of repair attempts before a `malformed_response` error is raised. A reply is
never trusted merely because it contains JSON.

### Observability and safety

- `GET /api/v1/system/providers/status` reports mode, selected provider,
  per-provider model/configured/available flags and the last error category.
- `POST /api/v1/system/providers/probe` is an owner-only connectivity test. It
  is not an agent endpoint and never reads business records.
- Keys are read from the environment, sent only in request headers (Gemini uses
  `x-goog-api-key`, never a query string), and never returned by any endpoint.
- Logs contain provider, model, latency, attempt and error category only.

## Agent workflow (Phase 3)

```
AgentRuntime.start_turn()
   │
   ▼
prepare ──► supervisor (typed classification)
   │            ├── order_agent ─────► order draft / completion / cancellation
   │            ├── khata_agent ─────► balance / statement / summary / payment
   │            ├── inventory_agent ─► low stock / list / movements / reorder
   │            └── Send × 3 ────────► report_sales + report_khata + report_inventory
   │                                            └──► analytics_agent
   ▼
approval_gate (interrupt, no side effects) ──► execute_action ──► respond
```

The LLM only classifies intent and extracts names/quantities. Every number,
id, shop scope and permission comes from `app/tools` or the Phase 1 services.
The offline mock planner (`agents/mock_planner.py`) makes the same decisions
deterministically, so demos and tests never need a paid API call.

| File | Responsibility |
| ---- | -------------- |
| `state.py` | Typed graph state (primitives, lists, dicts, messages only) |
| `context.py` | Frozen runtime dependencies (gateway, session factory, settings) |
| `guardrails.py` | Tool budget, input length, recursion limit |
| `checkpoints.py` | Dedicated SQLite LangGraph saver (WAL, busy timeout) |
| `nodes/` | Supervisor, specialists, report fan-out, approval gate, executor |
| `approvals.py` | Approval state machine with atomic decide/claim updates |
| `proposals.py` | Fingerprinted proposals and execution through services |
| `runtime.py` | Conversation/run persistence, dedupe, resume, turn results |
| `tools/` | Registry (re-verifies user/shop/role) + read/proposal tools |

### Tools

All tools are registered with a Pydantic input model and re-load the
authenticated user on every invocation. `shop_id`, role and user identity are
taken from the runtime context, never from model output.

- Customers: `search_customers`
- Products/orders: `search_products`, `check_stock`, `get_product`,
  `create_order_draft`, `get_customer_orders`, `find_order`
- Khata: `get_customer_balance`, `get_customer_transactions`, `get_khata_summary`
- Inventory: `get_inventory`, `get_low_stock_products`, `get_stock_movements`,
  `calculate_reorder_quantity`
- Analytics: `get_dashboard_summary`, `get_sales_trend`, `get_top_products`,
  `get_daily_report_facts`

### Approval guarantees

1. An approval is bound to the exact action, customer/order, amount and a
   fingerprint of the reviewed record state.
2. Execution re-loads the approval, checks its shop, re-verifies the approving
   owner, recomputes the fingerprint and refuses if anything changed.
3. `EXECUTING` is claimed with a conditional update, so only one resume wins.
   Khata payments also pass `approval:{id}` as a service idempotency key.
4. Nothing is executed from the resume payload itself; the database row is
   authoritative and the requester stays distinct from the approver.
5. The graph pauses in `approval_gate`, which performs no writes.
6. The runtime reports success only after the service commits.

Schema version 2 adds `agent_runs.idempotency_key` with a unique
`(conversation_id, idempotency_key)` index; the migration is applied by
`init_schema` and covered by a v1→v2 test.

## AI interaction API (Phase 4)

All routes require the JWT bearer token; `app.state.agents` is wired in the
FastAPI lifespan.

| Method | Path | Notes |
| ------ | ---- | ----- |
| `POST` | `/ai/chat` | `202` + run id; `?wait=true` queues on the same executor and waits |
| `GET` | `/ai/conversations` | Caller's conversations only |
| `GET` | `/ai/conversations/{id}` | Detail + latest run + pending approval |
| `GET` | `/ai/conversations/{id}/messages` | History, `before_id` pagination |
| `GET` | `/ai/runs/{id}` | Run status, safe `error_code` |
| `GET` | `/ai/runs/{id}/events` | Persisted event timeline, `after_id` cursor |
| `GET` | `/ai/runs/{id}/events/stream` | SSE (`agent.event`, `run.status`, `turn.completed`) |
| `GET` | `/ai/approvals` | Owners: shop-wide; staff: own requests |
| `GET` | `/ai/approvals/{id}` | Visibility follows the same rule |
| `POST` | `/ai/approvals/{id}/decision` | Owner only, `APPROVED`/`REJECTED`, resumes through the executor |

**Execution model.** `POST /ai/chat` validates and persists the run, reserves a
queue slot, then submits graph execution to one `AgentExecutor` thread. Running
and queued turns count toward `AGENT_QUEUE_CAPACITY` (default 8); beyond that the
API returns `429 run_queue_full`. Approval resumes and `?wait=true` use the same
executor, so graph invocations never overlap on the shared SQLite checkpointer.

**SSE.** Event frames carry persisted ids; reconnect with `Last-Event-ID` or
`?after_id=`. A terminal run replays the remaining events, sends `run.status`
and `turn.completed`, then closes. Heartbeats are commented lines; a stream that
runs longer than `AGENT_SSE_TIMEOUT_SECONDS` (default 900) ends with
`stream.timeout`. Polling `/ai/runs/{id}` and `/ai/runs/{id}/events` is the
fallback. A disconnect stops only the stream, never the turn.

**Restart recovery.** On startup the container marks any run left `RUNNING` as
`FAILED` with `agent_runtime_interrupted` and records an event plus an assistant
message. Interrupted graph invocations are never replayed automatically, because
a business write may already have committed. Pending approvals and their
checkpoints are preserved and can be resumed safely. The single-worker executor
is a local MVP mechanism, not a durable distributed queue: queued work is lost
on a process crash by design.

**Authorization.** Conversations, runs, events and streams are strictly
per-user (owners cannot read staff chats) and shop-scoped; foreign ids return
`404` instead of leaking existence. Approval lists are shop-wide for owners and
requester-only for staff; only owners decide. Error payloads expose stable codes
(`conversation_not_found`, `run_not_found`, `approval_not_found`,
`agent_runtime_error`, `run_queue_full`, ...), never prompts, keys, stack traces
or raw exceptions.

## Tech stack

| Layer     | Choice                                                                 |
| --------- | ---------------------------------------------------------------------- |
| Frontend  | React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide |
| Backend   | Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2.x, SQLite                 |
| Agents    | LangGraph, LangChain Core, Groq (primary), Gemini (fallback), mock mode |
| Tests     | Pytest, HTTPX                                                          |

Verified on Python 3.15.2 / Windows 11. No paid service is required.

## Quick start (Windows)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1
```

`setup.ps1` creates `backend/.venv` from the pinned `requirements.lock.txt`,
installs frontend packages, copies `.env.example` to `.env` and initialises the
schema. `dev.ps1` starts the API on <http://127.0.0.1:8000> and the web app on
<http://127.0.0.1:5173>.

Seed the synthetic demo shop (optional but recommended):

```powershell
cd backend
.venv\Scripts\python.exe scripts/init_db.py
.venv\Scripts\python.exe scripts/seed_demo.py          # add --reset to reseed
```

### Demo accounts (synthetic data only)

| Role  | Email                    | Password    |
| ----- | ------------------------ | ----------- |
| Owner | `owner@aveniqstore.com`  | `Owner123!` |
| Staff | `staff@aveniqstore.com`  | `Staff123!` |

Demo data lives in `backend/data/aveniq.db` and is clearly labelled fictional:
1 shop, 24 products, 8 customers and 10 orders across the last week.

## Configuration

Copy `.env.example` to `.env`. Every value has a safe default; the app runs with
no `.env` at all.

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `LLM_MODE` | `mock` | `mock`, `groq`, `gemini` or `auto` |
| `LLM_PRIMARY_PROVIDER` | `groq` | First provider in `auto` |
| `LLM_FALLBACK_PROVIDER` | `gemini` | Second provider in `auto`; `none` disables it |
| `GROQ_API_KEY` | blank | Groq credential (header only) |
| `GEMINI_API_KEY` | blank | Gemini credential (header only) |
| `GROQ_MODEL` / `GEMINI_MODEL` | see `.env.example` | Model identifiers |
| `LLM_TIMEOUT_SECONDS` | `20` | Per-request network timeout |
| `LLM_MAX_RETRIES` | `1` | Structured-output repairs (0–2) |
| `JWT_SECRET` | dev value | Replace before sharing |

### Run in mock mode (no keys)

Leave both keys blank and `LLM_MODE=mock`. Everything works offline; the probe
reports `provider: "mock"` and text replies start with `[mock]`.

### Configure Groq

1. Create a free key at <https://console.groq.com/keys>.
2. In `.env`: `LLM_MODE=groq` (Groq only) or `LLM_MODE=auto` with
   `LLM_PRIMARY_PROVIDER=groq`.
3. Set `GROQ_API_KEY=...` and optionally `GROQ_MODEL=...`.
4. Restart the API and call the probe endpoint (Swagger is at `/docs`).

### Configure Gemini

1. Create a free key at <https://aistudio.google.com/app/apikey>.
2. In `.env`: `LLM_MODE=gemini`, or `LLM_MODE=auto` with
   `LLM_FALLBACK_PROVIDER=gemini`.
3. Set `GEMINI_API_KEY=...` and optionally `GEMINI_MODEL=...`.
4. Restart the API and check `/api/v1/system/providers/status`.

### Use both with fallback

```
LLM_MODE=auto
LLM_PRIMARY_PROVIDER=groq
LLM_FALLBACK_PROVIDER=gemini
GROQ_API_KEY=...
GEMINI_API_KEY=...
```

If Groq hits a rate limit, authentication problem, timeout, network failure or
5xx, the gateway tries Gemini exactly once. Both failing returns HTTP 503 with a
category per attempt; nothing is reported as success.

## API (all under `/api/v1`)

| Area      | Endpoints                                                                                             |
| --------- | ----------------------------------------------------------------------------------------------------- |
| Auth      | `POST /auth/login`, `POST /auth/register`, `GET /auth/me`                                              |
| Products  | `GET/POST /products`, `GET/PUT/DELETE /products/{id}`, `GET /products/low-stock`, `GET/POST /categories` |
| Customers | `GET/POST /customers`, `GET/PUT /customers/{id}`, `GET /customers/{id}/orders`, `GET /customers/{id}/ledger` |
| Orders    | `GET/POST /orders`, `GET /orders/{id}`, `POST /orders/{id}/submit`, `/approve`, `/complete`, `/cancel`   |
| Khata     | `GET /khata/summary`, `GET /khata/customers/{id}/balance`, `GET /khata/customers/{id}/transactions`, `POST /khata/payments`, `POST /khata/adjustments` |
| Inventory | `GET /inventory`, `GET /inventory/low-stock`, `GET /inventory/movements`, `POST /inventory/adjustments`  |
| Dashboard | `GET /dashboard/summary`, `/sales-trend`, `/top-products`, `/alerts`                                   |
| Reports   | `GET /reports/daily`, `/reports/sales`, `/reports/inventory`                                            |
| System    | `GET /health`, `/api/v1/system/providers/status`, `/api/v1/system/providers/probe` (owner-only), `/api/v1/system/settings` |
| AI        | `POST /ai/chat`, `GET /ai/conversations`, `/ai/conversations/{id}`, `/ai/conversations/{id}/messages`, `/ai/runs/{id}`, `/ai/runs/{id}/events`, `/ai/runs/{id}/events/stream`, `/ai/approvals`, `/ai/approvals/{id}`, `POST /ai/approvals/{id}/decision` |

Interactive docs: <http://127.0.0.1:8000/docs>.

Money is serialised as a decimal string (for example `"2385.00"`) so precision
survives JSON.

## Order lifecycle

`DRAFT → PENDING_APPROVAL → APPROVED → COMPLETED`, plus `CANCELLED`.

- Stock is checked and deducted only on completion, in one transaction.
- Credit orders write one `DEBIT` ledger entry on completion.
- Cancelling a completed order returns the stock and writes a reversing
  `CREDIT` entry; nothing is deleted.

## Tests

```powershell
cd backend
.venv\Scripts\python.exe -m pytest                     # all 167 tests
.venv\Scripts\python.exe -m pytest tests/test_llm_      # provider layer only
.venv\Scripts\python.exe -m pytest tests/test_agents.py # graph, approvals, isolation
.venv\Scripts\python.exe -m pytest tests/test_ai_       # AI API, approvals, SSE
```

Provider tests use `httpx.MockTransport`: no paid or real external API call is
made, and every failure path (429, 401, 5xx, timeout, connection error,
malformed body, invalid JSON) is exercised with a synthetic response.

## Project layout

```
backend/app/
  api/routes/      HTTP endpoints (thin)
  core/            config, security, permissions, money, errors
  db/              engine/session, declarative base, schema init
  models/          SQLAlchemy models (16 tables)
  schemas/         Pydantic request/response models
  services/        business rules + ai_read (scoped AI API read models)
  llm/             provider infrastructure (gateway, groq, gemini, mock, structured output)
  agents/          LangGraph state, nodes, approvals, runtime, checkpoints, executor, SSE stream
  tools/           typed tool registry (secured reads + order draft)
backend/scripts/   init_db.py, seed_demo.py, smoke_stack.py
backend/tests/     business-rule, API and agent tests
frontend/          React + TypeScript shell (full UI in Phase 5)
```

## Roadmap

- **Phase 2 (done)** — Groq/Gemini/mock providers, structured output, bounded fallback, provider status/probe.
- **Phase 3 (done)** — LangGraph state, supervisor + specialists, parallel reports, checkpoints, approval interrupts, atomic execution.
- **Phase 4 (done)** — AI chat/run/event and approval endpoints, async executor, SSE, restart recovery.
- **Phase 5** — Full console UI: dashboard, AI command center, orders, Khata, inventory, reports.
- **Phase 6–7** — QA, documentation, diagrams and submission assets.
