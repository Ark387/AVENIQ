# AVENIQ --- Product & Technical Blueprint

**Version:** 1.0 \| **Type:** Agentic AI retail operations copilot \|
**Target:** Small retailers, initially Pakistan\
**Goal:** A locally runnable, zero-mandatory-cost MVP that helps
shopkeepers manage orders, customer credit (Khata), inventory and
business reports through natural-language commands.

## 1. Product summary

AVENIQ is not just a chatbot. It connects a conversational interface
to real retail records through a LangGraph workflow and validated
backend tools. A Supervisor coordinates three specialist agents:

1.  **Order & Customer Agent** --- finds customers/products, checks
    stock, prepares order drafts and retrieves purchase history.
2.  **Khata & Payment Agent** --- retrieves customer balances and ledger
    history, prepares payment entries and statements.
3.  **Inventory & Procurement Agent** --- identifies low/out-of-stock
    items, analyses stock movement and suggests replenishment.
4.  **Supervisor** --- classifies requests, routes work, coordinates
    agents, combines results and asks for clarification when needed.

**Core promise:** "Manage your shop through one intelligent assistant,
while specialist agents help handle orders, customer credit, inventory
and business insights."

## 2. Users and problems

**Primary user:** shop owner. **Secondary user:** shop staff with
restricted permissions.

Target shops include general stores, grocery, clothing, mobile
accessories and small electronics retailers.

Problems addressed: - Manual order and customer record keeping. -
Unclear outstanding credit and payment history. - Unexpected stock
shortages. - Time-consuming sales and daily closing reports. - Limited
access to affordable business insights.

## 3. MVP scope

### Must have

-   Login and owner/staff roles.
-   Dashboard with database-backed KPIs.
-   Product, category and customer management.
-   Order drafts and order tracking.
-   Customer Khata ledger and payment recording.
-   Inventory quantities, stock movements and low-stock alerts.
-   LangGraph Supervisor and three specialist agents.
-   Groq primary LLM and Gemini fallback, both configurable.
-   English and Roman Urdu requests.
-   AI chat with conversation history.
-   Agent activity timeline showing actual routing and tool events.
-   Human approval for sensitive operations.
-   Daily business report combining sales, Khata and inventory.
-   Audit logs, tests, seed data and setup documentation.

### Later, not required for MVP

Actual WhatsApp Business Cloud API, voice, OCR receipts, supplier
integrations, forecasting, multi-shop SaaS, mobile app and cloud
deployment. For the MVP, provide an in-app WhatsApp-style simulator
using the same chat API. Do not claim this is actual WhatsApp
integration.

### Out of scope

Paid hosting, paid databases, paid messaging services and any paid API
as a mandatory dependency.

## 4. Recommended technology

-   **Frontend:** React (retain compatible existing version), Vite,
    Tailwind CSS, React Router, Axios, Lucide React, Recharts.
-   **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic, SQLAlchemy
    2.x.
-   **Agents:** LangGraph, LangChain Core, supported Groq and Google
    GenAI integrations.
-   **Database:** SQLite for local MVP.
-   **Tests:** Pytest, HTTPX and compatible frontend test tooling.
-   **Configuration:** `.env` and `.env.example`; never commit secrets.

Use configurable model identifiers because free-tier model availability
and quotas can change. Groq is primary; Gemini is fallback for eligible
transient failures. Bound retries, validate structured output and show a
clear error if both fail. Provide a mock-LLM mode so the application can
still be demonstrated when free quotas are exhausted. Do not promise
unlimited free usage.

## 5. Existing-codebase strategy

Prefer adapting an existing retail application rather than generating
everything from scratch. Candidate foundation to assess:

-   Smart Cloud Inventory:
    https://github.com/diloshan-dev/Smart-Cloud-Inventory
-   LangGraph/FastAPI architecture reference:
    https://github.com/JoshuaC215/agent-service-toolkit
-   Official LangGraph documentation:
    https://docs.langchain.com/oss/python/langgraph/overview

These are candidates, not guarantees of compatibility or completeness.
Inspect current code, dependencies, licence, maintenance status and
actual functionality before choosing. Preserve required licence and
copyright notices. Use the agent toolkit as an architecture reference;
do not blindly merge repositories. If the retail foundation is
unsuitable or fails to run, report why and propose a minimal alternative
before rewriting it.

## 6. Functional requirements

**FR-01 Authentication:** login, secure password hashing, active-user
checks and role-based permissions.\
**FR-02 Products:** create, view, update, archive; unique SKU per shop;
validate prices and quantities.\
**FR-03 Customers:** profiles, phone search, purchase history and ledger
access.\
**FR-04 Orders:** create drafts, check product and stock, calculate
totals on the server, approve/complete/cancel eligible orders.\
**FR-05 Khata:** append-only debit/credit ledger, customer balance and
transaction statements.\
**FR-06 Inventory:** stock levels, movements, thresholds, low-stock and
out-of-stock lists.\
**FR-07 AI:** natural-language requests, intent classification,
specialist routing and conversation state.\
**FR-08 Collaboration:** coordinate multiple agents for combined daily
reports.\
**FR-09 Fallback:** bounded Groq-to-Gemini fallback and graceful
failure.\
**FR-10 Approval:** pause sensitive actions until an authorized owner
decision.\
**FR-11 Reports:** figures must come from database queries; clearly
separate facts from recommendations.\
**FR-12 Audit:** record important user actions, affected entity,
timestamps and approval/result.\
**FR-13 History:** persist conversations and agent-run summaries.\
**FR-14 Errors:** never report a write as successful before its database
transaction commits.

## 7. LangGraph design

Use LangGraph graph primitives directly: typed shared state, nodes,
conditional edges, specialist subgraphs/nodes, checkpointing and
interruption for approvals. Do not simulate agents with hardcoded text.

**Workflow:** START → validate request and user → Supervisor identifies
intent → conditional route → specialist agent(s) → validate business
rules → approval interruption if needed → execute authorized tool →
aggregate results → final response → END.

For a daily report, run read-only analysis from Order, Khata and
Inventory specialists (parallel where practical), then aggregate.

**Shared state fields:** `user_id`, `shop_id`, `conversation_id`,
`thread_id`, `user_message`, `messages`, `detected_intent`, `entities`,
`selected_agent`, `specialist_results`, `tool_results`,
`pending_approval`, `execution_status`, `final_response`, `error`.

**Tool examples** - Order: `search_customer`, `search_product`,
`check_stock`, `get_customer_orders`, `create_order_draft`. - Khata:
`get_customer_balance`, `get_customer_transactions`,
`prepare_payment_entry`, `generate_customer_statement`. - Inventory:
`get_inventory`, `get_low_stock_products`, `get_stock_movement`,
`calculate_reorder_quantity`, `prepare_reorder_suggestion`.

Every tool must authenticate the user, enforce shop scope and
permissions, validate input and business rules, use ORM/database
services, return structured results and audit sensitive writes. The LLM
must never execute raw SQL or determine final financial amounts. Show
concise explanations and real tool events, not private chain-of-thought
or fabricated progress.

## 8. Database schema

Use SQLAlchemy models and enforce foreign keys. Include `shop_id` on
business records for future multi-shop support, even if the MVP runs one
shop.

  -----------------------------------------------------------------------
  Table                               Important fields
  ----------------------------------- -----------------------------------
  `users`                             id, name, email, password_hash,
                                      role, is_active, created_at

  `shops`                             id, shop_name, currency, owner_id,
                                      created_at

  `categories`                        id, shop_id, name, description

  `products`                          id, shop_id, category_id, sku,
                                      name, description, price,
                                      cost_price, stock_quantity,
                                      reorder_level, unit, is_active

  `customers`                         id, shop_id, name, phone, address,
                                      notes, created_at

  `orders`                            id, shop_id, customer_id,
                                      order_number, subtotal, discount,
                                      total, status, created_by,
                                      approved_by, timestamps

  `order_items`                       id, order_id, product_id, quantity,
                                      unit_price, line_total

  `ledger_entries`                    id, shop_id, customer_id, order_id
                                      nullable, entry_type
                                      (DEBIT/CREDIT), amount,
                                      description, reference, created_by,
                                      approved_by, created_at

  `stock_movements`                   id, shop_id, product_id,
                                      movement_type, quantity,
                                      reference_type, reference_id,
                                      created_by, created_at

  `conversations`                     id, user_id, thread_id, title,
                                      timestamps

  `messages`                          id, conversation_id, sender,
                                      content, metadata_json, created_at

  `agent_runs`                        id, conversation_id, user_id,
                                      detected_intent, selected_agent,
                                      provider, status, started_at,
                                      completed_at

  `agent_events`                      id, agent_run_id, agent_name,
                                      event_type, tool_name, status,
                                      summary, created_at

  `approvals`                         id, user_id, agent_run_id,
                                      action_type, payload_json, status,
                                      decision_by, decision_at,
                                      created_at

  `audit_logs`                        id, user_id, action, entity_type,
                                      entity_id, before_json, after_json,
                                      created_at
  -----------------------------------------------------------------------

**Integrity rules:** enable SQLite foreign keys; unique SKU per shop;
non-negative stock and valid monetary values; derive customer balance
from ledger entries; ledger is append-only (use reversal/adjustment
entries); update stock and stock movement in one transaction; deduct
stock only once when an order is completed; use idempotency protection
for repeated requests.

## 9. API outline

Prefix all endpoints with `/api/v1`; use Pydantic request/response
models and authentication.

-   Auth: `POST /auth/login`, `POST /auth/register`, `GET /auth/me`
-   Dashboard: `GET /dashboard/summary`, `/dashboard/sales-trend`,
    `/dashboard/top-products`, `/dashboard/alerts`
-   Products: `GET/POST /products`, `GET/PUT/DELETE /products/{id}`,
    `GET /products/low-stock`
-   Customers: `GET/POST /customers`, `GET/PUT /customers/{id}`,
    `GET /customers/{id}/orders`, `/customers/{id}/ledger`
-   Orders: `GET/POST /orders`, `GET /orders/{id}`,
    `POST /orders/{id}/approve`, `/orders/{id}/cancel`
-   Khata: `GET /khata/summary`, `/khata/customers/{id}/balance`,
    `/khata/customers/{id}/transactions`, `POST /khata/payments`,
    `/khata/adjustments`
-   AI: `POST /ai/chat`, `GET /ai/conversations`,
    `GET /ai/conversations/{id}`, `GET /ai/runs/{id}`,
    `GET /ai/runs/{id}/events`
-   Approvals: `GET /approvals/pending`, `POST /approvals/{id}/approve`,
    `/approvals/{id}/reject`
-   Reports: `GET /reports/daily`, `POST /reports/daily/generate`,
    `GET /reports/sales`, `/reports/inventory`
-   System: `GET /health`, `GET /ai/providers/status` (never expose
    credentials).

## 10. UI/UX direction

Design concept: **Modern Retail Operations Console** --- professional,
restrained, clear and distinctive. Avoid generic AI dashboard styling,
excessive gradients, glowing robot graphics, excessive glassmorphism and
oversized rounded cards.

Suggested palette: - Background `#F6F7F5`; sidebar `#17232D`; text
`#202B33`; muted `#75818A`; accent `#167D72`; cards `#FFFFFF`; border
`#E4E8E5`. - Use semantic design tokens and accessible contrast; support
dark mode if time permits. - Use Inter or Manrope; tabular numerals for
currency and quantities. - Persistent left sidebar, compact top bar and
responsive content grid.

Navigation: Overview, AI Command Center, Orders, Customers, Khata,
Inventory, Reports, Approvals, Activity Logs, Settings.

**Dashboard:** date/shop greeting, KPIs (today's sales, orders,
outstanding credit, low-stock alerts), sales trend, recent orders, best
sellers, inventory alerts and recent activity.

**AI Command Center:** conversation list, chat panel and agent activity
panel. Show selected agent, actual tool events, status, approval and
result summary.

**Khata:** outstanding total, payments received, customer ledger, search
and statement view. Format currency in PKR by default, configurable per
shop.

**Inventory:** product table, stock status, thresholds and reorder
suggestions.

All buttons must work. Include loading, empty, error, success and
confirmation states. Use real API data, never hardcoded dashboard
figures.

## 11. Business rules and safety

1.  Verify product/customer existence on the backend.
2.  Check stock before order completion.
3.  Obtain prices from database records; calculate totals server-side.
4.  Never permit negative stock.
5.  Deduct stock exactly once per completed sale.
6.  Every credit sale/payment must create the correct ledger entry.
7.  Balance = total debit entries − total credit entries.
8.  Require authorized approval for payment recording, stock
    adjustments, order completion/cancellation and other configured
    sensitive actions.
9.  Record approvals and sensitive operations in audit logs.
10. Enforce role permissions and shop-level data isolation on every
    endpoint and tool.
11. Use transactions for related database writes and idempotency keys
    where needed.
12. Do not execute LLM-generated SQL or code.
13. Do not expose API keys or unnecessary customer data in logs.
14. Failed AI calls must never create false success messages.

## 12. Non-functional requirements

-   Local Windows development and understandable setup.
-   Responsive, accessible UI.
-   Clear error handling and provider timeouts.
-   Database consistency and recoverable approval workflows.
-   Modular code: separate routes, schemas, models, services, tools,
    agents and graph.
-   Automated tests for business-critical operations.
-   Synthetic demo data only.

## 13. Acceptance tests

The MVP is complete when: - It starts locally and a user can log in. -
Dashboard figures come from SQLite. - Products and customers can be
managed. - An order draft can be created and validated. - Order Agent
handles a natural-language order request. - Khata Agent retrieves a real
ledger-derived balance. - Inventory Agent finds low-stock items. -
Supervisor routes all three request types correctly. - Daily report
coordinates all three specialists. - Groq primary and Gemini fallback
are configurable and tested. - Sensitive actions pause for approval and
are audited. - Agent activity shown in the UI reflects actual graph/tool
events. - Core tests pass and the project works in mock-LLM mode without
API quota.

## 14. Demonstration scenarios

Use fictional shop data.

1.  **Order:** "Ali ko 2 blue shirts medium size ka order bana do." →
    identify customer/product, check stock, calculate server-side and
    create a draft for review.
2.  **Khata:** "Ahmed ka kitna udhaar baqi hai?" → retrieve ledger and
    calculate balance.
3.  **Inventory:** "Kaun si products ka stock kam hai?" → list low-stock
    items and explain reorder quantities.
4.  **Daily report:** "Aaj ka complete business report generate karo." →
    collect sales, Khata and inventory findings and aggregate.
5.  **Payment:** prepare payment entry → request owner approval → record
    only after approval → show updated balance and audit event.

## 15. Development plan

**Phase 0 --- Repository assessment:** inspect licence, README,
dependencies, frontend, backend, database, routes and auth; run original
app; record baseline and file-by-file change plan. Do not code before
assessment.

**Phase 1 --- Business foundation:** extend models, migrations/schema
setup, seed data, customer, ledger and stock movement services; test
transactions and rules.

**Phase 2 --- LLM providers:** implement configurable Groq and Gemini
clients, structured output, bounded fallback, timeouts and mock mode.

**Phase 3 --- Agents:** implement typed state, Supervisor, three
specialists, routing, parallel read-only reporting, checkpointing and
approval interruption.

**Phase 4 --- FastAPI:** add AI chat/run/events and approval endpoints;
connect authenticated tools and business services.

**Phase 5 --- UI:** refine design system; build AI Command Center, event
timeline, Khata, approvals and reports; connect all screens to APIs.

**Phase 6 --- QA:** test agents, database integrity, permissions,
provider failures, Roman Urdu, duplicate requests and end-to-end
workflows.

**Phase 7 --- Submission:** README, installation guide, PRD/SRS,
architecture and ER diagrams, API docs, test report, screenshots and
presentation.

## 16. Required deliverables

Working source code; database models and seed script; LangGraph graph
and agents; FastAPI APIs; React UI; approval workflow; tests;
`.env.example`; `.gitignore`; dependency files; README; architecture
diagram; ER diagram; API documentation; installation guide; test report
and demo scenarios.

## 17. Instructions to the AI coding assistant

Act as a senior full-stack engineer, LangGraph architect, database
designer and product UI/UX engineer.

**First response only:** inspect the supplied repository and deliver: 1.
Architecture and run status. 2. Existing pages, modules, tables and API
routes. 3. Existing auth and reusable features. 4. PRD gap analysis. 5.
Licence and dependency compatibility risks. 6. Proposed database and
agent changes. 7. UI redesign plan. 8. File-by-file implementation plan
and phases.

Do not modify code until this assessment is presented and approved.

After approval, implement one phase at a time. For each phase explain
changed files, implement complete functionality, run tests, fix failures
and update documentation. Preserve working features. Avoid unnecessary
rewrites. Do not use placeholders for core functionality or claim
untested features work. If a provider is unavailable, retain a
functional mock mode. Keep the app locally runnable and do not add
mandatory paid services.

**Final objective:** a working, original, locally runnable AVENIQ MVP
with real LangGraph multi-agent orchestration, reliable retail records,
validated business actions, human approval, transparent agent activity
and a polished professional interface.
