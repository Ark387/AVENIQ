"""Order, Khata and Inventory specialists.

Each node runs a fixed, deterministic tool plan. The LLM only classifies and
extracts; every figure and id comes from a tool backed by Phase 1 services.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.agents import formatters, proposals
from app.agents.context import AgentDeps
from app.agents.nodes.base import clarify, decide, failure, result, tool_ctx
from app.agents.prompts import INVENTORY_PROMPT, KHATA_PROMPT, ORDER_PROMPT, PAYMENT_PROMPT
from app.agents.resolvers import describe_candidates, match_unique
from app.agents.schemas import InventoryPlan, KhataPlan, OrderPlan, PaymentPlan
from app.agents.state import AgentState
from app.core.errors import DomainError
from app.models import User
from app.tools.registry import invoke


def _currency(deps: AgentDeps) -> str:
    return deps.settings.default_currency


def _load_user(db: Session, state: AgentState) -> User:
    user = db.get(User, int(state["user_id"]))
    if user is None:  # pragma: no cover - registry re-verifies first
        raise RuntimeError("Session user is missing")
    return user


# Our own reply text names the customer; reuse it when the owner says "uska".
_HISTORY_NAME_PATTERNS = (
    re.compile(r"^(?P<name>[^\n]+?) has an outstanding Khata balance", re.IGNORECASE),
    re.compile(r"^Khata statement for (?P<name>[^\n]+?) [—\-]", re.IGNORECASE),
    re.compile(r"^Payment of .+? recorded for (?P<name>[^\n]+?)\.", re.IGNORECASE),
)
_PRONOUNS = (
    "uska",
    "uski",
    "uske",
    "unka",
    "unki",
    "inka",
    "wohi",
    "same",
    "his",
    "her",
    "that customer",
    "previous customer",
)


def _wants_earlier_customer(text: str | None) -> bool:
    lowered = (text or "").lower()
    if any(word in lowered for word in _PRONOUNS):
        return True
    # "us ka hisaab dikhao" and other short follow-ups name no customer.
    return len(lowered.split()) <= 6


def _candidate_queries(query: str) -> list[str]:
    """Short search phrases from a full sentence, longest first."""
    cleaned = re.sub(r"[^\w\s]", " ", query).strip()
    words = [word for word in cleaned.split() if word]
    candidates: list[str] = []
    for length in range(min(3, len(words)), 0, -1):
        for start in range(0, len(words) - length + 1):
            candidate = " ".join(words[start : start + length])
            if candidate.lower() != query.strip().lower():
                candidates.append(candidate)
    return candidates


def _customer_in_history(state: AgentState) -> str | None:
    for row in reversed(state.get("history") or []):
        if row.get("role") != "assistant":
            continue
        text = str(row.get("content") or "")
        for pattern in _HISTORY_NAME_PATTERNS:
            match = pattern.search(text)
            if match:
                return match.group("name").strip()
    return None


def _resolve_customer(ctx, query: str, agent_name: str) -> tuple[dict[str, Any] | None, str | None]:
    outcome = invoke(ctx, "search_customers", {"query": query}, agent_name=agent_name)
    if not outcome.ok:
        return None, outcome.error_message or "Customer lookup failed."
    rows = outcome.data.get("customers", [])
    match = match_unique(rows, query)
    if match is not None:
        return match, None
    # The planner sometimes returns the whole sentence. Search its short parts.
    for candidate in _candidate_queries(query):
        retry = invoke(ctx, "search_customers", {"query": candidate}, agent_name=agent_name)
        if not retry.ok:
            continue
        rows = retry.data.get("customers", [])
        match = match_unique(rows, candidate)
        if match is not None:
            return match, None
    if rows:
        return None, describe_candidates(rows, "customer")
    return None, f"I could not find a customer called {query}. Add the customer first or check the spelling."


def _resolve_product(ctx, query: str, agent_name: str) -> tuple[dict[str, Any] | None, str | None]:
    outcome = invoke(ctx, "search_products", {"query": query}, agent_name=agent_name)
    if not outcome.ok:
        return None, outcome.error_message or "Product lookup failed."
    rows = outcome.data.get("products", [])
    match = match_unique(rows, query, keys=("name", "sku"))
    if match is not None:
        return match, None
    for candidate in _candidate_queries(query):
        retry = invoke(ctx, "search_products", {"query": candidate}, agent_name=agent_name)
        if not retry.ok:
            continue
        rows = retry.data.get("products", [])
        match = match_unique(rows, candidate, keys=("name", "sku"))
        if match is not None:
            return match, None
    if rows:
        return None, describe_candidates(rows, "product")
    return None, f"I could not find a product matching {query}."


# --------------------------------------------------------------------- orders
def order_agent(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        try:
            plan, provider = decide(
                deps, OrderPlan, ORDER_PROMPT, state, agent_name="order", with_history=True
            )
        except Exception:  # noqa: BLE001
            return failure("The order planner is unavailable right now. No order was created.", agent="order")
        assert isinstance(plan, OrderPlan)
        ctx = tool_ctx(deps, state)
        if plan.action in ("COMPLETE", "CANCEL"):
            return _order_transition(deps, state, ctx, plan, provider)
        return _order_draft(deps, state, ctx, plan, provider)

    return node


def _order_draft(deps, state, ctx, plan: OrderPlan, provider: str) -> dict[str, Any]:
    if plan.needs_clarification:
        return clarify(plan.clarification or "Which products should the order contain?", agent="order", provider=provider)
    if not plan.items:
        return clarify("Which products and quantities should the order contain?", agent="order", provider=provider)

    customer_id = None
    customer_name = "Walk-in customer"
    if plan.customer_query:
        customer, problem = _resolve_customer(ctx, plan.customer_query, "order")
        if customer is None:
            return clarify(problem or "Which customer is this order for?", agent="order", provider=provider)
        customer_id = int(customer["customer_id"])
        customer_name = str(customer["name"])
    elif plan.payment_type == "CREDIT":
        return clarify("Credit orders need a customer. Who is this order for?", agent="order", provider=provider)

    items: list[dict[str, int]] = []
    warnings: list[str] = []
    for item in plan.items:
        product, problem = _resolve_product(ctx, item.product_query, "order")
        if product is None:
            return clarify(problem or "Which product did you mean?", agent="order", provider=provider)
        items.append({"product_id": int(product["product_id"]), "quantity": item.quantity})
        stock = invoke(
            ctx,
            "check_stock",
            {"product_id": int(product["product_id"]), "quantity": item.quantity},
            agent_name="order",
        )
        if stock.ok and not stock.data.get("available", True):
            warnings.append(
                f"{stock.data['name']} has {stock.data['stock_quantity']} in stock and "
                f"{item.quantity} were requested."
            )

    draft = invoke(
        ctx,
        "create_order_draft",
        {
            "customer_id": customer_id,
            "items": items,
            "payment_type": plan.payment_type,
            "discount": str(plan.discount or Decimal("0")),
            "idempotency_key": f"run:{state['agent_run_id']}:order",
        },
        agent_name="order",
    )
    if not draft.ok:
        return clarify(
            draft.error_message or "The order could not be created.",
            agent="order",
            provider=provider,
        )

    data = draft.data
    text = formatters.order_draft_text(data, customer_name, warnings, _currency(deps))
    return {
        "selected_agents": ["order"],
        "llm_provider": provider,
        "final_response": text,
        "clarification": None,
        "execution_status": "NONE",
        "specialist_results": [result("order", data, draft.summary)],
    }


def _order_transition(deps, state, ctx, plan: OrderPlan, provider: str) -> dict[str, Any]:
    if not plan.order_reference:
        return clarify(
            f"Which order should I {plan.action.lower()}? Please share the order number (ORD-xxxxx).",
            agent="order",
            provider=provider,
        )
    found = invoke(ctx, "find_order", {"reference": plan.order_reference}, agent_name="order")
    if not found.ok:
        return clarify(
            f"I could not find order {plan.order_reference} in this shop.",
            agent="order",
            provider=provider,
        )
    order_data = found.data
    currency = _currency(deps)

    if plan.action == "COMPLETE" and order_data["status"] != "APPROVED":
        return clarify(
            f"Order {order_data['order_number']} is {order_data['status']}, so it cannot be completed. "
            "Only approved orders can be completed.",
            agent="order",
            provider=provider,
        )

    try:
        with deps.session_factory() as db:
            user = _load_user(db, state)
            from app.services import orders as order_service

            order = order_service.get_order(
                db, shop_id=state["shop_id"], order_id=int(order_data["order_id"])
            )
            if plan.action == "COMPLETE":
                prepared = proposals.prepare_order_completion(
                    db, user=user, agent_run_id=int(state["agent_run_id"]), order=order, currency=currency
                )
            else:
                prepared = proposals.prepare_order_cancellation(
                    db, user=user, agent_run_id=int(state["agent_run_id"]), order=order, currency=currency
                )
    except DomainError as exc:
        return clarify(exc.message, agent="order", provider=provider)

    return {
        "selected_agents": ["order"],
        "llm_provider": provider,
        "final_response": prepared.response,
        "clarification": None,
        "pending_action": {
            "action_type": prepared.action_type,
            "summary": prepared.summary,
            "display": prepared.display,
        },
        "approval_id": prepared.approval_id,
        "execution_status": "AWAITING_APPROVAL",
    }


# ---------------------------------------------------------------------- khata
def khata_agent(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        intent = state.get("detected_intent", "KHATA")
        try:
            if intent == "PAYMENT":
                plan, provider = decide(
                    deps, PaymentPlan, PAYMENT_PROMPT, state, agent_name="khata", with_history=True
                )
            else:
                plan, provider = decide(
                    deps, KhataPlan, KHATA_PROMPT, state, agent_name="khata", with_history=True
                )
        except Exception:  # noqa: BLE001
            return failure("The credit assistant is unavailable right now. No ledger entry was written.", agent="khata")

        ctx = tool_ctx(deps, state)
        if isinstance(plan, PaymentPlan):
            return _payment(deps, state, ctx, plan, provider)
        assert isinstance(plan, KhataPlan)
        return _khata_read(deps, state, ctx, plan, provider)

    return node


def _khata_read(deps, state, ctx, plan: KhataPlan, provider: str) -> dict[str, Any]:
    currency = _currency(deps)
    if plan.action == "SUMMARY":
        outcome = invoke(ctx, "get_khata_summary", {}, agent_name="khata")
        if not outcome.ok:
            return clarify(outcome.error_message or "The credit summary is unavailable.", agent="khata", provider=provider)
        text = formatters.khata_summary_text(outcome.data, currency)
        return {
            "selected_agents": ["khata"],
            "llm_provider": provider,
            "final_response": text,
            "execution_status": "NONE",
            "specialist_results": [result("khata", outcome.data, outcome.summary)],
        }

    query = plan.customer_query
    earlier = _customer_in_history(state)
    if earlier and (plan.needs_clarification or not query or _wants_earlier_customer(query)):
        query = earlier
    if not query:
        return clarify("Which customer's Khata should I look at?", agent="khata", provider=provider)

    customer, problem = _resolve_customer(ctx, query, "khata")
    if customer is None and earlier and earlier != query and _wants_earlier_customer(query):
        customer, problem = _resolve_customer(ctx, earlier, "khata")
    if customer is None:
        return clarify(problem or "Which customer did you mean?", agent="khata", provider=provider)
    customer_id = int(customer["customer_id"])

    if plan.action == "STATEMENT":
        outcome = invoke(
            ctx, "get_customer_transactions", {"customer_id": customer_id}, agent_name="khata"
        )
        if not outcome.ok:
            return clarify(outcome.error_message or "The statement is unavailable.", agent="khata", provider=provider)
        balance = invoke(ctx, "get_customer_balance", {"customer_id": customer_id}, agent_name="khata")
        text = formatters.statement_text(
            str(outcome.data["customer_name"]),
            str(balance.data.get("balance", "0")) if balance.ok else "0",
            outcome.data.get("transactions", []),
            currency,
        )
    else:
        outcome = invoke(ctx, "get_customer_balance", {"customer_id": customer_id}, agent_name="khata")
        if not outcome.ok:
            return clarify(outcome.error_message or "The balance is unavailable.", agent="khata", provider=provider)
        text = formatters.balance_text(str(outcome.data["customer_name"]), str(outcome.data["balance"]), currency)

    return {
        "selected_agents": ["khata"],
        "llm_provider": provider,
        "final_response": text,
        "execution_status": "NONE",
        "specialist_results": [result("khata", outcome.data, outcome.summary)],
    }


def _payment(deps, state, ctx, plan: PaymentPlan, provider: str) -> dict[str, Any]:
    if plan.amount is None:
        return clarify(
            plan.clarification or "Please tell me the customer name and the payment amount.",
            agent="khata",
            provider=provider,
        )
    query = plan.customer_query
    earlier = _customer_in_history(state)
    if earlier and (not query or _wants_earlier_customer(query)):
        query = earlier
    if not query:
        return clarify(
            plan.clarification or "Please tell me the customer name and the payment amount.",
            agent="khata",
            provider=provider,
        )
    customer, problem = _resolve_customer(ctx, query, "khata")
    if customer is None:
        return clarify(problem or "Which customer made the payment?", agent="khata", provider=provider)

    currency = _currency(deps)
    try:
        with deps.session_factory() as db:
            user = _load_user(db, state)
            from app.services import customers as customer_service

            record = customer_service.get_customer(
                db, shop_id=state["shop_id"], customer_id=int(customer["customer_id"])
            )
            prepared = proposals.prepare_payment(
                db,
                user=user,
                agent_run_id=int(state["agent_run_id"]),
                customer=record,
                amount=Decimal(str(plan.amount)),
                reference=plan.reference,
                note=plan.note,
                currency=currency,
            )
    except DomainError as exc:
        return clarify(exc.message, agent="khata", provider=provider)

    return {
        "selected_agents": ["khata"],
        "llm_provider": provider,
        "final_response": prepared.response,
        "execution_status": "AWAITING_APPROVAL",
        "pending_action": {
            "action_type": prepared.action_type,
            "summary": prepared.summary,
            "display": prepared.display,
        },
        "approval_id": prepared.approval_id,
    }


# ------------------------------------------------------------------ inventory
def inventory_agent(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        try:
            plan, provider = decide(
                deps,
                InventoryPlan,
                INVENTORY_PROMPT,
                state,
                agent_name="inventory",
                with_history=True,
            )
        except Exception:  # noqa: BLE001
            return failure("The inventory assistant is unavailable right now.", agent="inventory")
        assert isinstance(plan, InventoryPlan)
        ctx = tool_ctx(deps, state)
        currency = _currency(deps)

        if plan.scope == "MOVEMENTS":
            product_id = None
            if plan.product_query:
                product, problem = _resolve_product(ctx, plan.product_query, "inventory")
                if product is None:
                    return clarify(problem or "Which product?", agent="inventory", provider=provider)
                product_id = int(product["product_id"])
            outcome = invoke(
                ctx,
                "get_stock_movements",
                {"product_id": product_id, "limit": 10},
                agent_name="inventory",
            )
            if not outcome.ok:
                return clarify(outcome.error_message or "Movements are unavailable.", agent="inventory", provider=provider)
            movements = outcome.data.get("movements", [])
            if not movements:
                text = "No stock movements have been recorded yet."
            else:
                lines = ["Recent stock movements:"]
                for row in movements[:8]:
                    lines.append(
                        f"- {row['created_at'][:10]} {row['product_name']}: {row['quantity']} "
                        f"({row['movement_type']} via {row['reference_type']})"
                    )
                text = "\n".join(lines)
            return _inventory_result(state, provider, text, outcome.data, outcome.summary)

        if plan.scope == "REORDER":
            if not plan.product_query:
                return clarify("Which product should I calculate a reorder quantity for?", agent="inventory", provider=provider)
            product, problem = _resolve_product(ctx, plan.product_query, "inventory")
            if product is None:
                return clarify(problem or "Which product?", agent="inventory", provider=provider)
            outcome = invoke(
                ctx,
                "calculate_reorder_quantity",
                {"product_id": int(product["product_id"])},
                agent_name="inventory",
            )
            if not outcome.ok:
                return clarify(outcome.error_message or "Reorder calculation failed.", agent="inventory", provider=provider)
            text = (
                f"{outcome.data['name']}: {outcome.data['stock_quantity']} in stock, reorder level "
                f"{outcome.data['reorder_level']}. Suggested reorder quantity: "
                f"{outcome.data['suggested_reorder_quantity']}."
            )
            return _inventory_result(state, provider, text, outcome.data, outcome.summary)

        low_only = plan.scope == "LOW_STOCK"
        outcome = invoke(
            ctx,
            "get_inventory",
            {"low_only": low_only, "query": plan.product_query},
            agent_name="inventory",
        )
        if not outcome.ok:
            return clarify(outcome.error_message or "Inventory is unavailable.", agent="inventory", provider=provider)
        products = outcome.data.get("products", [])
        text = (
            formatters.low_stock_text(products)
            if low_only
            else formatters.inventory_text(products, currency)
        )
        return _inventory_result(state, provider, text, outcome.data, outcome.summary)

    return node


def _inventory_result(state, provider, text, data, summary) -> dict[str, Any]:
    return {
        "selected_agents": ["inventory"],
        "llm_provider": provider,
        "final_response": text,
        "execution_status": "NONE",
        "specialist_results": [result("inventory", data, summary)],
    }
