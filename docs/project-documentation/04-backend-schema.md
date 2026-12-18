# AVENIQ — Backend Database Schema

**Project:** AVENIQ — Agentic Retail Operations Platform
**Document version:** 1.0
**Date:** 9 December 2026
**Document type:** Database Schema Reference
**Schema version:** 2
**Verified against:** `backend/app/models/*.py`, `backend/app/db/base.py`, `backend/app/db/init_db.py`

---

## Table of Contents

1. [Overview](#1-overview)
2. [Conventions](#2-conventions)
3. [Entity Relationship Diagram](#3-entity-relationship-diagram)
4. [Table Reference](#4-table-reference)
5. [Enumerated Values](#5-enumerated-values)
6. [Indexes and Constraints](#6-indexes-and-constraints)
7. [Business Rules Enforced in Data](#7-business-rules-enforced-in-data)
8. [Derived Values and Aggregates](#8-derived-values-and-aggregates)
9. [Schema Creation and Migration](#9-schema-creation-and-migration)
10. [Seed Data](#10-seed-data)
11. [Known Limitations](#11-known-limitations)

---

## 1. Overview

AVENIQ stores shop records in one SQLite database file (`backend/data/aveniq.db`). LangGraph checkpoint state lives in a **separate** file (`backend/data/checkpoints.db`) so that business records and workflow state never compete for the same write lock.

The schema has **16 tables**:

| Group | Tables |
| --- | --- |
| Identity and tenancy | `users`, `shops` |
| Catalogue | `categories`, `products` |
| Inventory | `stock_movements` |
| Customers and credit | `customers`, `ledger_entries` |
| Sales | `orders`, `order_items` |
| Governance | `approvals`, `audit_logs`, `schema_version` |
| AI interaction | `conversations`, `messages`, `agent_runs`, `agent_events` |

Design choices worth stating up front:

- Every business row carries `shop_id`, directly or through its parent. Queries always filter by it.
- Money is `NUMERIC(12, 2)`, read and written as `Decimal`.
- The ledger is append-only; there is no balance column.
- Stock quantity lives on `products`, and every change also writes a `stock_movements` row.
- Idempotency keys are stored where duplicate submissions are possible.

---

## 2. Conventions

| Convention | Implementation |
| --- | --- |
| Timestamps | `created_at` on most tables via `TimestampMixin`, naive UTC from `utcnow()` |
| Primary keys | Auto-incrementing `INTEGER` |
| Foreign keys | Declared with explicit `ondelete` behaviour |
| Enum storage | `VARCHAR` columns with Python enums (`native_enum=False`); validation happens in Python |
| Constraint naming | MetaData naming convention (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`) so SQLite errors are readable |
| SQLite pragmas | `foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000` on every connection |
| Money rounding | `Decimal` quantised to 2 places with `ROUND_HALF_UP` in `core/money.py` |
| Case handling | Emails and SKUs are normalised to lower case / upper case in services |

---

## 3. Entity Relationship Diagram

```mermaid
erDiagram
    SHOPS ||--o{ USERS : "employs"
    SHOPS ||--o{ CATEGORIES : "groups"
    SHOPS ||--o{ PRODUCTS : "owns"
    SHOPS ||--o{ CUSTOMERS : "serves"
    SHOPS ||--o{ ORDERS : "records"
    SHOPS ||--o{ LEDGER_ENTRIES : "keeps"
    SHOPS ||--o{ STOCK_MOVEMENTS : "tracks"
    SHOPS ||--o{ APPROVALS : "gates"
    SHOPS ||--o{ AUDIT_LOGS : "audits"

    CATEGORIES ||--o{ PRODUCTS : "classifies"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "sold as"
    PRODUCTS ||--o{ STOCK_MOVEMENTS : "moves"
    ORDERS ||--o{ LEDGER_ENTRIES : "posts"
    CUSTOMERS ||--o{ LEDGER_ENTRIES : "owes"

    USERS ||--o{ CONVERSATIONS : "starts"
    SHOPS ||--o{ CONVERSATIONS : "scopes"
    CONVERSATIONS ||--o{ MESSAGES : "contains"
    CONVERSATIONS ||--o{ AGENT_RUNS : "executes"
    AGENT_RUNS ||--o{ AGENT_EVENTS : "emits"
    AGENT_RUNS ||--o{ APPROVALS : "requests"
```

Relationships that are not drawn, to keep the diagram readable:

- `users.shop_id → shops.id` (`SET NULL`), and `shops.owner_id` is an indexed integer without a database foreign key.
- `orders.customer_id → customers.id` (`SET NULL`), so an order survives customer deletion in principle.
- `order_items.product_id → products.id` (`RESTRICT`), so a product with sales history cannot be deleted.
- `ledger_entries.customer_id → customers.id` (`RESTRICT`), so credit history cannot be orphaned.
- Many `created_by`, `approved_by` and `decision_by` columns point at `users.id` with `SET NULL`.

---

## 4. Table Reference

### 4.1 `shops`

One row per shop. Created during owner registration.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | Primary key |
| `shop_name` | VARCHAR(160) | No | — | Display name |
| `currency` | VARCHAR(8) | No | `PKR` | ISO-style code used in money formatting |
| `owner_id` | INTEGER | Yes | — | Indexed, **no** database foreign key (circular reference) |
| `timezone` | VARCHAR(64) | No | `Asia/Karachi` | Stored for future use; no conversion is applied |
| `created_at` | DATETIME | No | now | |

### 4.2 `users`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | Primary key |
| `shop_id` | INTEGER | Yes | — | FK `shops.id`, `ON DELETE SET NULL`, indexed |
| `name` | VARCHAR(120) | No | — | Display name |
| `email` | VARCHAR(255) | No | — | Unique, indexed, stored lower case |
| `password_hash` | VARCHAR(255) | No | — | bcrypt hash, cost 12 |
| `role` | VARCHAR(16) | No | `STAFF` | `OWNER` or `STAFF` |
| `is_active` | BOOLEAN | No | `true` | Inactive users cannot authenticate or use tools |
| `created_at` | DATETIME | No | now | |

Rules: an email is globally unique, not per shop. A user belongs to exactly one shop. A user without a shop cannot use the API.

### 4.3 `categories`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `name` | VARCHAR(80) | No | — | Uniqueness enforced in the service, case-insensitive |
| `description` | VARCHAR(255) | Yes | — | |
| `created_at` | DATETIME | No | now | |

### 4.4 `products`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `category_id` | INTEGER | Yes | — | FK `categories.id`, `SET NULL`, indexed |
| `sku` | VARCHAR(40) | No | — | Upper-cased; unique per shop |
| `name` | VARCHAR(160) | No | — | |
| `description` | VARCHAR(500) | Yes | — | |
| `price` | NUMERIC(12,2) | No | — | Selling price |
| `cost_price` | NUMERIC(12,2) | No | `0.00` | Used for inventory valuation |
| `stock_quantity` | INTEGER | No | `0` | Current on-hand quantity |
| `reorder_level` | INTEGER | No | `0` | Low-stock threshold |
| `unit` | VARCHAR(16) | No | `pcs` | kg, pcs, pack, litre, … |
| `is_active` | BOOLEAN | No | `true` | Archive flag |
| `version` | INTEGER | No | `0` | Optimistic counter, incremented on every stock write |
| `created_at` | DATETIME | No | now | |

Table constraints:

| Name | Definition |
| --- | --- |
| `uq_products_shop_sku` | `UNIQUE (shop_id, sku)` |
| `price_non_negative` | `price >= 0` |
| `cost_non_negative` | `cost_price >= 0` |
| `stock_non_negative` | `stock_quantity >= 0` |
| `reorder_non_negative` | `reorder_level >= 0` |

Computed properties (not columns): `is_low_stock` (`stock_quantity <= reorder_level`) and `stock_status` (`OUT_OF_STOCK` when zero or below, `LOW_STOCK`, else `IN_STOCK`).

### 4.5 `customers`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `name` | VARCHAR(120) | No | — | |
| `phone` | VARCHAR(32) | No | — | Unique per shop |
| `address` | VARCHAR(255) | Yes | — | |
| `notes` | VARCHAR(500) | Yes | — | |
| `created_at` | DATETIME | No | now | |

Constraint: `uq_customers_shop_phone` — `UNIQUE (shop_id, phone)`.

### 4.6 `orders`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `customer_id` | INTEGER | Yes | — | FK `customers.id`, `SET NULL`, indexed |
| `order_number` | VARCHAR(32) | No | — | `ORD-00001`, unique per shop |
| `subtotal` | NUMERIC(12,2) | No | — | Sum of line totals |
| `discount` | NUMERIC(12,2) | No | `0.00` | Applied to the subtotal |
| `total` | NUMERIC(12,2) | No | — | `subtotal - discount` |
| `status` | VARCHAR(24) | No | `DRAFT` | Indexed |
| `payment_type` | VARCHAR(12) | No | `CASH` | `CASH` or `CREDIT` |
| `idempotency_key` | VARCHAR(80) | Yes | — | Unique per shop |
| `notes` | TEXT | Yes | — | |
| `created_by` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `approved_by` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `approved_at` | DATETIME | Yes | — | |
| `completed_at` | DATETIME | Yes | — | Drives daily sales figures |
| `cancelled_at` | DATETIME | Yes | — | |
| `reversed_at` | DATETIME | Yes | — | Set when a completed order is cancelled |
| `updated_at` | DATETIME | No | now | Updated on every change |
| `created_at` | DATETIME | No | now | |

Table constraints and indexes:

| Name | Definition |
| --- | --- |
| `uq_orders_shop_order_number` | `UNIQUE (shop_id, order_number)` |
| `uq_orders_shop_idempotency` | `UNIQUE (shop_id, idempotency_key)` |
| `subtotal_non_negative` | `subtotal >= 0` |
| `discount_non_negative` | `discount >= 0` |
| `total_non_negative` | `total >= 0` |
| `ix_orders_shop_status` | `(shop_id, status)` |

### 4.7 `order_items`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `order_id` | INTEGER | No | — | FK `orders.id`, `CASCADE`, indexed |
| `product_id` | INTEGER | No | — | FK `products.id`, `RESTRICT` |
| `product_name` | VARCHAR(160) | No | — | Snapshot of the name at sale time |
| `quantity` | INTEGER | No | — | Must be positive |
| `unit_price` | NUMERIC(12,2) | No | — | Snapshot of the price at sale time |
| `line_total` | NUMERIC(12,2) | No | — | `unit_price × quantity` |

Constraints: `quantity_positive` (`quantity > 0`), `unit_price_non_negative`, `line_total_non_negative`.

Items have no `created_at`; the parent order carries time.

### 4.8 `ledger_entries`

Append-only customer credit ledger. This is the most important table for business correctness.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `customer_id` | INTEGER | No | — | FK `customers.id`, `RESTRICT`, indexed |
| `order_id` | INTEGER | Yes | — | FK `orders.id`, `SET NULL`, indexed |
| `entry_type` | VARCHAR(8) | No | — | `DEBIT` or `CREDIT` |
| `source` | VARCHAR(16) | No | `ADJUSTMENT` | `SALE`, `PAYMENT`, `ADJUSTMENT`, `REVERSAL`, `OPENING` |
| `amount` | NUMERIC(12,2) | No | — | Always positive |
| `description` | VARCHAR(255) | No | — | Human-readable reason |
| `reference` | VARCHAR(80) | Yes | — | Order number or payment reference |
| `idempotency_key` | VARCHAR(80) | Yes | — | Unique per shop |
| `created_by` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `approved_by` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `created_at` | DATETIME | No | now | |

Constraints and indexes:

| Name | Definition |
| --- | --- |
| `amount_positive` | `amount > 0` |
| `uq_ledger_shop_idempotency` | `UNIQUE (shop_id, idempotency_key)` |
| `ix_ledger_shop_customer` | `(shop_id, customer_id)` |

Note: `amount` is always positive; the direction comes from `entry_type`. Storing signed amounts would make each query depend on a second interpretation step.

### 4.9 `stock_movements`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `product_id` | INTEGER | No | — | FK `products.id`, `RESTRICT`, indexed |
| `movement_type` | VARCHAR(16) | No | — | `IN`, `OUT`, `ADJUSTMENT` |
| `quantity` | INTEGER | No | — | Signed: `+5` in, `-2` sold |
| `reference_type` | VARCHAR(32) | No | `MANUAL` | `ORDER`, `ORDER_REVERSAL`, `ADJUSTMENT` |
| `reference_id` | INTEGER | Yes | — | Order id when applicable |
| `note` | VARCHAR(255) | Yes | — | Reason or order number |
| `created_by` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `created_at` | DATETIME | No | now | |

Constraints: `quantity_not_zero` (`quantity <> 0`), index `ix_stock_shop_product` on `(shop_id, product_id)`.

### 4.10 `approvals`

Human-in-the-loop record for actions proposed by the AI assistant.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `user_id` | INTEGER | No | — | Requester, FK `users.id`, `CASCADE`, indexed |
| `agent_run_id` | INTEGER | Yes | — | FK `agent_runs.id`, `SET NULL`, indexed |
| `action_type` | VARCHAR(64) | No | — | `KHATA_PAYMENT`, `ORDER_COMPLETE`, `ORDER_CANCEL` |
| `payload_json` | TEXT | No | `{}` | Action data, display block and fingerprint |
| `status` | VARCHAR(12) | No | `PENDING` | `PENDING`, `APPROVED`, `REJECTED` |
| `decision_by` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `decision_at` | DATETIME | Yes | — | |
| `result_summary` | TEXT | Yes | — | `EXECUTING`, `EXECUTED`, `STALE`, `FAILED: <code>` |
| `created_at` | DATETIME | No | now | |

Index: `ix_approvals_shop_status` on `(shop_id, status)`.

`payload_json` is a JSON string with this shape:

```json
{
  "action": "KHATA_PAYMENT",
  "summary": "Record a payment of PKR 500.00 for Usman Tariq",
  "customer_id": 4,
  "customer_name": "Usman Tariq",
  "amount": "500.00",
  "currency": "PKR",
  "fingerprint": { "balance": "7535.00", "total_debit": "8035.00", "total_credit": "500.00" },
  "display": {
    "title": "Record Khata payment",
    "customer": "Usman Tariq",
    "amount": "500.00",
    "balance_before": "7535.00",
    "balance_after": "7035.00"
  }
}
```

SQLite has no native JSON type; the column is text and the API parses it into an object for the client.

### 4.11 `audit_logs`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `shop_id` | INTEGER | Yes | — | FK `shops.id`, `CASCADE`, indexed |
| `user_id` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `action` | VARCHAR(64) | No | — | `ORDER_CREATE`, `ORDER_APPROVE`, `KHATA_PAYMENT`, `STOCK_ADJUST`, … |
| `entity_type` | VARCHAR(64) | No | — | `order`, `customer`, `product`, `category` |
| `entity_id` | VARCHAR(64) | Yes | — | Stored as text to allow any id |
| `before_json` | TEXT | Yes | — | Serialised previous values |
| `after_json` | TEXT | Yes | — | Serialised new values |
| `created_at` | DATETIME | No | now | |

Index: `ix_audit_shop_created` on `(shop_id, created_at)`.

Audit rows are written inside the same transaction as the change, so an audit row can never describe a rolled-back write.

### 4.12 `schema_version`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `version` | INTEGER | No | — | Primary key |
| `applied_at` | DATETIME | No | now | |

Current value: `2`.

### 4.13 `conversations`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `user_id` | INTEGER | No | — | FK `users.id`, `CASCADE`, indexed |
| `shop_id` | INTEGER | No | — | FK `shops.id`, `CASCADE`, indexed |
| `thread_id` | VARCHAR(64) | No | — | LangGraph thread, unique, `conv-<uuid hex>` |
| `title` | VARCHAR(160) | No | `New conversation` | Replaced by the first message excerpt |
| `updated_at` | DATETIME | No | now | Bumped on change |
| `created_at` | DATETIME | No | now | |

Index: `ix_conversations_user` on `(user_id, created_at)`.

Conversations are per user, not per shop. A second user in the same shop cannot see them.

### 4.14 `messages`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `conversation_id` | INTEGER | No | — | FK `conversations.id`, `CASCADE`, indexed |
| `sender` | VARCHAR(12) | No | — | `USER`, `ASSISTANT`, `SYSTEM` |
| `content` | TEXT | No | — | Message text |
| `metadata_json` | TEXT | Yes | — | Allow-listed `run_id` and `approval_id` only |
| `created_at` | DATETIME | No | now | |

There is no `created_at` mixin here; the column is declared directly.

### 4.15 `agent_runs`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | |
| `conversation_id` | INTEGER | No | — | FK `conversations.id`, `CASCADE`, indexed |
| `user_id` | INTEGER | Yes | — | FK `users.id`, `SET NULL` |
| `detected_intent` | VARCHAR(48) | Yes | — | `ORDER`, `KHATA`, `REPORT`, … |
| `selected_agent` | VARCHAR(48) | Yes | — | Comma-joined agent names |
| `provider` | VARCHAR(24) | Yes | — | `mock`, `groq`, `gemini` |
| `status` | VARCHAR(24) | No | `RUNNING` | `RUNNING`, `WAITING_APPROVAL`, `COMPLETED`, `FAILED`, `CANCELLED` |
| `final_response` | TEXT | Yes | — | Text shown to the user |
| `error` | TEXT | Yes | — | Internal code; sanitised before exposure |
| `started_at` | DATETIME | No | now | |
| `completed_at` | DATETIME | Yes | — | |
| `idempotency_key` | VARCHAR(80) | Yes | — | Client-supplied per turn |

Constraint: `uq_agent_runs_conversation_idempotency` — `UNIQUE (conversation_id, idempotency_key)`.

The unique constraint is created as an explicit index in migration v2, because the column was added to an existing table.

### 4.16 `agent_events`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | No | auto | Also the SSE event id |
| `agent_run_id` | INTEGER | No | — | FK `agent_runs.id`, `CASCADE`, indexed |
| `agent_name` | VARCHAR(48) | No | — | `runtime`, `supervisor`, `order`, `khata`, `inventory`, `approval`, … |
| `event_type` | VARCHAR(48) | No | — | `TURN_STARTED`, `LLM_DECISION`, `TOOL_CALL`, `TOOL_RESULT`, `TOOL_ERROR`, `APPROVAL_EXECUTED`, … |
| `tool_name` | VARCHAR(64) | Yes | — | Set for tool events |
| `status` | VARCHAR(24) | No | `OK` | `OK`, `ERROR`, `REJECTED` |
| `summary` | TEXT | Yes | — | Truncated, content-free description |
| `created_at` | DATETIME | No | now | |

Events never store prompts, API keys, customer content or chain-of-thought.

---

## 5. Enumerated Values

| Enum | Values | Used by |
| --- | --- | --- |
| `UserRole` | `OWNER`, `STAFF` | `users.role` |
| `OrderStatus` | `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `COMPLETED`, `CANCELLED` | `orders.status` |
| `PaymentType` | `CASH`, `CREDIT` | `orders.payment_type` |
| `LedgerEntryType` | `DEBIT`, `CREDIT` | `ledger_entries.entry_type` |
| `LedgerSource` | `SALE`, `PAYMENT`, `ADJUSTMENT`, `REVERSAL`, `OPENING` | `ledger_entries.source` |
| `StockMovementType` | `IN`, `OUT`, `ADJUSTMENT` | `stock_movements.movement_type` |
| `ApprovalStatus` | `PENDING`, `APPROVED`, `REJECTED` | `approvals.status` |
| `AgentRunStatus` | `RUNNING`, `WAITING_APPROVAL`, `COMPLETED`, `FAILED`, `CANCELLED` | `agent_runs.status` |
| `SenderType` | `USER`, `ASSISTANT`, `SYSTEM` | `messages.sender` |

`LedgerSource.OPENING` is defined for opening balances but is not written by any current service. Adjustments currently use `ADJUSTMENT`.

---

## 6. Indexes and Constraints

### 6.1 Unique constraints

| Table | Columns | Purpose |
| --- | --- | --- |
| `users` | `email` | One account per email |
| `products` | `shop_id, sku` | SKU unique inside a shop |
| `customers` | `shop_id, phone` | One customer per phone inside a shop |
| `orders` | `shop_id, order_number` | Readable order references |
| `orders` | `shop_id, idempotency_key` | Duplicate order creation protection |
| `ledger_entries` | `shop_id, idempotency_key` | Duplicate payment protection |
| `conversations` | `thread_id` | One graph thread per conversation |
| `agent_runs` | `conversation_id, idempotency_key` | Duplicate chat submission protection |

### 6.2 Check constraints

| Table | Rule |
| --- | --- |
| `products` | price, cost price, stock and reorder level are non-negative |
| `order_items` | quantity positive; unit price and line total non-negative |
| `ledger_entries` | amount positive |
| `stock_movements` | quantity not zero |
| `orders` | subtotal, discount and total non-negative |

### 6.3 Index summary

| Index | Columns |
| --- | --- |
| `ix_users_shop_id` | `users.shop_id` |
| `ix_users_email` | `users.email` (unique) |
| `ix_categories_shop_id` | `categories.shop_id` |
| `ix_products_shop_id` | `products.shop_id` |
| `ix_products_category_id` | `products.category_id` |
| `ix_customers_shop_id` | `customers.shop_id` |
| `ix_orders_shop_id` | `orders.shop_id` |
| `ix_orders_status` | `orders.status` |
| `ix_orders_shop_status` | `orders.shop_id`, `orders.status` |
| `ix_orders_customer_id` | `orders.customer_id` |
| `ix_order_items_order_id` | `order_items.order_id` |
| `ix_ledger_shop_customer` | `ledger_entries.shop_id`, `ledger_entries.customer_id` |
| `ix_ledger_shop_id` | `ledger_entries.shop_id` |
| `ix_ledger_customer_id` | `ledger_entries.customer_id` |
| `ix_ledger_order_id` | `ledger_entries.order_id` |
| `ix_stock_shop_product` | `stock_movements.shop_id`, `stock_movements.product_id` |
| `ix_approvals_shop_status` | `approvals.shop_id`, `approvals.status` |
| `ix_approvals_shop_id` | `approvals.shop_id` |
| `ix_approvals_user_id` | `approvals.user_id` |
| `ix_approvals_agent_run_id` | `approvals.agent_run_id` |
| `ix_audit_shop_created` | `audit_logs.shop_id`, `audit_logs.created_at` |
| `ix_conversations_user` | `conversations.user_id`, `conversations.created_at` |
| `ix_agent_runs_conversation_id` | `agent_runs.conversation_id` |
| `ix_agent_events_agent_run_id` | `agent_events.agent_run_id` |

Index names follow the metadata naming convention and may appear with a table prefix in the live database.

---

## 7. Business Rules Enforced in Data

| Rule | Where it lives | How it is protected |
| --- | --- | --- |
| Money is never a float | `core/money.py` | `Decimal` quantised to 2 places; `NUMERIC(12,2)` columns |
| Balances are derived, never stored | `services/khata.py` | `sum(DEBIT) - sum(CREDIT)` per customer |
| The ledger is append-only | Service design | No update or delete path exists for `ledger_entries` |
| Corrections are new rows | `cancel_order`, `create_adjustment` | `REVERSAL` credit or `ADJUSTMENT` entry |
| Stock cannot go negative | `services/orders.py`, `services/inventory.py` | Conditional `UPDATE ... WHERE stock_quantity >= quantity` |
| Stock changes exactly once per order | `complete_order` | Status guard plus single transaction |
| Every stock change has a movement | `complete_order`, `cancel_order`, `adjust_stock` | Movement row added in the same transaction |
| Credit sale is posted once | `complete_order` | Existence check on `(order_id, source=SALE)` |
| Order numbers are sequential per shop | `_next_order_number` | Count plus collision loop; unique constraint as backstop |
| Duplicate orders are prevented | `create_order` | `idempotency_key` lookup then unique constraint |
| Duplicate payments are prevented | `record_payment` | `idempotency_key` lookup then unique constraint; approval runs use `approval:<id>` |
| Approval executes once | `approvals.claim_execution` | Conditional update from `APPROVED` with `result_summary IS NULL` |
| Approval is bound to reviewed state | `agents/proposals.py` | Fingerprint recomputed before execution; mismatch marks `STALE` |
| Requester and approver are distinct roles in effect | `approvals.decide`, `ensure_decider` | Only owners decide; the approving owner is the executing actor |
| Sensitive writes are audited | `services/audit.py` | Audit row added in the same transaction |

### 7.1 Worked example: credit sale reversal

1. Order `ORD-00007` is completed with payment type `CREDIT` for PKR 1,200.00.
   - `ledger_entries`: `DEBIT / SALE / 1200.00`.
   - Customer balance: +1,200.00.
2. The owner cancels the completed order.
   - `ledger_entries`: `CREDIT / REVERSAL / 1200.00`.
   - Customer balance: 0.00.
   - `stock_movements`: one `IN` row per line with `reference_type = ORDER_REVERSAL`.
   - The order keeps status `CANCELLED` with `reversed_at` set.

No ledger row was updated or deleted. Both entries remain visible in the statement.

---

## 8. Derived Values and Aggregates

These values are computed on read and have no stored column.

| Value | Definition |
| --- | --- |
| Customer balance | `SUM(CASE WHEN entry_type = 'DEBIT' THEN amount ELSE -amount END)` per customer |
| Outstanding credit (shop) | The same expression without a customer filter |
| Payments today | Sum of `amount` where `source = 'PAYMENT'` and `created_at` is today |
| Today's sales | Sum of `orders.total` where `status = 'COMPLETED'` and `completed_at` is today |
| Average order value | Today's sales divided by completed orders, zero when there are none |
| New credit issued | Sum of ledger entries with `source = 'SALE'` and `entry_type = 'DEBIT'` today |
| Low-stock count | Active products where `0 < stock_quantity <= reorder_level` |
| Out-of-stock count | Active products where `stock_quantity <= 0` |
| Suggested reorder | `max(reorder_level × 2, reorder_level + 5) − stock_quantity`, floored at 0 |
| Inventory value | `SUM(stock_quantity × cost_price)` for active products |
| Top products | Sum of `order_items.line_total` grouped by product for completed orders |

Day boundaries use `datetime.combine(day, time.min)` to `+1 day` on naive UTC timestamps.

---

## 9. Schema Creation and Migration

`init_schema(engine)` runs at API startup:

1. `Base.metadata.create_all(bind)` creates any missing tables and indexes.
2. `_migrate_v2(bind)` adds `agent_runs.idempotency_key` when missing and creates the unique index `uq_agent_runs_conversation_idempotency`.
3. A `schema_version` row is inserted for version `2` when absent.

```mermaid
flowchart TD
    A[FastAPI lifespan starts] --> B[init_schema]
    B --> C[create_all: missing tables and indexes]
    C --> D{agent_runs.idempotency_key exists?}
    D -- No --> E[ALTER TABLE add column]
    D -- Yes --> F[Skip]
    E --> G[Create unique index if missing]
    F --> G
    G --> H[Insert schema_version 2 if absent]
    H --> I[AgentContainer starts<br/>checkpoints opened, recovery runs]
```

Notes:

- There is no Alembic migration chain. Each schema change is an idempotent step guarded by a check.
- Adding a column to SQLite is supported; changing or dropping a column would require a table rebuild, which the current code does not do.
- The database file and the checkpoint file are created on first run if missing.

---

## 10. Seed Data

`backend/scripts/seed_demo.py` creates a clearly fictional demo data set:

| Entity | Count |
| --- | --- |
| Shop | 1 |
| Products | 24 |
| Customers | 8 |
| Orders | 10 across the last week |

Demo accounts:

| Role | Email | Password |
| --- | --- | --- |
| Owner | `owner@aveniqstore.com` | `Owner123!` |
| Staff | `staff@aveniqstore.com` | `Staff123!` |

Use `--reset` to rebuild the demo data. Seed data is synthetic and safe to delete.

---

## 11. Known Limitations

| Area | Limitation |
| --- | --- |
| Engine | SQLite only; one writer, no replication, no automated backup |
| Migrations | No versioned migration framework; changes rely on guarded steps |
| Ledger | No soft delete, no row versioning, and no reversal chain beyond one reversal per sale |
| Credit limits | No per-customer limit column |
| Suppliers | No supplier, purchase order or goods-received tables |
| Product history | Price and cost changes are audited but no price-history table exists |
| Order items | The product name and price are snapshots; later product edits do not change past orders |
| Time zones | Stored as naive UTC; `shops.timezone` is not applied |
| Attachments | No table for receipts, invoices or images |
| Audit retention | No archival or retention policy |
| Full-text search | Search uses `LIKE` on name, SKU and phone, not an index-backed search engine |
| Cancellation of agent runs | `CANCELLED` is a defined run status but no endpoint cancels a run |
