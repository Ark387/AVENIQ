# AVENIQ — Low-Level Design (LLD)

**Project:** AVENIQ — Agentic Retail Operations Platform
**Document version:** 1.0
**Date:** 9 December 2026
**Document type:** Low-Level Design
**Scope:** Modules, endpoints, service functions, agent workflow, tool execution, approvals, validation and transaction logic

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Module Catalogue](#2-module-catalogue)
3. [API Endpoint Reference](#3-api-endpoint-reference)
4. [Request and Response Contracts](#4-request-and-response-contracts)
5. [Service Layer Design](#5-service-layer-design)
6. [Agent Graph in Detail](#6-agent-graph-in-detail)
7. [Tool Registry and Execution](#7-tool-registry-and-execution)
8. [Approval Handling](#8-approval-handling)
9. [Authentication and Authorisation](#9-authentication-and-authorisation)
10. [Validation Rules](#10-validation-rules)
11. [Transaction and Concurrency Logic](#11-transaction-and-concurrency-logic)
12. [Streaming and Frontend Integration](#12-streaming-and-frontend-integration)
13. [Error Code Reference](#13-error-code-reference)
14. [End-to-End Scenarios](#14-end-to-end-scenarios)
15. [Testing Map](#15-testing-map)
16. [Implementation Notes and Limits](#16-implementation-notes-and-limits)

---

## 1. Introduction

Where the HLD explains the shape of the system, this document explains how each part works: which function is called, what it checks, what it writes, and what can go wrong.

All names below match the code exactly, so a reviewer can open the file and follow the same path.

---

## 2. Module Catalogue

### 2.1 Backend

| Module | Key contents | Responsibility |
| --- | --- | --- |
| `app/main.py` | `lifespan`, `app`, health route, exception handlers | Application wiring and translation of errors to HTTP |
| `app/core/config.py` | `Settings`, `get_settings`, mode helpers | Environment configuration with safe defaults |
| `app/core/security.py` | `hash_password`, `verify_password`, `create_access_token`, `decode_token` | bcrypt and JWT primitives |
| `app/core/permissions.py` | `require_owner`, `require_staff_or_owner` | Role assertions |
| `app/core/money.py` | `money`, `as_decimal`, `ZERO` | Decimal quantisation |
| `app/core/errors.py` | `DomainError` and subclasses | Typed business errors with HTTP status and code |
| `app/api/deps.py` | `get_current_user`, `get_owner`, `get_llm_gateway`, `get_agent_container`, `get_agent_runtime` | Route dependencies |
| `app/api/routes/*.py` | 11 route modules | Thin HTTP layer |
| `app/db/base.py` | `Base`, `TimestampMixin`, `utcnow` | Declarative base and naming conventions |
| `app/db/session.py` | `engine`, `SessionLocal`, `get_db`, `build_engine` | Engine and per-request session |
| `app/db/init_db.py` | `init_schema`, `schema_version`, `_migrate_v2` | Table creation and versioned migration |
| `app/models/*.py` | 9 model modules, 16 tables | Persistence model |
| `app/schemas/*.py` | 11 schema modules | Validation and response shapes |
| `app/services/auth.py` | `register_owner`, `authenticate`, `issue_token`, `get_shop` | Account lifecycle |
| `app/services/products.py` | `create_product`, `update_product`, `archive_product`, `list_products` | Catalogue rules |
| `app/services/customers.py` | `create_customer`, `update_customer`, `list_customers`, `balance_expression` | Customer records and balance SQL |
| `app/services/orders.py` | `create_order`, `submit_order`, `approve_order`, `complete_order`, `cancel_order`, `find_order` | Order lifecycle |
| `app/services/khata.py` | `customer_balance`, `list_transactions`, `record_payment`, `create_adjustment`, `summary` | Append-only ledger |
| `app/services/inventory.py` | `list_inventory`, `adjust_stock`, `list_movements`, `suggested_reorder_quantity`, `counts`, `inventory_value` | Stock |
| `app/services/dashboard.py` | `summary`, `sales_trend`, `top_products`, `alerts`, `daily_report` | Aggregates |
| `app/services/ai_read.py` | `conversation_for_user`, `run_for_user`, `list_approvals`, `turn_payload`, `list_events` | Scoped read models for the AI API |
| `app/services/audit.py` | `record` | Audit row creation inside the caller's transaction |
| `app/llm/base.py` | `LLMProvider`, `LLMResponse`, structured-output loop | Provider contract and repair loop |
| `app/llm/gateway.py` | `LLMGateway.plan`, `generate`, `status` | Provider order, fallback, status |
| `app/llm/factory.py` | `build_gateway`, `get_default_gateway` | Construction and caching |
| `app/llm/groq.py`, `gemini.py`, `mock.py` | Provider implementations | HTTP payloads and deterministic offline output |
| `app/llm/structured.py` | `schema_instruction`, `parse_structured`, `repair_instruction` | JSON extraction and validation |
| `app/agents/state.py` | `AgentState`, `Intent`, `ExecutionStatus` | Typed graph state |
| `app/agents/graph.py` | `build_agent_graph` | Graph wiring |
| `app/agents/container.py` | `AgentContainer.start/close` | One-time wiring in the lifespan |
| `app/agents/runtime.py` | `begin_turn`, `execute_turn`, `submit_turn`, `start_turn`, `resume`, `recover_interrupted_runs` | Turn lifecycle |
| `app/agents/executor.py` | `acquire`, `release`, `submit_reserved`, `run` | Single-worker queue |
| `app/agents/guardrails.py` | `ToolBudget`, limits | Hard bounds |
| `app/agents/approvals.py` | `create`, `decide`, `claim_execution`, `finish_execution`, `ensure_decider` | Approval state machine |
| `app/agents/proposals.py` | `prepare_payment`, `prepare_order_completion`, `prepare_order_cancellation`, `fingerprint_is_current`, `execute` | Proposal creation and guarded execution |
| `app/agents/events.py` | `record`, `update_run` | Agent event persistence |
| `app/agents/stream.py` | `run_event_stream` | SSE generator |
| `app/agents/nodes/*.py` | `supervisor`, `order_agent`, `khata_agent`, `inventory_agent`, report nodes, `analytics_agent`, `approval_gate`, `execute_action`, `respond` | Graph behaviour |
| `app/agents/mock_planner.py` | `agent_mock_handler` | Deterministic classification for mock mode |
| `app/tools/registry.py` | `tool`, `ToolSpec`, `invoke` | Tool registration and secured invocation |
| `app/tools/*.py` | 18 registered tools | Business capabilities for agents |

### 2.2 Frontend

| Module | Responsibility |
| --- | --- |
| `src/main.tsx`, `src/App.tsx` | Bootstrap, route table, providers |
| `src/auth/AuthProvider.tsx`, `context.ts`, `useAuth.ts` | Session state, validation, sign-in and sign-out |
| `src/auth/session.ts` | Storage key, read/write/clear, expiry check |
| `src/auth/RequireAuth.tsx` | Authentication and owner route guards |
| `src/api/client.ts` | Axios instance, token interceptor, `401` event, error normaliser |
| `src/api/auth.ts`, `business.ts`, `ai.ts`, `system.ts` | Typed endpoint wrappers |
| `src/api/types.ts` | Types mirroring backend schemas |
| `src/lib/useApi.ts` | Load/error/reload hook |
| `src/lib/format.ts` | Money, date, number and role formatting |
| `src/components/layout/*` | Shell, sidebar, top bar, navigation metadata |
| `src/components/ui/*` | Card, Button, Badge, Field, Overlay, States, Toast |
| `src/pages/*` | 14 screens |

---

## 3. API Endpoint Reference

All paths below are relative to `/api/v1` except the root health route. "Auth" means a valid bearer token is required. "Owner" means the owner role is also required.

### 3.1 Authentication

| Method | Path | Auth | Request | Response | Main errors |
| --- | --- | --- | --- | --- | --- |
| POST | `/auth/login` | No | `LoginRequest` | `TokenOut` | 401 `invalid_credentials`, 401 `account_disabled`, 422 |
| POST | `/auth/register` | No | `RegisterRequest` | `TokenOut` (201) | 409 `email_taken`, 422 |
| GET | `/auth/me` | Yes | — | `MeOut` | 401, 404 |

### 3.2 Products and categories

| Method | Path | Auth | Request | Response | Main errors |
| --- | --- | --- | --- | --- | --- |
| GET | `/products` | Yes | `q`, `category_id`, `include_inactive`, `low_stock` | `ProductOut[]` | 401 |
| GET | `/products/low-stock` | Yes | — | `ProductOut[]` | 401 |
| POST | `/products` | Owner | `ProductCreate` | `ProductOut` (201) | 403, 404 `category_not_found`, 409 `duplicate_sku` |
| GET | `/products/{id}` | Yes | — | `ProductOut` | 404 `product_not_found` |
| PUT | `/products/{id}` | Owner | `ProductUpdate` | `ProductOut` | 403, 404, 409 `duplicate_sku` |
| DELETE | `/products/{id}` | Owner | — | `ProductOut` archived | 403, 404, 422 `already_archived` |
| GET | `/categories` | Yes | — | `CategoryOut[]` | 401 |
| POST | `/categories` | Owner | `CategoryCreate` | `CategoryOut` (201) | 403, 409 `duplicate_category` |

### 3.3 Customers

| Method | Path | Auth | Request | Response | Main errors |
| --- | --- | --- | --- | --- | --- |
| GET | `/customers` | Yes | `q` | `CustomerWithBalance[]` | 401 |
| POST | `/customers` | Yes | `CustomerCreate` | `CustomerOut` (201) | 409 `duplicate_phone` |
| GET | `/customers/{id}` | Yes | — | `CustomerWithBalance` | 404 `customer_not_found` |
| PUT | `/customers/{id}` | Yes | `CustomerUpdate` | `CustomerOut` | 404, 409 `duplicate_phone` |
| GET | `/customers/{id}/orders` | Yes | `limit` 1–200 | `OrderListOut` | 404 |
| GET | `/customers/{id}/ledger` | Yes | `limit` 1–200 | `LedgerListOut` | 404 |

### 3.4 Orders

| Method | Path | Auth | Request | Response | Main errors |
| --- | --- | --- | --- | --- | --- |
| GET | `/orders` | Yes | `status`, `customer_id`, `limit` 1–200, `offset` | `OrderListOut` | 401 |
| POST | `/orders` | Yes | `OrderCreate` | `OrderOut` (201) | 404, 409, 422 `credit_requires_customer`, `invalid_discount`, `invalid_total`, `product_archived` |
| GET | `/orders/{id}` | Yes | — | `OrderOut` | 404 `order_not_found` |
| POST | `/orders/{id}/submit` | Yes | — | `OrderOut` | 404, 409 `invalid_status` |
| POST | `/orders/{id}/approve` | Owner | — | `OrderOut` | 403, 404, 409 |
| POST | `/orders/{id}/complete` | Owner | — | `OrderOut` | 403, 404, 409 `insufficient_stock` |
| POST | `/orders/{id}/cancel` | Owner | — | `OrderOut` | 403, 404 |

### 3.5 Khata

| Method | Path | Auth | Request | Response | Main errors |
| --- | --- | --- | --- | --- | --- |
| GET | `/khata/summary` | Yes | — | `KhataSummaryOut` | 401 |
| GET | `/khata/customers/{id}/balance` | Yes | — | `BalanceOut` | 404 |
| GET | `/khata/customers/{id}/transactions` | Yes | `limit` 1–200 | `LedgerListOut` | 404 |
| POST | `/khata/payments` | Owner | `PaymentCreate` | `LedgerEntryOut` (201) | 403, 404, 422 `invalid_amount`, `payment_exceeds_balance` |
| POST | `/khata/adjustments` | Owner | `AdjustmentCreate` | `LedgerEntryOut` (201) | 403, 404, 422 `invalid_amount` |

### 3.6 Inventory

| Method | Path | Auth | Request | Response | Main errors |
| --- | --- | --- | --- | --- | --- |
| GET | `/inventory` | Yes | `q`, `low_stock` | `InventoryRow[]` | 401 |
| GET | `/inventory/low-stock` | Yes | — | `InventoryRow[]` | 401 |
| GET | `/inventory/movements` | Yes | `product_id`, `limit` 1–200 | `StockMovementListOut` | 401 |
| POST | `/inventory/adjustments` | Owner | `StockAdjustmentCreate` | `InventoryRow` (201) | 403, 404, 409 `insufficient_stock`, 422 `invalid_quantity` |

### 3.7 Dashboard and reports

| Method | Path | Auth | Request | Response |
| --- | --- | --- | --- | --- |
| GET | `/dashboard/summary` | Yes | — | `DashboardSummaryOut` |
| GET | `/dashboard/sales-trend` | Yes | `days` 1–30 | `SalesTrendPoint[]` |
| GET | `/dashboard/top-products` | Yes | `limit` 1–20 | `TopProductRow[]` |
| GET | `/dashboard/alerts` | Yes | — | `DashboardAlertsOut` |
| GET | `/reports/daily` | Yes | `day` (date, optional) | `DailyReportOut` |
| GET | `/reports/sales` | Yes | `days` 1–90 | `SalesReportOut` |
| GET | `/reports/inventory` | Yes | — | `InventoryReportOut` |

### 3.8 AI interaction

| Method | Path | Auth | Request | Response | Notes |
| --- | --- | --- | --- | --- | --- |
| POST | `/ai/chat` | Yes | `ChatMessageIn`; query `wait` | `AgentTurnOut`, or `AgentTurnAcceptedOut` (202) | Default queues and returns 202; `?wait=true` waits |
| GET | `/ai/conversations` | Yes | `limit` 1–100, `offset` | `ConversationListOut` | Caller's conversations only |
| GET | `/ai/conversations/{id}` | Yes | — | `ConversationDetailOut` | Includes latest run and pending approval |
| GET | `/ai/conversations/{id}/messages` | Yes | `limit` 1–200, `before_id` | `MessageListOut` | Reverse pagination |
| GET | `/ai/runs/{id}` | Yes | — | `AgentRunOut` | Safe error code only |
| GET | `/ai/runs/{id}/events` | Yes | `after_id`, `limit` 1–200 | `AgentEventListOut` | Cursor by event id |
| GET | `/ai/runs/{id}/events/stream` | Yes | `after_id`, `Last-Event-ID` header | `text/event-stream` | Live events |

### 3.9 Approvals

| Method | Path | Auth | Request | Response | Notes |
| --- | --- | --- | --- | --- | --- |
| GET | `/ai/approvals` | Yes | `status` (default PENDING), `limit`, `offset` | `ApprovalListOut` | Owner: shop-wide; staff: own |
| GET | `/ai/approvals/{id}` | Yes | — | `ApprovalOut` | Same visibility rule |
| POST | `/ai/approvals/{id}/decision` | Owner | `ApprovalDecisionIn` | `AgentTurnOut` | Records the decision and resumes the graph |

### 3.10 System

| Method | Path | Auth | Response |
| --- | --- | --- | --- |
| GET | `/system/providers/status` | Yes | `LLMStatusOut` |
| POST | `/system/providers/probe` | Owner | `ProbeOut` |
| GET | `/system/settings` | Yes | currency, llm mode, timeout |
| GET | `/health` (root, not under `/api/v1`) | No | status, app, version, database, llm_mode |

---

## 4. Request and Response Contracts

### 4.1 Chat submission

```json
POST /api/v1/ai/chat
{
  "message": "Record a payment of 500 for Usman Tariq",
  "conversation_id": 12,
  "idempotency_key": "8c1f1e6a-5db2-4b5f-9d8f-0f6f1a1f2b3c"
}
```

Accepted response, HTTP 202:

```json
{
  "conversation_id": 12,
  "run_id": 34,
  "status": "RUNNING",
  "created_at": "2026-12-09T09:15:22",
  "stream_url": "/api/v1/ai/runs/34/events/stream",
  "events_url": "/api/v1/ai/runs/34/events",
  "run_url": "/api/v1/ai/runs/34"
}
```

Completed turn:

```json
{
  "conversation_id": 12,
  "run_id": 34,
  "status": "WAITING_APPROVAL",
  "response": "This action needs owner approval. Nothing has been changed yet.",
  "intent": "PAYMENT",
  "agents": ["khata"],
  "provider": "mock",
  "approval_id": 7,
  "error_code": null,
  "started_at": "2026-12-09T09:15:22",
  "completed_at": "2026-12-09T09:15:23"
}
```

### 4.2 Approval decision

```json
POST /api/v1/ai/approvals/7/decision
{ "decision": "APPROVED" }
```

Response is an `AgentTurnOut`. After a successful execution the `status` is `COMPLETED` and the `response` reads like "Payment of PKR 500.00 recorded for Usman Tariq. New balance: PKR 7,035.00."

### 4.3 Order creation

```json
POST /api/v1/orders
{
  "customer_id": 4,
  "items": [{ "product_id": 9, "quantity": 2 }, { "product_id": 14, "quantity": 1 }],
  "discount": "0.00",
  "payment_type": "CREDIT",
  "notes": "Deliver Friday",
  "idempotency_key": "0b6c2f5e-9a1d-4f2b-8c33-5b7f1a2d9e10"
}
```

The client never sends prices or totals. The response includes server-computed `subtotal`, `discount`, `total` and per-line `line_total`.

### 4.4 Money representation

All money is a JSON string with two decimals, for example `"7535.00"`. This keeps precision and avoids JavaScript float rounding. The frontend formats the string for display and never re-parses it for arithmetic.

### 4.5 Approvals payload

| Field | Type | Meaning |
| --- | --- | --- |
| `approval_id` | integer | Identifier |
| `action_type` | string | `KHATA_PAYMENT`, `ORDER_COMPLETE`, `ORDER_CANCEL` |
| `status` | string | `PENDING`, `APPROVED`, `REJECTED` |
| `summary` | string | One-line description |
| `display` | object | Human-readable block, shape depends on the action |
| `requested_by` | object | `{user_id, name}` |
| `decision_by` | object or null | `{user_id, name}` |
| `requested_at`, `decided_at` | timestamps | |
| `result` | string or null | `EXECUTED`, `STALE`, `FAILED`, `EXECUTING` |
| `conversation_id`, `run_id` | integers or null | Origin of the request |

---

## 5. Service Layer Design

### 5.1 `services/auth.py`

| Function | Logic | Transaction |
| --- | --- | --- |
| `register_owner` | Normalise email, reject duplicates, create shop, create owner, set `shop.owner_id` | One commit |
| `authenticate` | Look up by lower-case email, verify bcrypt, check `is_active` and shop presence; same error for wrong email or password | Read only |
| `issue_token` | Calls `create_access_token` with user id, shop id and role | None |
| `get_shop` | Load shop or raise `ValidationError` | Read only |

### 5.2 `services/products.py`

| Function | Rules | Side effects |
| --- | --- | --- |
| `create_product` | Owner only; category must belong to the shop; SKU trimmed and upper-cased; duplicate SKU rejected; money quantised | Audit `PRODUCT_CREATE` |
| `update_product` | Owner only; only supplied fields change; category and SKU re-validated; stock is not writable here | Audit `PRODUCT_UPDATE` with before and after |
| `archive_product` | Owner only; sets `is_active = False`; already archived raises 422 | Audit `PRODUCT_ARCHIVE` |
| `list_products` | Filters by shop, active flag, category, low stock and name/SKU search | None |
| `product_payload` | Adds category name, `is_low_stock`, `stock_status`, `version` | None |

### 5.3 `services/customers.py`

- `balance_expression()` returns the SQL `CASE` expression used by several aggregates: positive for `DEBIT`, negative for `CREDIT`.
- `balances_by_customer()` groups ledger entries per customer in one query.
- `list_customers()` joins balances and order counts in two extra queries, not one per row.
- `create_customer()` and `update_customer()` enforce phone uniqueness inside the shop and write audit rows.

### 5.4 `services/orders.py`

| Function | Preconditions | Effect |
| --- | --- | --- |
| `create_order` | At least one item; customer in shop if given; credit requires customer; products active and in shop; discount ≤ subtotal; total > 0 | Insert order and items, compute totals, audit, commit |
| `submit_order` | Status `DRAFT`; already pending returns unchanged | Status → `PENDING_APPROVAL`, audit |
| `approve_order` | Owner; status `PENDING_APPROVAL`; already approved returns unchanged | Status → `APPROVED`, set approver and time, audit |
| `complete_order` | Owner; status must be `APPROVED` (or already `COMPLETED` for idempotency); cancelled is rejected | Stock decrement per line, movements, optional ledger debit, status → `COMPLETED`, audit, commit |
| `cancel_order` | Owner; already cancelled returns unchanged | If completed: restore stock, `IN` movements, reversing credit; status → `CANCELLED`, audit |
| `find_order` | Accepts `ORD-xxxxx` or a numeric id | Returns the order or 404 |
| `_next_order_number` | Counts existing orders and probes for collisions | Returns `ORD-00001` style number |

### 5.5 `services/khata.py`

| Function | Rules |
| --- | --- |
| `customer_balance` | Returns `(debit, credit, debit − credit)` for one customer |
| `list_transactions` | Newest first, bounded by `limit` |
| `record_payment` | Owner only; amount > 0; amount ≤ outstanding; idempotency key returns the existing row | Writes `CREDIT / PAYMENT` |
| `create_adjustment` | Owner only; amount > 0; idempotency supported | Writes `DEBIT` or `CREDIT` with source `ADJUSTMENT` |
| `summary` | Per-customer positive balances only, sorted high to low, plus today's payment total |

### 5.6 `services/inventory.py`

| Function | Rules |
| --- | --- |
| `suggested_reorder_quantity` | `max(level × 2, level + 5) − stock`, minimum 0 |
| `list_inventory` | Active products only; optional low-stock filter and name/SKU search; includes category names |
| `adjust_stock` | Owner only; quantity cannot be zero; negative adjustment cannot exceed stock; conditional update guards the balance | Adds an `ADJUSTMENT` movement and an audit row |
| `list_movements` | Newest first, optional product filter, joined product names |
| `inventory_value` | `SUM(stock × cost_price)` for active products |
| `counts` | Low stock excludes zero stock; out-of-stock counts zero and below |

### 5.7 `services/dashboard.py`

All functions are read-only. `daily_report` returns facts only; it does not generate prose. The analytics agent is responsible for wording.

### 5.8 `services/ai_read.py`

This module is the read boundary for the AI API. It never mutates state.

| Function | Scoping rule |
| --- | --- |
| `conversation_for_user` | Conversation must match both `user_id` and `shop_id`, else 404 |
| `run_for_user` | Run's conversation must belong to the user |
| `approval_for_user` | Shop must match; staff can only see their own requests |
| `list_conversations` | Filtered by user and shop |
| `list_messages` | Cursor pagination on descending id, returned ascending |
| `list_events` | Cursor by event id, ascending |
| `list_approvals` | Shop-wide for owners, requester-only for staff |
| `safe_error_code` | Allow-list mapping, everything else becomes `agent_runtime_error` |
| `normalize_result` | Maps stored `result_summary` to `EXECUTING`, `STALE`, `FAILED` or `EXECUTED` |

---

## 6. Agent Graph in Detail

### 6.1 State fields

`AgentState` is a `TypedDict`. It contains only primitives, lists, dicts and LangChain messages so the checkpointer can serialise it.

| Field | Written by | Purpose |
| --- | --- | --- |
| `user_id`, `shop_id`, `user_role` | Runtime | Identity for tools; never model-supplied |
| `conversation_id`, `thread_id`, `agent_run_id` | Runtime | Persistence links |
| `graph_version` | `prepare` | State compatibility marker (currently 1) |
| `user_message` | Runtime | Current text |
| `messages` | Runtime (append) | LangChain message list |
| `detected_intent` | Supervisor | One of the intent values |
| `entities`, `selected_agents`, `clarification` | Supervisor and specialists | Routing and prompts |
| `specialist_results` | Specialists (append) | Structured evidence for the response |
| `tool_events`, `tool_call_count` | Reserved | Tool bookkeeping |
| `llm_provider` | Nodes that call the model | Provider name for the run record |
| `pending_action` | Specialist | Action summary and display block |
| `approval_id` | Specialist | Approval to gate on |
| `gate_decision` | Approval gate | `PENDING`, `APPROVED`, `REJECTED`, `MISSING` |
| `execution_status` | Nodes | `NONE`, `AWAITING_APPROVAL`, `EXECUTED`, `REJECTED`, `STALE`, `FAILED` |
| `execution_result` | Execute node | Service result data |
| `final_response` | Nodes and `respond` | Text shown to the user |
| `error` | Failure paths | Internal code, sanitised later |

### 6.2 Node contracts

| Node | Reads | Writes | Model schema |
| --- | --- | --- | --- |
| `prepare` | — | `graph_version`, `execution_status = NONE` | none |
| `supervisor` | `user_message` | `detected_intent`, `selected_agents`, `llm_provider`, `clarification`, `final_response` on unknown | `SupervisorDecision` |
| `order_agent` | `user_message`, identity | order data, `pending_action`, `approval_id`, `execution_status` | `OrderPlan` |
| `khata_agent` | `user_message`, `detected_intent` | balance or statement text, or `pending_action` for payments | `KhataPlan` or `PaymentPlan` |
| `inventory_agent` | `user_message` | stock text and results | `InventoryPlan` |
| `report_sales`, `report_khata`, `report_inventory` | identity | one `specialist_results` entry each | none |
| `analytics_agent` | `specialist_results` | merged report text and results | none |
| `approval_gate` | `approval_id`, `pending_action` | `gate_decision`, `execution_status` | none |
| `execute_action` | `approval_id` | `execution_result`, `final_response`, `gate_decision` | none |
| `respond` | `final_response`, `execution_status` | fallback text when empty | none |
| `finalize` | — | — | none |

### 6.3 Routing predicates

```python
route_supervisor(state):
    if clarification or intent == UNKNOWN: return "respond"
    if intent == REPORT: return [Send("report_sales"), Send("report_khata"), Send("report_inventory")]
    return mapping[intent]   # order / khata / inventory agent

_after_specialist(state):
    return "approval_gate" if execution_status == AWAITING_APPROVAL and approval_id else "respond"

route_after_gate(state):
    return "execute_action" if gate_decision == "APPROVED" else "respond"
```

The graph is acyclic. `recursion_limit` is set to 20 as a second safety bound.

### 6.4 Model contracts

| Schema | Fields | Constraint |
| --- | --- | --- |
| `SupervisorDecision` | `intent`, `agents`, `needs_clarification`, `clarification` | Intent limited to 8 literal values; agents limited to order, khata, inventory, analytics |
| `OrderPlan` | `action` (DRAFT/COMPLETE/CANCEL), `customer_query`, `items[]`, `payment_type`, `discount`, `order_reference`, clarification fields | Items ≤ 20; quantity 1–10,000; no ids or prices |
| `KhataPlan` | `action` (BALANCE/STATEMENT/SUMMARY), `customer_query` | No amounts |
| `PaymentPlan` | `customer_query`, `amount`, `reference`, `note` | Amount > 0 when present |
| `InventoryPlan` | `scope` (LOW_STOCK/ALL/MOVEMENTS/REORDER), `product_query` | No stock numbers |
| `ReportPlan` | `note` | Facts come from tools |

### 6.5 Prompt policy

Prompts live in `agents/prompts.py`. They contain instructions only. They never include customer records, balances, stock levels or keys. Each prompt states the same boundary: extract or classify, do not invent values, and leave missing data for a clarification question.

### 6.6 Guardrails

| Guard | Value | Enforced in |
| --- | --- | --- |
| Maximum input | 2000 characters | `runtime.begin_turn` |
| Maximum tool calls | 10 per run | `ToolBudget` in the registry |
| Maximum repairs | 2 | `llm/base.py` |
| Recursion limit | 20 | `runtime._config` |
| Queue capacity | 8 running plus queued | `AgentExecutor.acquire` |
| Stream lifetime | 900 s | `stream.run_event_stream` |

---

## 7. Tool Registry and Execution

### 7.1 Registration contract

```python
@tool(
    name="search_customers",
    input_model=SearchInput,
    description="Search customers by name or phone",
    requires_role="staff",   # "owner" for restricted tools
    kind="read",             # "write" for side-effecting tools
)
def search_customers(ctx, db, args) -> ToolOutcome: ...
```

`ToolSpec` stores the name, description, input model, handler, required role and kind. Importing `app.tools` registers everything.

### 7.2 Invocation pipeline

```mermaid
flowchart TD
    A[invoke(ctx, name, payload)] --> B{Known tool?}
    B -- No --> C[failure unknown_tool]
    B -- Yes --> D[Validate payload with input_model]
    D -- Invalid --> E[failure invalid_arguments]
    D -- Valid --> F[Record TOOL_CALL event]
    F --> G[budget.consume]
    G --> H[Open session]
    H --> I[Reload user, check active, shop, role]
    I --> J[Run handler]
    J --> K[Record TOOL_RESULT or TOOL_ERROR]
    K --> L[Return ToolOutcome]
```

Failure handling is deliberate:

| Failure | Result |
| --- | --- |
| Unknown tool | `unknown_tool` |
| Bad arguments | `invalid_arguments` with a count, not the raw exception |
| Budget exhausted | `tool_budget_exceeded` |
| Permission or domain error | Error code and message from the exception |
| Unexpected exception | Logged server-side; caller gets `internal_error` |

### 7.3 Registered tools

| Tool | Input | Role | Kind | Backing service |
| --- | --- | --- | --- | --- |
| `search_customers` | `query` | staff | read | `customers.list_customers` |
| `search_products` | `query` | staff | read | `products.list_products` (with token fallback) |
| `check_stock` | `product_id`, `quantity` | staff | read | `products.get_product` |
| `get_product` | `product_id` | staff | read | `products.get_product` |
| `create_order_draft` | customer, items, payment type, discount, notes, idempotency key | staff | write | `orders.create_order` |
| `get_customer_orders` | `customer_id`, `limit` | staff | read | `orders.list_orders` |
| `find_order` | `reference` | staff | read | `orders.find_order` |
| `get_customer_balance` | `customer_id` | staff | read | `khata.customer_balance` |
| `get_customer_transactions` | `customer_id`, `limit` | staff | read | `khata.list_transactions` |
| `get_khata_summary` | — | staff | read | `khata.summary` |
| `get_inventory` | `low_only`, `query` | staff | read | `inventory.list_inventory` |
| `get_low_stock_products` | — | staff | read | `inventory.list_inventory` |
| `get_stock_movements` | `product_id`, `limit` | staff | read | `inventory.list_movements` |
| `calculate_reorder_quantity` | `product_id` | staff | read | `inventory.suggested_reorder_quantity` |
| `get_dashboard_summary` | — | staff | read | `dashboard.summary` |
| `get_sales_trend` | `days` | staff | read | `dashboard.sales_trend` |
| `get_top_products` | `limit` | staff | read | `dashboard.top_products` |
| `get_daily_report_facts` | optional `day` | staff | read | `dashboard.daily_report` |

All tools are available to staff because every one is shop-scoped. The registry still supports `requires_role="owner"` for future restricted tools; no current tool uses it.

### 7.4 What tools deliberately do not do

- They do not take `shop_id` or `user_id` from arguments.
- They do not create approvals. Proposals are created by the specialist node through `proposals.py`, so the graph controls the interrupt.
- They do not format final user text. Formatters handle presentation.

---

## 8. Approval Handling

### 8.1 Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING: proposals.prepare_* creates the row
    PENDING --> APPROVED: approvals.decide(owner, APPROVED)
    PENDING --> REJECTED: approvals.decide(owner, REJECTED)
    APPROVED --> EXECUTING: claim_execution wins the conditional update
    EXECUTING --> EXECUTED: service commits, finish_execution
    EXECUTING --> STALE: fingerprint mismatch
    EXECUTING --> FAILED: service raises DomainError
    REJECTED --> [*]
    EXECUTED --> [*]
    STALE --> [*]
    FAILED --> [*]
```

`result_summary` carries the execution outcome and doubles as the claim flag. This means one column serves both "who got here first" and "what happened", which keeps the state machine small.

### 8.2 Decision rules

| Rule | Implementation |
| --- | --- |
| Only owners decide | `require_owner` inside `decide` |
| Approval must be in the owner's shop | `get_for_shop` |
| Decision must be `APPROVED` or `REJECTED` | Explicit check, else 409 `invalid_decision` |
| A second decision is a no-op | Returns the existing row with `changed = False` |
| Decision is atomic | Conditional `UPDATE ... WHERE status = PENDING` |

### 8.3 Execution rules (`execute_action` node)

| Step | Check | Failure behaviour |
| --- | --- | --- |
| 1 | Approval still exists in this shop | Refuse with a message |
| 2 | Status is `APPROVED` | Rejected or other status refuses |
| 3 | Approving owner is active and in the same shop | `FAILED` |
| 4 | Fingerprint matches current records | Mark `STALE`, record event, refuse |
| 5 | `result_summary` is still null | Refuse with an "already processed" message |
| 6 | Atomic claim returns one row | Refuse if another resume won |
| 7 | Service call succeeds | `FAILED: <code>`, no partial state |

### 8.4 Fingerprints

| Action | Fingerprint contents | Invalidated by |
| --- | --- | --- |
| `KHATA_PAYMENT` | `balance`, `total_debit`, `total_credit` as strings | Any new ledger entry for that customer |
| `ORDER_COMPLETE` | Status, total, sorted `[product_id, quantity]` list, reversed flag | Any change to the order or its items, or a status change |
| `ORDER_CANCEL` | Same order fingerprint | Any change to the order |

The fingerprint is computed when the proposal is prepared and recomputed at execution. This is what turns "I approved a payment of 500 against a balance of 7,535" into a checked claim rather than a blind instruction.

### 8.5 Resume path

`AgentRuntime.resume` runs inside the executor:

1. Reload the user and confirm the account is still valid and in the same shop.
2. Load the approval for the shop.
3. If a decision was supplied, record it.
4. If the approval is still `PENDING`, return 409 `approval_pending`.
5. If the approval has no run, return 422 `approval_orphaned`.
6. If the run or conversation is missing or from another shop, refuse.
7. If `result_summary` is already set, return the stored outcome without executing.
8. Otherwise invoke the graph with `Command(resume={"approval_id": id})`.
9. Persist the result, update the run and store the assistant message.

### 8.6 Double-decision behaviour

| Situation | Result |
| --- | --- |
| Owner clicks approve twice quickly | Second request sees a non-pending approval; the graph may be mid-execution, so the API reports "already being processed" or the stored outcome |
| Owner approves while a rejection was already recorded | No state change; the existing outcome is reported |
| Two processes resume the same approval | Only one claim update returns a row; the loser refuses |
| Payment service called twice | `approval:<id>` idempotency key returns the existing entry |

---

## 9. Authentication and Authorisation

### 9.1 Token contents

```json
{
  "sub": "2",
  "shop_id": 1,
  "role": "OWNER",
  "iat": 1765264522,
  "exp": 1765293322
}
```

- `sub` is the user id as a string.
- `exp` and `sub` are required by `decode_token`.
- Expired tokens raise `AuthError("Session expired, please sign in again")`.
- The role in the token is informational; guarded actions re-read the user row.

### 9.2 Request authentication flow

```mermaid
sequenceDiagram
    participant C as Client
    participant D as get_current_user
    participant S as security
    participant DB as Database
    C->>D: Authorization: Bearer <jwt>
    D->>S: decode_token
    alt invalid or expired
        S-->>D: AuthError 401
    end
    D->>DB: db.get(User, sub)
    alt missing, inactive or no shop
        D-->>C: 401 with a stable code
    end
    D-->>C: User object
```

### 9.3 Frontend session

| Concern | Implementation |
| --- | --- |
| Storage | Session object with token, user, shop and `expiresAt` |
| Validation on load | `/auth/me`; network errors keep the local session so screens can show their own error |
| Expiry check | Local expiry before the request; `401` afterwards |
| Global sign-out | Custom `aveniq:unauthorized` event from the Axios response interceptor |
| Cross-tab sync | `storage` event listener |
| Route guard | `RequireAuth` redirects to `/login` with the original path; `RequireOwner` blocks settings |

### 9.4 Authorisation matrix (implementation points)

| Action | Route guard | Service guard |
| --- | --- | --- |
| Product and category writes | `get_current_user` | `require_owner` |
| Stock adjustment | `get_current_user` | `require_owner` |
| Order approve, complete, cancel | `get_current_user` | `require_owner` |
| Khata payment and adjustment | `get_current_user` | `require_owner` |
| Provider probe | `get_owner` | — |
| Approval decision | `get_current_user` | `require_owner` inside `decide` |
| AI conversation and run reads | `get_current_user` | User and shop match in `ai_read` |

---

## 10. Validation Rules

### 10.1 Schema-level (Pydantic)

| Area | Rule |
| --- | --- |
| Login | Valid email; password 1–72 characters |
| Registration | Name 2–120, valid email, password 8–72, shop name 2–160, currency 2–8 |
| Product create | SKU 1–40, name 1–160, price ≥ 0 with 2 decimals, stock and reorder 0–1,000,000 |
| Product update | All fields optional; same bounds when supplied |
| Customer | Name 1–120, phone 5–32 |
| Order create | 1–50 items, quantity 1–100,000, discount ≥ 0, notes ≤ 1000, idempotency key 8–80 |
| Payment | Amount > 0, 2 decimals, reference ≤ 80, idempotency key 8–80 when present |
| Adjustment | Amount > 0, reason 3–255 |
| Stock adjustment | Quantity between −1,000,000 and 1,000,000, reason 3–255 |
| Chat | Message non-empty, ≤ 2000 characters |
| Approval decision | `APPROVED` or `REJECTED` |
| Query limits | Orders 1–200, messages 1–200, events 1–200, days 1–30 or 1–90, top products 1–20 |

### 10.2 Service-level

| Rule | Check |
| --- | --- |
| Shop membership | Every lookup compares `shop_id` |
| Customer and product existence | 404 when not found in this shop |
| Credit order customer | Required |
| Discount | Not greater than subtotal |
| Total | Greater than zero |
| Payment | Not greater than the outstanding balance |
| Stock | Never negative; negative adjustment cannot exceed stock |
| Status transitions | Explicit allowed-state checks with 409 |
| Duplicate SKU, phone, category | Case-insensitive checks with 409 |

### 10.3 Database-level

Unique constraints, foreign keys, check constraints and `NOT NULL` columns act as the final guard. A constraint failure is translated to a generic 409 rather than leaking SQL.

---

## 11. Transaction and Concurrency Logic

### 11.1 Order completion

```
BEGIN
  load order (shop-scoped)
  if status == COMPLETED: return order          # idempotent
  if status == CANCELLED: raise 409
  if status != APPROVED: raise 409
  for each item:
      UPDATE products
         SET stock_quantity = stock_quantity - :q,
             version = version + 1
       WHERE id = :pid AND shop_id = :sid AND stock_quantity >= :q
      if rowcount != 1: ROLLBACK; raise 409 insufficient_stock
      INSERT stock_movements (...)
  if payment_type == CREDIT and customer present and no SALE entry exists:
      INSERT ledger_entries (DEBIT, SALE, total)
  UPDATE orders SET status = COMPLETED, completed_at, approved_by
  INSERT audit_logs (ORDER_COMPLETE)
COMMIT
```

Key properties:

- The stock guard lives in the `WHERE` clause, so the check and the write are one statement.
- All lines succeed or none do.
- The ledger existence check makes a retry safe if the status update were ever lost.

### 11.2 Order cancellation of a completed order

```
BEGIN
  for each item:
      UPDATE products SET stock_quantity = stock_quantity + :q, version = version + 1
      INSERT stock_movements (IN, ORDER_REVERSAL, +q)
  find SALE debit entry for this order
  if found and no REVERSAL entry exists:
      INSERT ledger_entries (CREDIT, REVERSAL, same amount)
  set reversed_at, CANCELLED, cancelled_at
  audit
COMMIT
```

### 11.3 Stock adjustment

Positive quantity: unconditional `stock + q`. Negative quantity: `WHERE stock_quantity >= -q`. A zero-row result rolls back with 409.

### 11.4 Payment with idempotency

```
if idempotency_key:
    existing = SELECT ... WHERE shop_id AND idempotency_key
    if existing: return existing
balance = debit - credit
if amount > balance: 422
INSERT ledger entry
COMMIT
```

If two requests race, the unique `(shop_id, idempotency_key)` index rejects the loser with a conflict rather than a duplicate entry.

### 11.5 Agent turn idempotency

`begin_turn` checks `(conversation_id, idempotency_key)` before creating a run. On an integrity error it re-reads and returns a replay plan. The replay result reports the original run rather than starting new work.

### 11.6 Queue and executor

```mermaid
stateDiagram-v2
    [*] --> Reserved: acquire() increments pending
    Reserved --> Queued: submit_reserved
    Queued --> Running: worker picks it up
    Running --> Released: wrapped finally releases the slot
    Released --> [*]
    Reserved --> Released: begin_turn raised
```

`max_pending` is 8 by default. `acquire` raises `429 run_queue_full` when the bound is reached, and `429 executor_closed` during shutdown.

---

## 12. Streaming and Frontend Integration

### 12.1 Server stream

`run_event_stream` loops:

1. Send `retry: 2000`.
2. Open a short-lived session; load the run and any events after the cursor (up to 100).
3. If events exist, emit `agent.event` frames and continue immediately.
4. If the run is terminal, emit `run.status` then `turn.completed` and stop.
5. Otherwise sleep for `poll_seconds`, sending a heartbeat comment every 15 seconds.
6. At `timeout_seconds`, emit `stream.timeout` and stop.

Event frames use persisted ids, so `Last-Event-ID` is a valid cursor. A client disconnect ends the generator only.

### 12.2 Client consumption

`frontend/src/api/ai.ts` uses `fetch` with `ReadableStream` because `EventSource` cannot send an `Authorization` header.

| Client state | Behaviour |
| --- | --- |
| `RUNNING` | Open the stream from the current cursor |
| Stream error, first time | Reconnect once |
| Stream error again | Switch to polling every 1.8 s |
| Terminal status | Fetch the run and remaining events, refresh messages and conversation list |
| Duplicate events | De-duplicated by event id in component state |

### 12.3 Ordering guarantee

Events are written in their own short transaction as work happens. A run is marked terminal only after the final response is stored, so a client that sees `turn.completed` can immediately reload and find the assistant message.

---

## 13. Error Code Reference

### 13.1 HTTP mapping

| Class | Status | Example codes |
| --- | --- | --- |
| `AuthError` | 401 | `missing_token`, `invalid_credentials`, `account_disabled`, `inactive_user`, `no_shop` |
| `PermissionDenied` | 403 | `permission_denied`, `shop_mismatch`, `decider_inactive` |
| `NotFoundError` | 404 | `order_not_found`, `product_not_found`, `customer_not_found`, `category_not_found`, `conversation_not_found`, `run_not_found`, `approval_not_found` |
| `ConflictError` | 409 | `invalid_status`, `insufficient_stock`, `duplicate_sku`, `duplicate_phone`, `duplicate_category`, `email_taken`, `invalid_decision`, `approval_pending` |
| `ValidationError` | 422 | `invalid_amount`, `payment_exceeds_balance`, `invalid_discount`, `invalid_total`, `credit_requires_customer`, `product_archived`, `already_archived`, `invalid_quantity`, `approval_orphaned`, `run_missing`, `empty_message`, `message_too_long` |
| `RateLimitError` | 429 | `run_queue_full`, `executor_closed` |
| `DomainError` with explicit status | 503 | `agent_unavailable` when the agent container is not running |
| `LLMGatewayError` | 503 | `llm_unavailable` with provider attempt categories |
| `IntegrityError` | 409 | `conflict` |

### 13.2 Agent and tool codes

| Code | Meaning |
| --- | --- |
| `unknown_tool` | Tool name is not registered |
| `invalid_arguments` | Tool payload failed Pydantic validation |
| `tool_budget_exceeded` | More than 10 tool calls in one run |
| `internal_error` | Tool raised an unexpected exception |
| `agent_runtime_error` | Generic persisted run failure |
| `agent_runtime_interrupted` | The process restarted during the run |
| `approval_stale` | Records changed after approval |
| `approval_failed` | Execution raised a domain error |
| `unsupported_action` | Approval action has no execution branch |
| `missing_approval` | Gate reached without an approval id |

### 13.3 Safe exposure

`ai_read.safe_error_code` maps anything outside its allow-list to `agent_runtime_error`. Raw exception text, provider bodies and stack traces are never returned to the browser.

---

## 14. End-to-End Scenarios

### 14.1 Assistant payment with approval and execution

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant API as Approval route
    participant R as Runtime
    participant G as Graph
    participant A as approvals.py
    participant P as proposals.py
    participant S as khata.py
    participant DB as Database

    B->>API: POST /ai/approvals/7/decision {APPROVED}
    API->>R: resume(user, 7, APPROVED)
    R->>A: decide(owner, 7, APPROVED)
    A->>DB: UPDATE approvals SET status, decision_by, decision_at WHERE status = PENDING
    R->>DB: reload approval, run, conversation
    R->>G: Command(resume={approval_id: 7})
    G->>A: get_for_shop(7)
    G->>A: ensure_decider
    G->>P: fingerprint_is_current
    P->>S: customer_balance
    P-->>G: matches
    G->>A: claim_execution(7)
    A->>DB: UPDATE ... SET result_summary = 'EXECUTING' WHERE APPROVED AND result_summary IS NULL
    G->>P: execute(approval, owner)
    P->>S: record_payment(..., idempotency_key="approval:7")
    S->>DB: INSERT ledger_entries (CREDIT, PAYMENT)
    S->>DB: INSERT audit_logs
    S->>DB: COMMIT
    G->>A: finish_execution(7, "EXECUTED")
    G-->>R: final_response, execution_status EXECUTED
    R->>DB: run COMPLETED, assistant message
    API-->>B: turn result with new balance
```

### 14.2 Stale approval

1. Approval 7 is prepared against balance 7,535.00.
2. A direct payment of 1,000.00 is recorded on the customer page.
3. The owner approves approval 7.
4. `fingerprint_is_current` recomputes the balance and finds 6,535.00.
5. The node writes `STALE: records changed`, records `APPROVAL_STALE`, and returns a message saying nothing was executed.

### 14.3 Duplicate submission

1. The browser sends the same chat message twice with the same idempotency key.
2. The second `begin_turn` finds an existing run and returns a replay plan.
3. `submit_turn` releases the reserved slot and returns the plan without queueing work.
4. The client receives the original run id and status, so no second approval or payment can appear.

### 14.4 Assistant completes an order with insufficient stock

1. The owner asks to complete `ORD-00004`.
2. The order is approved, so a proposal is created.
3. The owner approves.
4. `complete_order` runs; a stock guard fails for one line.
5. The service rolls back and raises `insufficient_stock`.
6. `execute_action` records `FAILED: insufficient_stock` and returns a plain message.
7. The order stays `APPROVED` and no stock moved.

---

## 15. Testing Map

| Behaviour | Test module |
| --- | --- |
| Order lifecycle, totals, stock, ledger effects | `tests/test_orders.py` |
| Khata payments, adjustments, balances | `tests/test_khata.py` |
| Roles, shop isolation, unauthorised access | `tests/test_permissions.py` |
| Agent routing, tools, approvals, duplicate resumes, stale records | `tests/test_agents.py` |
| AI chat API, idempotency, queue limits | `tests/test_ai_chat.py` |
| Approval API authorisation and decisions | `tests/test_ai_approvals_api.py` |
| SSE frames, reconnect, disconnect | `tests/test_ai_sse.py` |
| AI read scoping | `tests/test_ai_api.py` |
| Provider gateway and fallback | `tests/test_llm_gateway.py` |
| Provider payloads and error mapping | `tests/test_llm_groq.py`, `tests/test_llm_gemini.py` |
| Mock provider and structured output | `tests/test_llm_mock.py`, `tests/test_llm_structured.py` |
| Configuration and modes | `tests/test_llm_config.py` |
| Provider status and probe endpoints | `tests/test_llm_api.py` |
| Schema migration v1 → v2 | `tests/test_schema_migration.py` |
| Health endpoint | `tests/test_health.py` |
| Frontend error normalisation | `src/api/client.test.ts` |
| Route guards and session | `src/auth/RequireAuth.test.tsx`, `src/auth/session.test.ts` |
| Navigation metadata | `src/components/layout/nav.test.ts` |
| Login screen behaviour | `src/pages/LoginPage.test.tsx` |

Provider tests use `httpx.MockTransport`, so no real external call is made. The suite covers 429, 401, 5xx, timeout, connection error, malformed body and invalid JSON.

---

## 16. Implementation Notes and Limits

### 16.1 Notes for a reviewer

- The agent layer writes business data only from `execute_action`, and only after four checks. Specialist nodes create proposals, not payments.
- Tool identity always comes from `ToolContext`, which the runtime builds from the authenticated user. The model cannot widen it.
- `respond` guarantees that every turn ends with a sentence, even if a node returns nothing.
- Startup recovery marks leftover `RUNNING` runs as failed. It never retries, because a business write may already have committed.
- The mock planner mirrors the live routing rules, so a demo without keys follows the same code path through the same tools.

### 16.2 Limits that shape the design

| Limit | Detail |
| --- | --- |
| Single worker | Graph invocations cannot overlap because they share one checkpointer connection |
| In-process queue | A crash loses queued turns; the startup recovery marks them failed |
| SQLite writes | Short transactions; no long-running graph work inside a business transaction |
| No run cancellation | `CANCELLED` exists as a status but no endpoint sets it |
| Limited assistant writes | Payment, order complete and order cancel only |
| No token refresh | A session ends and the user signs in again |
| No offline queue in the browser | A failed request is not retried automatically |
| No structured logging sink | Provider logs and `agent_events` are the available traces |
