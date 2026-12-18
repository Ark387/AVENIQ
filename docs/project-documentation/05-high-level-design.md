# AVENIQ — High-Level Design (HLD)

**Project:** AVENIQ — Agentic Retail Operations Platform
**Document version:** 1.0
**Date:** 9 December 2026
**Document type:** High-Level Design
**Scope:** System architecture, components, communication and key design decisions

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Architectural Goals](#2-architectural-goals)
3. [System Context](#3-system-context)
4. [Container View](#4-container-view)
5. [Backend Component View](#5-backend-component-view)
6. [Frontend Component View](#6-frontend-component-view)
7. [AI Agent Architecture](#7-ai-agent-architecture)
8. [Data and Communication Flows](#8-data-and-communication-flows)
9. [Deployment View](#9-deployment-view)
10. [Cross-Cutting Concerns](#10-cross-cutting-concerns)
11. [Design Decisions and Trade-offs](#11-design-decisions-and-trade-offs)
12. [Quality Attributes](#12-quality-attributes)
13. [Known Limitations and Evolution Path](#13-known-limitations-and-evolution-path)

---

## 1. Introduction

This document describes the structure of AVENIQ at a level above individual functions: what the main parts are, what each part is responsible for, and how they communicate.

The design follows one central rule:

> **There is exactly one path to a business change: a service call. Screens and agents are both clients of that path.**

That rule explains most of the architecture in this document. It is why the AI assistant cannot invent a balance, why the API layer has almost no logic, and why the same validations protect a manual order and an agent-created order.

---

## 2. Architectural Goals

| ID | Goal | Architectural response |
| --- | --- | --- |
| AG-01 | Correct money and stock | Server-side calculation, `Decimal` money, single transaction per business action, conditional stock updates |
| AG-02 | One source of truth | Services own the rules; both REST routes and agent tools call them |
| AG-03 | Safe AI | Typed tools with permission checks, human approval interrupt, no model-supplied ids or amounts |
| AG-04 | Works offline | Mock provider, local fonts, no CDN, local SQLite |
| AG-05 | Clear separation of concerns | Routes → services → models; agents → tools → services |
| AG-06 | Explainable history | Append-only ledger, audit log, agent event timeline |
| AG-07 | Local simplicity | One API process, one database file, no broker |
| AG-08 | Replaceable AI providers | One gateway interface in front of Groq, Gemini and mock |

---

## 3. System Context

```mermaid
C4Context
    title AVENIQ system context
    Person(owner, "Shop owner", "Approves money-moving actions, reviews reports")
    Person(staff, "Shop staff", "Creates orders, checks stock and credit")
    System(aveniq, "AVENIQ", "Retail operations workspace with an agentic assistant")
    System_Ext(groq, "Groq API", "Hosted LLM provider (optional)")
    System_Ext(gemini, "Google Gemini API", "Hosted LLM provider (optional)")

    Rel(owner, aveniq, "Uses in a browser")
    Rel(staff, aveniq, "Uses in a browser")
    Rel(aveniq, groq, "Structured classification requests", "HTTPS")
    Rel(aveniq, gemini, "Fallback requests", "HTTPS")
```

Actors and external systems:

| Element | Responsibility |
| --- | --- |
| Owner | Full shop access; the only role that can approve, complete, cancel, adjust stock or manage the catalogue |
| Staff | Read access plus order drafting and submission |
| Browser client | Renders screens, holds the session token, calls the API |
| Groq | Optional primary hosted model for classification and extraction |
| Gemini | Optional fallback hosted model |
| Mock provider | Built-in deterministic planner used by default |

No payment provider, email service, message queue, cache or object store is part of the system.

---

## 4. Container View

```mermaid
flowchart TB
    subgraph Browser
        UI[React SPA<br/>Vite + TypeScript<br/>port 5173]
    end

    subgraph API["FastAPI application — port 8000"]
        HTTP[REST routes<br/>/api/v1]
        SVC[Service layer<br/>business rules]
        AG[Agent runtime<br/>LangGraph]
        GW[LLM gateway]
    end

    subgraph Storage
        DB[(aveniq.db<br/>shop records)]
        CP[(checkpoints.db<br/>graph state)]
    end

    EXT[Groq / Gemini REST]

    UI -->|JSON over HTTP, JWT bearer| HTTP
    HTTP --> SVC
    HTTP --> AG
    AG -->|typed tools| SVC
    AG --> GW
    GW -->|HTTPS when configured| EXT
    SVC --> DB
    AG --> CP
```

| Container | Technology | Responsibility | Key rule |
| --- | --- | --- | --- |
| Web application | React 19, TypeScript, Vite 8, Tailwind 4 | Screens, forms, session handling, streamed agent activity | Never calculates money or permissions |
| API | FastAPI, Pydantic, Uvicorn | Validate, authenticate, authorise, delegate | No business rules |
| Services | Python modules in `app/services` | Transactions, invariants, audit, aggregates | Only writer of business data |
| Agent runtime | LangGraph, LangChain Core | Classify, route, call tools, pause for approval | Never runs SQL |
| LLM gateway | Custom provider layer | Provider selection, fallback, structured output | Never sees shop records |
| Business database | SQLite (`aveniq.db`) | 16 tables of shop records | Money and stock constraints |
| Checkpoint store | SQLite (`checkpoints.db`) | Graph state and interrupts | Separate file from business data |
| Hosted providers | Groq, Gemini | Classification and extraction | Optional; mock is default |

### 4.1 Why two databases

The compiled graph holds one shared SQLite connection through `SqliteSaver`. Business writes also need short transactions. Keeping workflow state in a second file avoids one long-lived graph connection competing with business writes for the same lock, and makes it possible to delete or rebuild checkpoints without touching shop records.

---

## 5. Backend Component View

```mermaid
flowchart LR
    subgraph HTTP["API layer"]
        R1[auth routes]
        R2[products / customers]
        R3[orders / khata / inventory]
        R4[dashboard / reports]
        R5[ai / approvals]
        R6[system + /health]
    end

    subgraph CORE["Core"]
        CFG[config]
        SEC[security]
        PERM[permissions]
        MONEY[money]
        ERR[errors]
    end

    subgraph SERVICES["Services"]
        S1[auth]
        S2[products]
        S3[customers]
        S4[orders]
        S5[khata]
        S6[inventory]
        S7[dashboard]
        S8[ai_read]
        S9[audit]
    end

    subgraph AGENTS["Agent layer"]
        A1[runtime]
        A2[executor]
        A3[graph + nodes]
        A4[tools registry]
        A5[approvals + proposals]
        A6[events + stream]
    end

    subgraph LLM["Provider layer"]
        L1[gateway]
        L2[groq]
        L3[gemini]
        L4[mock]
    end

    MODELS[(SQLAlchemy models)]
    SCHEMAS[Pydantic schemas]

    HTTP --> SERVICES
    HTTP --> AGENTS
    AGENTS --> A4
    A4 --> SERVICES
    SERVICES --> MODELS
    HTTP --> SCHEMAS
    HTTP --> CORE
    SERVICES --> CORE
    AGENTS --> CORE
    AGENTS --> LLM
    SERVICES --> A6
```

### 5.1 Responsibilities

| Component | Files | Responsibility | Must not |
| --- | --- | --- | --- |
| Routes | `api/routes/*.py` | Parse request, resolve dependencies, call one service or runtime method, shape response | Contain business rules or SQL |
| Dependencies | `api/deps.py` | Bearer auth, owner guard, gateway and runtime injection | Trust client-supplied shop ids |
| Core | `core/*.py` | Configuration, JWT and password hashing, role checks, money quantisation, typed errors | Know about HTTP or agents |
| Services | `services/*.py` | Invariants, transactions, audit, aggregates, read models | Raise `HTTPException` |
| Models | `models/*.py` | Table definitions, relationships, small computed properties | Perform queries |
| Schemas | `schemas/*.py` | Input validation and response contracts | Reach the database |
| Agent runtime | `agents/runtime.py` | Conversation and run persistence, turn lifecycle, resume, recovery | Execute business logic directly |
| Executor | `agents/executor.py` | Serialise graph invocations on one worker, bound the queue | Persist state |
| Graph nodes | `agents/nodes/*.py` | Classify, plan, call tools, gate approval, produce text | Write SQL or read ORM objects |
| Tools | `tools/*.py` | Validate arguments, re-check identity, call services, record events | Accept shop or role from the model |
| Approvals | `agents/approvals.py`, `proposals.py` | Approval state machine, fingerprints, guarded execution | Let the resume payload decide what to execute |
| Provider layer | `llm/*.py` | One interface for model calls, structured output, fallback | Receive or return secrets to the UI |

### 5.2 Layering rule

```mermaid
flowchart TD
    UI[Frontend] --> API[FastAPI routes]
    API --> SVC[Services]
    API --> RT[Agent runtime]
    RT --> TOOLS[Tools]
    TOOLS --> SVC
    SVC --> ORM[SQLAlchemy models]
    ORM --> DB[(SQLite)]
    SVC -. raises .-> ERR[DomainError]
    ERR -. mapped once .-> API
```

An arrow never points backwards. Models do not call services. Services do not call routes. Tools do not open their own SQL.

---

## 6. Frontend Component View

```mermaid
flowchart TB
    MAIN[main.tsx] --> APP[App.tsx routes]
    APP --> AUTH[AuthProvider<br/>session + expiry]
    APP --> TOAST[ToastProvider]
    APP --> SHELL[AppShell]
    SHELL --> SIDE[Sidebar<br/>sections + role filter]
    SHELL --> TOP[Topbar<br/>breadcrumb + identity]
    APP --> PAGES[Pages]
    PAGES --> UI[UI primitives<br/>Card, Button, Badge, Field, Overlay, States]
    PAGES --> HOOK[useApi]
    PAGES --> APICLIENT[api client<br/>Axios + interceptors]
    APICLIENT --> BACKEND[FastAPI]
    PAGES --> FORMAT[format helpers<br/>money, date, number]
```

| Layer | Responsibility |
| --- | --- |
| Routing | Public login route, authenticated shell, owner-guarded settings, not-found route |
| Auth | Stores token, user and shop with an expiry; validates once with `/auth/me`; clears on `401` |
| Layout | Sidebar by role, top bar breadcrumb, content outlet |
| Pages | Data loading, filters, forms, table rendering, local dialog state |
| API clients | Typed functions per domain, one error normaliser |
| UI primitives | Presentation only, no data fetching |
| Hooks | `useApi` provides `data`, `loading`, `error`, `reload` |

Frontend rules:

- No page computes a balance, total or discount.
- The interface never claims success before the API returns.
- Every screen has loading, empty, error and success paths.

---

## 7. AI Agent Architecture

### 7.1 Graph shape

```mermaid
flowchart TD
    P[prepare] --> S[supervisor<br/>classify intent]
    S -->|ORDER / ORDER_COMPLETE / ORDER_CANCEL| O[order_agent]
    S -->|KHATA / PAYMENT| K[khata_agent]
    S -->|INVENTORY| I[inventory_agent]
    S -->|REPORT| FAN{{Send × 3}}
    S -->|UNKNOWN or clarification| R[respond]
    FAN --> RS[report_sales]
    FAN --> RK[report_khata]
    FAN --> RI[report_inventory]
    RS --> AN[analytics_agent]
    RK --> AN
    RI --> AN
    O -->|needs approval| G[approval_gate<br/>interrupt]
    K -->|needs approval| G
    O -->|read or clarification| R
    K -->|read or clarification| R
    I --> R
    AN --> R
    G -->|approved| E[execute_action]
    G -->|rejected or pending| R
    E --> R
    R --> F[finalize] --> END[END]
```

### 7.2 Agent responsibilities

| Node | Model call | Tools used | Can write business data |
| --- | --- | --- | --- |
| `supervisor` | `SupervisorDecision` | none | No |
| `order_agent` | `OrderPlan` | `search_customers`, `search_products`, `check_stock`, `create_order_draft`, `find_order` | Draft creation only; completion and cancellation become proposals |
| `khata_agent` | `KhataPlan` or `PaymentPlan` | `search_customers`, `get_customer_balance`, `get_customer_transactions`, `get_khata_summary` | No; payments become proposals |
| `inventory_agent` | `InventoryPlan` | `search_products`, `get_inventory`, `get_stock_movements`, `calculate_reorder_quantity`, `get_low_stock_products` | No |
| `report_*` nodes | none | `get_daily_report_facts`, `get_khata_summary`, `get_low_stock_products` | No |
| `analytics_agent` | none | `get_top_products`, optional `get_daily_report_facts` | No |
| `approval_gate` | none | none | No writes before or inside the interrupt |
| `execute_action` | none | none (calls `proposals.execute`) | Yes, through services |
| `respond` | none | none | No |

### 7.3 Identity and trust boundary

```mermaid
sequenceDiagram
    participant U as User
    participant API as Route
    participant RT as Runtime
    participant G as Graph
    participant T as Tool
    participant S as Service
    participant D as Database

    U->>API: POST /ai/chat {message}
    API->>API: decode JWT, load active user
    API->>RT: start/submit turn
    RT->>RT: persist run + user message
    RT->>G: invoke(state with user_id, shop_id, role)
    G->>G: supervisor classifies text only
    G->>T: invoke(tool, args from model)
    T->>D: reload user, check shop and role
    T->>S: business call with verified context
    S->>D: transaction + audit
    S-->>T: result
    T-->>G: ToolOutcome
    G-->>RT: final state
    RT->>D: persist run result + assistant message
    RT-->>API: turn result
    API-->>U: JSON
```

The model supplies words and quantities. It never supplies `shop_id`, `user_id`, role, price, total, balance or record ids. Those values come from the runtime-written state or from tool lookups.

### 7.4 Approval as a graph interrupt

`approval_gate` calls LangGraph's `interrupt()` with a small payload. The graph stops. The run is persisted as `WAITING_APPROVAL`. The REST decision endpoint records the owner's decision and resumes the graph with `Command(resume={"approval_id": ...})`.

Execution then performs four independent checks before any business write:

1. Reload the approval and confirm it belongs to the current shop.
2. Confirm the approving owner is still active and in the same shop.
3. Recompute the record fingerprint and compare it with the reviewed state.
4. Claim the row atomically (`APPROVED` + `result_summary IS NULL` → `EXECUTING`).

Only after all four does it call the service, using the approving owner as the actor.

---

## 8. Data and Communication Flows

### 8.1 Manual order completion

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant S as Order service
    participant P as Products
    participant L as Ledger
    participant D as Database

    B->>A: POST /orders/{id}/complete (owner token)
    A->>A: load user, require owner
    A->>S: complete_order
    S->>D: load order, check status APPROVED
    loop each order item
        S->>P: conditional stock decrement
        P-->>S: rowcount must be 1
        S->>D: add stock movement
    end
    alt payment type CREDIT
        S->>L: add DEBIT entry if not already posted
    end
    S->>D: set COMPLETED, completed_at, approved_by
    S->>D: audit row
    S->>D: commit
    S-->>A: order
    A-->>B: order JSON
```

Failure path: if any stock decrement returns zero rows, the service rolls back and returns `409 insufficient_stock`. No partial deduction is left behind.

### 8.2 Assistant turn with approval

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant X as Executor
    participant R as Runtime
    participant G as Graph
    participant T as Tools
    participant DB as Database

    B->>A: POST /ai/chat (idempotency key)
    A->>R: submit_turn
    R->>DB: create run + user message
    R->>X: queue execute_turn
    A-->>B: 202 {run_id, stream_url}
    B->>A: GET /ai/runs/{id}/events/stream
    X->>R: execute_turn
    R->>G: invoke graph
    G->>T: search_customers, balance checks
    T-->>G: verified data
    G->>DB: create PENDING approval
    G->>G: interrupt
    R->>DB: run = WAITING_APPROVAL
    A-->>B: agent.event frames, then run.status + turn.completed
    Note over B,DB: Owner opens Approvals and decides
    B->>A: POST /ai/approvals/{id}/decision APPROVED
    A->>R: resume
    R->>DB: atomic decide + claim
    R->>G: Command(resume)
    G->>T: fingerprint re-check
    G->>DB: service write + approval result
    R-->>A: turn result
    A-->>B: completed turn
```

### 8.3 Event streaming

The stream endpoint polls `agent_events` for rows with an id greater than the client cursor and writes Server-Sent Events.

| Frame | Meaning |
| --- | --- |
| `retry: 2000` | Initial reconnection hint |
| `agent.event` | One persisted event, with `id` |
| `run.status` | Terminal status for the run |
| `turn.completed` | Final turn payload, then the stream closes |
| `stream.timeout` | The stream exceeded its configured lifetime |
| `stream.error` | Run not found |

Heartbeats are comment lines. Reconnection uses `Last-Event-ID` or `?after_id=`. A disconnect stops only the stream; the turn keeps running in the executor.

---

## 9. Deployment View

```mermaid
flowchart LR
    subgraph PC["Developer or demo machine — Windows 11"]
        subgraph Proc1["Process 1: Vite dev server"]
            V[127.0.0.1:5173]
        end
        subgraph Proc2["Process 2: Uvicorn"]
            U[127.0.0.1:8000]
        end
        subgraph Files["backend/data"]
            F1[aveniq.db]
            F2[checkpoints.db]
        end
        V -->|proxy /api and /health| U
        U --> F1
        U --> F2
    end
    U -. optional HTTPS .-> Cloud[Groq / Gemini]
```

| Aspect | Current deployment |
| --- | --- |
| Hosting | Local machine only |
| Binding | Loopback `127.0.0.1` for both processes |
| Process count | 1 API process, 1 Vite process |
| Configuration | `.env` at project root or `backend/.env`, all values optional |
| Data | Two SQLite files under `backend/data` |
| TLS | Not configured |
| Backups | Manual file copy only |
| Start-up | `scripts/dev.ps1`, or two terminal commands |
| Shutdown | Stop both processes; the runtime closes the executor and checkpointer |

Startup order matters: the API must be reachable before the frontend proxies requests. The Vite proxy forwards `/api` and `/health` to port 8000.

---

## 10. Cross-Cutting Concerns

### 10.1 Authentication and authorisation

- JWT issued by `/auth/login` and `/auth/register`, verified on every protected route.
- The token carries `sub`, `shop_id` and `role`; the role in the database is re-read for guarded actions.
- Shop scope is applied in services, not only in routes.
- Agent tools repeat the identity check against the context, so a compromised or confused model cannot widen access.

### 10.2 Error handling

```mermaid
flowchart LR
    E[Exception raised] --> K{Type}
    K -->|DomainError| D[JSON detail + code<br/>400-429]
    K -->|LLMGatewayError| L[503 + provider categories]
    K -->|IntegrityError| I[409 generic conflict]
    K -->|Unexpected| X[500, no internals]
```

### 10.3 Consistency and concurrency

| Concern | Mechanism |
| --- | --- |
| Duplicate order submit | Unique idempotency key plus lookup before insert |
| Duplicate payment | Unique idempotency key; approval path uses `approval:<id>` |
| Duplicate chat turn | Unique `(conversation_id, idempotency_key)` |
| Concurrent stock change | Conditional `UPDATE` with a stock guard; `version` counter |
| Concurrent approval | Conditional update claims `EXECUTING` once |
| Graph invocation overlap | Single-worker executor |
| Crash during a turn | Startup recovery marks `RUNNING` runs failed and never replays them |

### 10.4 Observability

- `agent_events` is the operational timeline for AI work.
- `audit_logs` is the business trail for writes.
- Provider logs contain provider, model, latency, attempt and error category only.
- `/health` reports API and database reachability plus the effective LLM mode.

### 10.5 Configuration

Every setting has a safe default. This is a deliberate design choice: a reviewer can clone the repository, install dependencies and run the product with no keys and no `.env`.

---

## 11. Design Decisions and Trade-offs

| # | Decision | Alternative considered | Reason chosen | Cost |
| --- | --- | --- | --- | --- |
| D1 | Business rules in a service layer shared by routes and tools | Rules in routes, duplicated in agents | One implementation, one set of tests, no drift | More indirection for simple reads |
| D2 | Agents call typed tools, never SQL | Agent-generated SQL or direct ORM use | Permission checks and validation on every call | More code per capability |
| D3 | Human approval through a LangGraph interrupt | Approval flag checked inside the service | The graph can pause and resume with full context; the pause itself has no side effects | Requires a checkpointer and run state machine |
| D4 | Fingerprints bind an approval to reviewed state | Trust the approval row alone | Protects against a record changing between review and execution | Extra recomputation before every execution |
| D5 | Append-only ledger | Mutable balance column | Every balance is explainable; no lost history | More rows and aggregate queries |
| D6 | SQLite for both data and checkpoints | PostgreSQL, Redis | Zero setup, offline demo, single-file backup | One writer, single process |
| D7 | Mock provider as default | Require Groq or Gemini | Works with no quota and gives deterministic demos | Offline replies are rule-based, not generative |
| D8 | Single-worker executor | Thread pool or external queue | One shared checkpointer connection cannot safely run graphs in parallel | Turns are serialised; queue cap returns 429 |
| D9 | Token in browser storage with expiry | HttpOnly cookie session | Simple local SPA with a bearer API | Token is readable by page scripts; acceptable for local use only |
| D10 | Enums stored as strings | Native database enums | SQLite has no enum type; strings keep migrations simple | Validation relies on Python |

---

## 12. Quality Attributes

| Attribute | How the design supports it | Where it is weak |
| --- | --- | --- |
| Correctness | Single service path, `Decimal` money, database constraints, tests per rule | No formal verification; SQLite-only testing |
| Security | JWT, bcrypt, shop scoping, role checks in services and tools, secret-free responses | No MFA, no lockout, development JWT secret by default |
| Reliability | Transactions, idempotency, conditional updates, crash recovery that fails safely | Queued turns are lost on crash |
| Performance | Indexed reads, small aggregates, no N+1 in list endpoints except category and customer name lookups | Single worker for agents; charts limited to 30 points |
| Scalability | Stateless API layer in principle | SQLite and one process are hard limits |
| Maintainability | Layering, typed contracts, one UI primitive set, token-based styling | Some repeated table markup across pages |
| Testability | Service functions callable without HTTP; mock provider; dependency injection for the gateway | No browser end-to-end tests |
| Usability | Clear states, confirmations, role-aware actions, assistant transparency | Small-screen navigation and accessibility need more work |
| Portability | Python and Node only, local fonts, no cloud dependency | Verified on Windows only |

---

## 13. Known Limitations and Evolution Path

### 13.1 Current limits

| Limit | Consequence |
| --- | --- |
| Single API process and single worker | Throughput is capped; agent turns queue |
| SQLite single writer | Not suitable for multi-branch or many simultaneous cashiers |
| In-process queue | Crash loses queued turns |
| No migration framework | Schema changes are manual, guarded steps |
| Local-only deployment | No TLS, no remote access, no backup automation |
| Two roles | No manager or auditor role |
| Provider independence | Only Groq and Gemini are implemented |

### 13.2 A realistic next architecture

```mermaid
flowchart LR
    B[Browser] --> LB[Reverse proxy + TLS]
    LB --> API1[API instance]
    LB --> API2[API instance]
    API1 --> PG[(PostgreSQL)]
    API2 --> PG
    API1 --> Q[[Redis queue]]
    API2 --> Q
    W1[Agent worker] --> Q
    W1 --> PG
    W1 --> CP[(Postgres checkpointer)]
    API1 --> CP
    API2 --> CP
```

Changes this would require:

1. Replace SQLite with PostgreSQL; keep the same models and services.
2. Replace the in-process executor with a durable queue and separate worker processes.
3. Move the checkpointer to a shared store.
4. Add refresh tokens and a proper secret manager.
5. Add structured logging and metrics.

The service layer, tool registry, prompt contracts and approval state machine would carry over unchanged. That is the main benefit of keeping business rules out of the HTTP and agent layers.
