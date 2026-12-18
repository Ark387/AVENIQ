"""Deterministic planner for MOCK mode.

It classifies the text and extracts the words the user typed. It never reads
the database and never supplies balances, prices or record ids, so offline
demos exercise the same secured tools as live mode.
"""

from __future__ import annotations

import json
import re
from typing import Any, Sequence

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.llm.mock import mock_structured_payload
from app.llm.base import message_text

_ORDER_REF = re.compile(r"\bORD-\d{3,}\b", re.IGNORECASE)
_ORDER_NUMBER = re.compile(r"\border\s+(\d{1,6})\b", re.IGNORECASE)
_CUSTOMER = re.compile(r"([A-Za-z][A-Za-z.\s]{1,30}?)\s+(?:ko|ka|ki|ke)\b", re.IGNORECASE)
_ITEM = re.compile(
    r"(\d+)\s+(?:x\s+)?([A-Za-z][A-Za-z\s]{1,60}?)(?=\s+(?:ka|ki|ke|ko)\b|\s+order\b|,|\.|$)",
    re.IGNORECASE,
)
_AMOUNT = re.compile(r"\b(\d+(?:\.\d{1,2})?)\b")


def _last_human(messages: Sequence[BaseMessage]) -> str:
    for message in reversed(list(messages)):
        if getattr(message, "type", "") == "human":
            return message_text(message)
    return message_text(messages[-1]) if messages else ""


def _customer(text: str) -> str | None:
    match = _CUSTOMER.search(text)
    if not match:
        return None
    candidate = re.sub(r"^(?:complete|cancel|record|create)\s+", "", match.group(1).strip(), flags=re.I)
    return candidate or None


def _supervisor(text: str) -> dict[str, Any]:
    lowered = text.lower()
    if any(word in lowered for word in ("report", "daily", "business report")):
        return {"intent": "REPORT", "agents": ["order", "khata", "inventory", "analytics"]}
    if any(word in lowered for word in ("payment", "pay ", "jama", "ada karo")):
        return {"intent": "PAYMENT", "agents": ["khata"]}
    if "complete" in lowered or "mukammal" in lowered or "complete karo" in lowered:
        if "order" in lowered or "ord-" in lowered:
            return {"intent": "ORDER_COMPLETE", "agents": ["order"]}
    if "cancel" in lowered or "radd" in lowered:
        if "order" in lowered or "ord-" in lowered:
            return {"intent": "ORDER_CANCEL", "agents": ["order"]}
    if any(word in lowered for word in ("udhaar", "khata", "baqi", "balance", "ledger", "statement")):
        return {"intent": "KHATA", "agents": ["khata"]}
    if any(word in lowered for word in ("stock", "inventory", "reorder", "kam hai", "low stock")):
        return {"intent": "INVENTORY", "agents": ["inventory"]}
    if any(word in lowered for word in ("order", "banao", "chahiye", "khareed")):
        return {"intent": "ORDER", "agents": ["order"]}
    return {
        "intent": "UNKNOWN",
        "agents": [],
        "needs_clarification": True,
        "clarification": "Please tell me whether this is about an order, customer credit, inventory or a report.",
    }


def _order(text: str) -> dict[str, Any]:
    lowered = text.lower()
    action = "DRAFT"
    if "complete" in lowered or "mukammal" in lowered:
        action = "COMPLETE"
    elif "cancel" in lowered or "radd" in lowered:
        action = "CANCEL"

    reference = None
    match = _ORDER_REF.search(text)
    if match:
        reference = match.group(0).upper()
    else:
        match = _ORDER_NUMBER.search(text)
        if match:
            reference = match.group(1)

    items = [
        {"product_query": match.group(2).strip(), "quantity": int(match.group(1))}
        for match in _ITEM.finditer(text)
    ]
    payment_type = "CREDIT" if any(w in lowered for w in ("udhaar", "credit", "khata")) else "CASH"
    payload: dict[str, Any] = {
        "action": action,
        "customer_query": _customer(text) if action == "DRAFT" else None,
        "items": items if action == "DRAFT" else [],
        "payment_type": payment_type,
        "discount": "0",
        "order_reference": reference,
    }
    if action == "DRAFT" and not items:
        payload["needs_clarification"] = True
        payload["clarification"] = "Which products and quantities should the order contain?"
    return payload


def _khata(text: str) -> dict[str, Any]:
    lowered = text.lower()
    if any(w in lowered for w in ("statement", "history", "transactions", "ledger")):
        action = "STATEMENT"
    elif any(w in lowered for w in ("summary", "sab ka", "total outstanding")):
        action = "SUMMARY"
    else:
        action = "BALANCE"
    return {"action": action, "customer_query": _customer(text)}


def _payment(text: str) -> dict[str, Any]:
    customer = _customer(text)
    amount = None
    for match in _AMOUNT.finditer(text):
        if not _ORDER_REF.match(match.group(0)):
            amount = match.group(1)
            break
    payload: dict[str, Any] = {"customer_query": customer, "amount": amount}
    if customer is None or amount is None:
        payload["needs_clarification"] = True
        payload["clarification"] = "Please tell me the customer name and the payment amount."
    return payload


def _inventory(text: str) -> dict[str, Any]:
    lowered = text.lower()
    if "movement" in lowered:
        scope = "MOVEMENTS"
    elif "reorder" in lowered:
        scope = "REORDER"
    elif "all" in lowered and "stock" in lowered:
        scope = "ALL"
    else:
        scope = "LOW_STOCK"
    return {"scope": scope, "product_query": None}


def agent_mock_handler(messages: Sequence[BaseMessage], schema: type[BaseModel] | None) -> str:
    text = _last_human(messages)
    if schema is None:
        return "[mock] No structured response was requested."
    name = schema.__name__
    if name == "SupervisorDecision":
        payload: dict[str, Any] = _supervisor(text)
    elif name == "OrderPlan":
        payload = _order(text)
    elif name == "KhataPlan":
        payload = _khata(text)
    elif name == "PaymentPlan":
        payload = _payment(text)
    elif name == "InventoryPlan":
        payload = _inventory(text)
    elif name == "ReportPlan":
        payload = {"note": None}
    else:
        payload = mock_structured_payload(schema)
    return json.dumps(payload)
