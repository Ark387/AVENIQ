# AVENIQ — Product Requirements Document (PRD)

**Product:** AVENIQ — Agentic Retail Operations Platform
**Document version:** 1.0
**Date:** 9 December 2026
**Document type:** Product Requirements Document
**Status:** Refers to the implemented product (Phase 4 backend, Phase 5 console UI)

---

## Table of Contents

1. [Product Summary](#1-product-summary)
2. [Problem Statement](#2-problem-statement)
3. [Target Users](#3-target-users)
4. [Goals and Non-Goals](#4-goals-and-non-goals)
5. [Product Scope](#5-product-scope)
6. [User Roles and Permissions](#6-user-roles-and-permissions)
7. [Features](#7-features)
8. [Use Cases](#8-use-cases)
9. [Functional Requirements](#9-functional-requirements)
10. [Non-Functional Requirements](#10-non-functional-requirements)
11. [Key User Flows](#11-key-user-flows)
12. [Product Metrics](#12-product-metrics)
13. [Release Status](#13-release-status)
14. [Known Limitations](#14-known-limitations)
15. [Future Improvements](#15-future-improvements)

---

## 1. Product Summary

AVENIQ is a web-based retail operations platform for small shops. It combines three things that are usually separate:

1. **Everyday records** — products, stock, customers, orders and customer credit (Khata).
2. **Business reporting** — today's sales, outstanding credit, low stock and order activity.
3. **An AI assistant** — a LangGraph agent team that answers questions and prepares work, while the shop owner keeps the final decision on anything that moves money or stock.

The product is designed for the Pakistani retail context: PKR amounts, Roman Urdu support in the assistant, and Khata as a first-class concept rather than an add-on.

Every figure on screen is calculated from the database. The assistant never invents a balance, price or order total; it calls the same business services that the screens use.

---

## 2. Problem Statement

A small shop owner usually works with a mix of paper registers, spreadsheets and memory.

Typical problems:

- **Credit is hard to track.** A customer takes goods on credit. The shop writes it in a notebook. Later nobody is sure of the exact balance, and disagreements are awkward.
- **Stock surprises.** A popular item runs out during the day because nobody checked the reorder level.
- **Money decisions are informal.** Anyone can complete an order or change a balance, and there is no clear record of who approved it.
- **Reporting takes time.** Daily totals require manual addition across a register.
- **Software is either too small or too large.** Simple billing apps do not track credit properly. Full ERP systems are expensive, complicated and need training.

AVENIQ addresses this with one workspace that a two-person shop can use:

- An append-only ledger for customer credit, so balances are always explainable.
- Stock that is deducted exactly once, when an order is completed.
- Owner-only approvals for sensitive actions, with an audit trail.
- A conversational assistant that reads the same data and prepares work, but cannot bypass approvals.

---

## 3. Target Users

### 3.1 Primary persona — Shop Owner ("Ayesha")

| Attribute | Detail |
| --- | --- |
| Role | Owner of a small grocery, general store or clothing shop |
| Age | 28–50 |
| Digital comfort | Uses a smartphone daily; comfortable with a web app if it is clear |
| Main tasks | Check daily sales, control credit, approve payments, restock, review reports |
| Pain points | Chasing unpaid credit, not knowing the day's total, unclear staff accountability |
| What she needs | Fast answers, trustworthy numbers, and control over money-moving actions |

### 3.2 Secondary persona — Shop Staff ("Bilal")

| Attribute | Detail |
| --- | --- |
| Role | Counter staff or helper |
| Main tasks | Create draft orders, look up products and stock, check a customer's balance, prepare requests |
| Pain points | Waiting for the owner to approve simple steps; retyping orders |
| What he needs | A fast order screen and a clear "waiting for owner approval" state |

### 3.3 Tertiary user — the customer at the counter

The customer does not log in. They benefit indirectly: correct balances, a written ledger history and a clear receipt-style order summary.

### 3.4 User context

| Context | Implication for the product |
| --- | --- |
| Busy counter, short interactions | Large targets, keyboard-friendly forms, fast search |
| Mixed English and Roman Urdu in speech | The assistant accepts both |
| Limited or no internet | Mock provider and local data; no CDN dependency |
| One shared computer | Clear role split and a visible signed-in identity |
| Trust in numbers | Server-side money, tabular figures, no client-side calculation |

---

## 4. Goals and Non-Goals

### 4.1 Product goals

| ID | Goal |
| --- | --- |
| G-01 | Keep customer credit accurate and explainable through an append-only ledger |
| G-02 | Prevent stock errors by deducting stock once, atomically, at order completion |
| G-03 | Keep the owner in control of money- and stock-moving actions |
| G-04 | Reduce the effort of daily reporting to a single screen and one assistant question |
| G-05 | Make AI assistance safe, auditable and useful without a paid API key |
| G-06 | Provide a professional, low-friction interface that a two-person shop can learn without training |

### 4.2 Non-goals (current release)

- Multi-branch or franchise management.
- Full accounting, tax filing or payroll.
- Supplier purchase orders and goods-received notes (reorder quantities are suggested only).
- E-commerce storefront or customer-facing app.
- Barcode hardware integration.
- Payment gateway or bank reconciliation.
- Native mobile clients.

---

## 5. Product Scope

### 5.1 Implemented scope

| Area | What exists |
| --- | --- |
| Identity | Email/password login, self-service owner registration, JWT session, owner and staff roles |
| Catalogue | Products with SKU, price, cost price, unit, reorder level, archive flag; categories |
| Inventory | Live stock list, low-stock filter, signed stock adjustment, movement history |
| Customers | Directory with live balance and order count, profile, edit, search by name or phone |
| Orders | Draft creation with server-side totals, submit, approve, complete, cancel |
| Khata | Shop summary, per-customer balance and statement, payment recording, manual adjustment |
| Dashboard | Today's sales, outstanding credit, low stock, pending orders, 7-day trend, top products, recent orders, low-stock alerts |
| Reports | Daily report, 30-day sales report, inventory valuation report |
| AI assistant | Chat with conversations, live agent activity, pending approval notice, polling fallback |
| Approvals | Owner approval centre for Khata payments, order completion and order cancellation |
| System | Provider status, safe settings, health check |
| Governance | Audit log for sensitive writes, approval history |

### 5.2 Not implemented

- Customer-facing portal, receipts printing, barcode scanning.
- Supplier records and purchase orders.
- Bulk import/export.
- Notifications outside the app.
- Dark theme or high-contrast theme.

---

## 6. User Roles and Permissions

| Capability | Owner | Staff |
| --- | --- | --- |
| Sign in, view shop identity | Yes | Yes |
| View dashboard, reports | Yes | Yes |
| View products, inventory, stock movements | Yes | Yes |
| Create, edit, archive products | Yes | No |
| Create categories | Yes | No |
| Adjust stock | Yes | No |
| View customers and balances | Yes | Yes |
| Create and edit customers | Yes | No (interface hides the action; backend allows creation but the console exposes it to owners) |
| Create a draft order | Yes | Yes |
| Submit an order for approval | Yes | Yes |
| Approve, complete, cancel an order | Yes | No |
| Record a Khata payment | Yes | No |
| Create a Khata adjustment | Yes | No |
| View approvals | All shop approvals | Only own requests |
| Decide an approval | Yes | No |
| Use the AI assistant | Yes | Yes |
| View own AI conversations | Yes | Yes |
| View another user's AI conversations | No | No |
| Open Settings | Yes | No (route is owner-guarded) |
| Run a provider probe | Yes | No |

Permission model summary:

- Permissions are enforced on the server. Hiding a button is a convenience, not the control.
- Every query is scoped to the authenticated user's shop.
- An approval is decided by an owner, and the approving owner becomes the executing actor.

---

## 7. Features

### F1 — Authentication and onboarding

**Description.** Email and password login with a JWT session. A new shop owner can register, which creates the shop and the owner account in one step.

**Why it matters.** All records belong to a shop, so identity is the base of data isolation.

**Acceptance criteria**

- Valid credentials return a token, user and shop.
- Invalid credentials return one message that does not reveal which field was wrong.
- An inactive account cannot sign in.
- The session expires and the interface returns the user to login.
- A signed-in user never sees another shop's data.

---

### F2 — Product catalogue

**Description.** Products carry a unique SKU per shop, name, optional description and category, selling price, cost price, stock quantity, reorder level, unit and active flag. Categories group products.

**Acceptance criteria**

- SKU is upper-cased and must be unique within the shop.
- Price and cost price must be zero or more.
- Stock cannot be edited through the product form; it changes through inventory or order flows.
- Archiving hides a product from selling but keeps history.
- Search matches name or SKU, and filters exist for category, low stock and archived items.

---

### F3 — Inventory

**Description.** A stock view per product with status (`IN_STOCK`, `LOW_STOCK`, `OUT_OF_STOCK`), a suggested reorder quantity, signed adjustments and a movement list.

**Business rule.** Suggested reorder quantity = `max(reorder_level × 2, reorder_level + 5) − stock_quantity`, never below zero.

**Acceptance criteria**

- Adjustment requires an owner and a reason.
- A negative adjustment cannot take stock below zero.
- Every adjustment writes a `stock_movements` row and an audit row.
- Every order completion writes one `OUT` movement per line.

---

### F4 — Customers

**Description.** Customer records with name, phone, optional address and notes. Phone is unique per shop.

**Acceptance criteria**

- Duplicate phone numbers in the same shop are rejected.
- The customer list shows the ledger-derived balance and order count.
- A customer page shows profile, ledger and order history.
- Balances are calculated by the ledger service, not stored as a column.

---

### F5 — Orders

**Description.** A four-step lifecycle with cancellation:

```
DRAFT → PENDING_APPROVAL → APPROVED → COMPLETED
                                    ↘ CANCELLED (from any state)
```

**Rules**

- Totals are computed from database prices: `line_total = unit_price × quantity`, `total = subtotal − discount`.
- Discount cannot exceed the subtotal; total must be greater than zero.
- Credit orders require a customer.
- Stock is checked and deducted only at completion, in one transaction.
- A credit order writes exactly one `DEBIT` ledger entry at completion.
- Cancelling a completed order returns stock and writes one reversing `CREDIT` entry.
- Completing or cancelling twice has no double effect.
- Order numbers follow `ORD-00001`, `ORD-00002`, unique per shop.

**Acceptance criteria**

- A staff member can create and submit an order but cannot approve or complete it.
- Stock never goes negative.
- A credit sale appears in the customer's Khata immediately after completion.

---

### F6 — Khata (customer credit)

**Description.** An append-only ledger with two entry types and five sources.

| Field | Values |
| --- | --- |
| Entry type | `DEBIT` (customer owes more), `CREDIT` (customer owes less) |
| Source | `SALE`, `PAYMENT`, `ADJUSTMENT`, `REVERSAL`, `OPENING` |

**Balance rule.** `balance = sum(DEBIT) − sum(CREDIT)`.

**Rules**

- Rows are never edited or deleted.
- A payment cannot exceed the outstanding balance.
- Payments and adjustments are owner-only.
- An idempotency key prevents a repeated payment from being recorded twice.

**Acceptance criteria**

- The statement lists entries newest first with description, type, source and amount.
- Recording a payment reduces the balance by exactly that amount.
- A cancelled credit sale leaves a `SALE` debit and a `REVERSAL` credit that net to zero.

---

### F7 — Dashboard

**Description.** One screen that answers "how is the shop doing today?".

Implemented cards and lists:

- Today's sales and today's order count.
- Outstanding Khata across the shop.
- Low-stock count with out-of-stock count as context.
- Pending orders awaiting approval.
- 7-day sales trend chart, with a clear empty state when every day is zero.
- Top products by revenue.
- Recent orders with status chips.
- Low-stock alerts with suggested reorder quantity.

**Acceptance criteria**

- Every value comes from a dashboard endpoint.
- A new shop with no completed sales shows an empty state, not a flat line that looks broken.
- Links lead to the related record or module.

---

### F8 — Reports

**Description.** Three read-only reports plus a daily facts block.

| Report | Contents |
| --- | --- |
| Daily | Sales total, completed orders, average order value, payments received, new credit issued, outstanding credit, low-stock and out-of-stock counts |
| Sales (1–90 days) | Day-by-day trend, total sales, total orders, top products |
| Inventory | Inventory value at cost, low-stock and out-of-stock counts, full stock rows |

**Acceptance criteria**

- Figures match the dashboard for the same day.
- Reports never write data.

---

### F9 — AI assistant

**Description.** A chat workspace where the user asks for an operation in plain English or Roman Urdu. A supervisor agent classifies the request and routes it to an order, Khata, inventory or reporting specialist.

Supported intents:

| Intent | Example |
| --- | --- |
| `ORDER` | "Create an order for Usman Tariq: 2 rice 5kg, 1 cooking oil" |
| `ORDER_COMPLETE` | "Complete order ORD-00004" |
| `ORDER_CANCEL` | "Cancel order ORD-00003" |
| `KHATA` | "What is Usman Tariq's balance?" |
| `PAYMENT` | "Record a payment of 500 for Usman Tariq" |
| `INVENTORY` | "Which products are low on stock?" |
| `REPORT` | "Give me today's business report" |
| `UNKNOWN` | Anything else; the assistant asks a clarifying question |

**Acceptance criteria**

- Read-only questions are answered from the database.
- Actions that move money or stock create an approval request and change nothing until the owner decides.
- The interface shows live agent activity without exposing prompts, keys or reasoning.
- If the event stream drops, the page polls the run status instead.
- Submitting the same message twice with the same idempotency key does not create a second run.

---

### F10 — Approvals

**Description.** An approval centre for three action types.

| Action type | Created when |
| --- | --- |
| `KHATA_PAYMENT` | The assistant prepares a customer payment |
| `ORDER_COMPLETE` | The assistant prepares completion of an approved order |
| `ORDER_CANCEL` | The assistant prepares cancellation of an order |

**Rules**

- An approval stores the action, a readable summary, a display block and a fingerprint of the reviewed records.
- Only an owner can decide.
- Approval triggers execution through the normal services with the approving owner as the actor.
- If the underlying record changed after the request, execution is refused and marked stale.
- A double decision or a repeated resume executes nothing twice.
- Staff see only their own requests; owners see the whole shop.

**Acceptance criteria**

- Approving a payment adds a ledger entry with source `PAYMENT` and a reference to the approval.
- Rejecting changes nothing.
- The approval card shows the requested state before the action, for example the balance before and after.

---

### F11 — Settings and system status

**Description.** Owner-only settings showing shop identity, account details, AI provider plan and read-only runtime values.

**Acceptance criteria**

- No credential is ever displayed or returned.
- Provider cards show configured/available state, model and role (primary, fallback, offline).
- Staff cannot reach the page.

---

## 8. Use Cases

### UC-01 — Create and complete a cash sale

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Staff | Opens Orders, creates a draft with two products |
| 2 | System | Prices the lines from the database and shows the total |
| 3 | Staff | Submits the order for approval |
| 4 | Owner | Opens the order and approves it |
| 5 | Owner | Completes the order |
| 6 | System | Deducts stock atomically, writes movements, marks the order completed |

Result: stock is correct, the order appears in today's sales, and an audit trail exists.

---

### UC-02 — Credit sale and later payment

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Owner | Creates a credit order for a named customer |
| 2 | Owner | Approves and completes it |
| 3 | System | Writes one `DEBIT` ledger entry for the order total |
| 4 | Owner | Opens the customer page and records a partial payment |
| 5 | System | Writes a `CREDIT` entry; balance drops |

Result: the balance is explainable line by line, and no row was edited.

---

### UC-03 — Ask the assistant for a low-stock list

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Owner | Opens the AI assistant and asks "Which products are low on stock?" |
| 2 | System | Supervisor routes to the inventory agent |
| 3 | System | The agent calls the secured inventory tools for this shop |
| 4 | System | Returns a formatted list with stock and reorder suggestions |

Result: no approval is needed because nothing changed.

---

### UC-04 — Assistant prepares a payment

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Owner | "Record a payment of 500 for Usman Tariq" |
| 2 | System | Resolves the customer, validates the amount against the balance |
| 3 | System | Creates a pending approval with a fingerprint and pauses the graph |
| 4 | Owner | Opens Approvals, reviews balance before and after, approves |
| 5 | System | Claims the approval, records the payment, resumes the graph, posts the confirmation |

Result: one payment, one ledger row, one audit entry.

---

### UC-05 — Assistant completes an order

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Owner | "Complete order ORD-00004" |
| 2 | System | Finds the order; if it is not approved, explains why it cannot continue |
| 3 | System | Creates an approval request |
| 4 | Owner | Approves |
| 5 | System | Re-validates status and fingerprint, deducts stock, completes the order |

Result: stock and order status match the direct order screen behaviour.

---

### UC-06 — Reject a risky request

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Owner | Sees a pending payment approval for an amount that looks wrong |
| 2 | Owner | Rejects it |
| 3 | System | Marks the approval rejected and resumes the graph with a "nothing was executed" message |

Result: no ledger entry exists.

---

### UC-07 — Handle a changed record

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Owner | Leaves an approval pending |
| 2 | Owner | Records a different payment directly on the customer page |
| 3 | Owner | Returns and approves the old request |
| 4 | System | Recomputes the balance fingerprint, sees the change, refuses execution and reports the request as stale |

Result: the shop is never charged twice from an outdated screen.

---

### UC-08 — New shop owner signs up

| Step | Actor | Action |
| --- | --- | --- |
| 1 | Visitor | Registers name, email, password and shop name |
| 2 | System | Creates the shop and an owner account, returns a session |
| 3 | Owner | Adds categories and products, then creates the first order |

Result: an empty but fully working workspace.

---

## 9. Functional Requirements

| ID | Requirement | Priority | Status |
| --- | --- | --- | --- |
| FR-01 | Users sign in with email and password and receive a JWT | Must | Implemented |
| FR-02 | A visitor can register a shop and owner account | Should | Implemented |
| FR-03 | Every request is scoped to the token's shop | Must | Implemented |
| FR-04 | Owners manage products and categories; staff can read them | Must | Implemented |
| FR-05 | Stock changes only through order completion or an owner adjustment | Must | Implemented |
| FR-06 | Every stock change writes a movement row | Must | Implemented |
| FR-07 | Customers are unique by phone per shop | Must | Implemented |
| FR-08 | Customer balance is derived from ledger entries | Must | Implemented |
| FR-09 | The ledger is append-only | Must | Implemented |
| FR-10 | A payment cannot exceed the outstanding balance | Must | Implemented |
| FR-11 | Orders follow the draft → pending → approved → completed lifecycle | Must | Implemented |
| FR-12 | Order totals are computed server-side | Must | Implemented |
| FR-13 | Discount cannot exceed subtotal and total must exceed zero | Must | Implemented |
| FR-14 | Credit orders require a customer | Must | Implemented |
| FR-15 | Completing an order deducts stock exactly once | Must | Implemented |
| FR-16 | Completing a credit order writes exactly one debit entry | Must | Implemented |
| FR-17 | Cancelling a completed order restores stock and reverses the ledger entry | Must | Implemented |
| FR-18 | Order creation accepts an idempotency key | Should | Implemented |
| FR-19 | The dashboard shows today's sales, credit, low stock and pending orders | Must | Implemented |
| FR-20 | The sales trend covers 1 to 30 days | Should | Implemented |
| FR-21 | Reports cover daily, sales and inventory views | Must | Implemented |
| FR-22 | The assistant accepts English and Roman Urdu | Should | Implemented |
| FR-23 | The assistant classifies intent and routes to a specialist | Must | Implemented |
| FR-24 | The assistant answers read-only questions from the database | Must | Implemented |
| FR-25 | Money- and stock-moving assistant actions require owner approval | Must | Implemented |
| FR-26 | Approval execution is atomic and executes once | Must | Implemented |
| FR-27 | Execution is refused when the underlying record changed | Must | Implemented |
| FR-28 | Agent activity is visible as a live timeline | Should | Implemented |
| FR-29 | Chat submissions are idempotent per conversation | Should | Implemented |
| FR-30 | The assistant works with no provider key | Must | Implemented |
| FR-31 | Sensitive writes create audit entries | Must | Implemented |
| FR-32 | Interrupted runs are reported, not replayed | Must | Implemented |
| FR-33 | Staff see only their own approval requests | Must | Implemented |
| FR-34 | Secrets are never returned by any endpoint | Must | Implemented |

---

## 10. Non-Functional Requirements

| ID | Category | Requirement |
| --- | --- | --- |
| NFR-P1 | Performance | Dashboard data loads in well under a second locally with the demo data set |
| NFR-P2 | Performance | Assistant read answers return in a few seconds in mock mode |
| NFR-P3 | Reliability | Stock and ledger effects happen in one transaction or not at all |
| NFR-P4 | Reliability | A duplicate submit or double click cannot create a second business effect |
| NFR-P5 | Usability | A first-time staff user can create an order without training |
| NFR-P6 | Usability | Every screen shows a clear loading, empty and error state |
| NFR-P7 | Accessibility | Controls are labelled, focus is visible, motion respects `prefers-reduced-motion` |
| NFR-P8 | Responsiveness | Screens work from small laptop width to wide desktop |
| NFR-P9 | Security | Role and shop checks happen on the server for every request |
| NFR-P10 | Privacy | Prompts, keys, customer content and reasoning are never logged or returned in events |
| NFR-P11 | Portability | Runs on Windows with Python 3.11+ and Node 20+ |
| NFR-P12 | Maintainability | Business rules live in services; routes stay thin; frontend types mirror API contracts |

---

## 11. Key User Flows

### 11.1 First sign-in

```mermaid
journey
    title Owner's first session
    section Enter
      Open the app: 4: Owner
      Sign in: 4: Owner
    section Understand
      See today's numbers: 5: Owner
      Notice low-stock alert: 3: Owner
    section Act
      Open the assistant: 4: Owner
      Ask for a report: 5: Owner
      Approve nothing yet: 5: Owner
```

### 11.2 The approval loop

```mermaid
stateDiagram-v2
    [*] --> Requested: staff or owner asks the assistant
    Requested --> PENDING: proposal stored, graph paused
    PENDING --> APPROVED: owner approves
    PENDING --> REJECTED: owner rejects
    APPROVED --> EXECUTED: fingerprint matches, claim won
    APPROVED --> STALE: records changed
    EXECUTED --> [*]
    STALE --> [*]
    REJECTED --> [*]
```

---

## 12. Product Metrics

These are the measures the project uses to judge whether the product works. No analytics package is installed, so the values are observed manually from the app and the database.

| Metric | Target | How to observe |
| --- | --- | --- |
| Time to create a draft order | Under 60 seconds | Manual test with demo data |
| Time to find a customer balance | Under 10 seconds | Customer list search or one assistant question |
| Ledger accuracy | Balance always equals debits minus credits | Recalculate from the statement |
| Stock accuracy | Stock equals opening stock plus ins minus outs | Compare product quantity with movements |
| Duplicate prevention | Zero duplicate orders or payments from retries | Repeat a submit or approval |
| Approval safety | Zero executions without an owner decision | Query approvals and ledger sources |
| Offline readiness | All screens and assistant usable with no key | Run with `LLM_MODE=mock` |

---

## 13. Release Status

| Phase | Scope | Status |
| --- | --- | --- |
| Phase 1 | Business rules, schema, auth, orders, Khata, inventory, dashboard, reports | Complete |
| Phase 2 | Provider layer: mock, Groq, Gemini, structured output, fallback, status | Complete |
| Phase 3 | LangGraph agents, tools, approvals, checkpoints | Complete |
| Phase 4 | AI interaction API, async execution, SSE, approvals API, recovery | Complete |
| Phase 5 | Full console UI: dashboard, assistant, orders, Khata, inventory, customers, reports, approvals, settings | Complete (visual upgrade applied) |
| Phase 6–7 | QA, documentation, diagrams, submission assets | Documentation in progress |

---

## 14. Known Limitations

| Area | Limitation |
| --- | --- |
| Assistant actions | Supported write actions are Khata payment, order completion and order cancellation. Product creation and stock adjustment are not available through chat |
| Assistant understanding | The offline mock planner uses keyword rules. It is deterministic and demo-safe, but less flexible than a hosted model |
| Reports | Fixed reports, no date-range picker beyond the sales window, no export |
| Customers | Credit limit per customer is not modelled |
| Suppliers | No supplier or purchase order records; replenishment is a suggestion only |
| Search | Simple name/SKU/phone matching; no fuzzy ranking |
| Concurrency | Single agent worker; larger shops would need a queue and a server database |
| Accounts | No password reset, MFA or user management screen for adding staff |
| Notifications | No alert outside the app |
| Localisation | Interface text is English; assistant input accepts Roman Urdu |
| Audit viewing | Audit rows are stored but no screen lists them |

---

## 15. Future Improvements

Prioritised suggestions, none of which are built:

1. **Staff management screen** — create staff accounts, deactivate users, reset passwords.
2. **Audit viewer** — filter audit entries by action, user and date.
3. **Credit limits** — warn or block a credit sale above a customer limit.
4. **Exports** — CSV and PDF for orders, statements and reports.
5. **Supplier and purchase orders** — convert suggested reorder quantities into a purchase draft.
6. **Barcode entry** — scan a SKU into the order line.
7. **Assistant action coverage** — add stock adjustment and product creation with the same approval pipeline.
8. **Server database and queue** — PostgreSQL plus a durable worker to remove the single-process limit.
9. **Notification preferences** — daily summary by email.
10. **Accessibility and end-to-end tests** — automated contrast and keyboard checks with a browser test suite.
