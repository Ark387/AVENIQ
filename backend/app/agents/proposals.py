"""Prepare, fingerprint and execute approved business actions.

Fingerprints bind an approval to the exact state that was reviewed. Execution
recomputes them and refuses to run when the underlying record changed.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ValidationError
from app.core.money import money as to_money
from app.models import Order, OrderStatus, User
from app.services import customers as customer_service
from app.services import khata as khata_service
from app.services import orders as order_service
from app.agents import approvals as approval_service
from app.agents import formatters


@dataclass
class PreparedAction:
    approval_id: int
    action_type: str
    summary: str
    display: dict[str, Any]
    response: str


def payment_fingerprint(db: Session, *, shop_id: int, customer_id: int) -> dict[str, Any]:
    debit, credit, balance = khata_service.customer_balance(
        db, shop_id=shop_id, customer_id=customer_id
    )
    return {"balance": str(balance), "total_debit": str(debit), "total_credit": str(credit)}


def order_fingerprint(order: Order) -> dict[str, Any]:
    return {
        "status": order.status.value,
        "total": str(order.total),
        "items": sorted([item.product_id, item.quantity] for item in order.items),
        "reversed": order.reversed_at is not None,
    }


def prepare_payment(
    db: Session,
    *,
    user: User,
    agent_run_id: int,
    customer,
    amount: Decimal,
    reference: str | None,
    note: str | None,
    currency: str,
) -> PreparedAction:
    value = to_money(amount)
    if value <= Decimal("0.00"):
        raise ValidationError("Payment amount must be greater than zero", code="invalid_amount")
    _debit, _credit, balance = khata_service.customer_balance(
        db, shop_id=user.shop_id, customer_id=customer.id
    )
    if value > balance:
        raise ValidationError(
            f"Payment exceeds the outstanding balance of {balance}",
            code="payment_exceeds_balance",
        )

    fingerprint = payment_fingerprint(db, shop_id=user.shop_id, customer_id=customer.id)
    summary = f"Record a payment of {formatters.money(value, currency)} for {customer.name}"
    payload = {
        "action": "KHATA_PAYMENT",
        "summary": summary,
        "customer_id": customer.id,
        "customer_name": customer.name,
        "amount": str(value),
        "reference": reference,
        "note": note,
        "currency": currency,
        "fingerprint": fingerprint,
        "display": {
            "title": "Record Khata payment",
            "customer": customer.name,
            "amount": str(value),
            "balance_before": str(balance),
            "balance_after": str(to_money(balance - value)),
        },
    }
    approval = approval_service.create(
        db,
        user=user,
        agent_run_id=agent_run_id,
        action_type="KHATA_PAYMENT",
        payload=payload,
        summary=summary,
    )
    return PreparedAction(
        approval_id=approval.id,
        action_type="KHATA_PAYMENT",
        summary=summary,
        display=payload["display"],
        response=formatters.payment_pending_text(
            customer.name, str(value), approval.id, currency
        ),
    )


def prepare_order_completion(
    db: Session,
    *,
    user: User,
    agent_run_id: int,
    order: Order,
    currency: str,
) -> PreparedAction:
    if order.status != OrderStatus.APPROVED:
        raise ConflictError(
            f"Order {order.order_number} is {order.status.value}; only approved orders can be completed",
            code="invalid_status",
        )
    summary = f"Complete order {order.order_number} for {formatters.money(order.total, currency)}"
    payload = {
        "action": "ORDER_COMPLETE",
        "summary": summary,
        "order_id": order.id,
        "order_number": order.order_number,
        "total": str(order.total),
        "currency": currency,
        "fingerprint": order_fingerprint(order),
        "display": {
            "title": "Complete order",
            "order_number": order.order_number,
            "total": str(order.total),
            "items": [
                {"name": item.product_name, "quantity": item.quantity, "unit_price": str(item.unit_price)}
                for item in order.items
            ],
        },
    }
    approval = approval_service.create(
        db,
        user=user,
        agent_run_id=agent_run_id,
        action_type="ORDER_COMPLETE",
        payload=payload,
        summary=summary,
    )
    return PreparedAction(
        approval_id=approval.id,
        action_type="ORDER_COMPLETE",
        summary=summary,
        display=payload["display"],
        response=formatters.order_action_pending_text("COMPLETE", order.order_number, approval.id),
    )


def prepare_order_cancellation(
    db: Session,
    *,
    user: User,
    agent_run_id: int,
    order: Order,
    currency: str,
) -> PreparedAction:
    if order.status == OrderStatus.CANCELLED:
        raise ConflictError("Order is already cancelled", code="invalid_status")
    summary = f"Cancel order {order.order_number}"
    payload = {
        "action": "ORDER_CANCEL",
        "summary": summary,
        "order_id": order.id,
        "order_number": order.order_number,
        "total": str(order.total),
        "currency": currency,
        "fingerprint": order_fingerprint(order),
        "display": {
            "title": "Cancel order",
            "order_number": order.order_number,
            "status": order.status.value,
            "total": str(order.total),
            "reverses_stock": order.status == OrderStatus.COMPLETED,
        },
    }
    approval = approval_service.create(
        db,
        user=user,
        agent_run_id=agent_run_id,
        action_type="ORDER_CANCEL",
        payload=payload,
        summary=summary,
    )
    return PreparedAction(
        approval_id=approval.id,
        action_type="ORDER_CANCEL",
        summary=summary,
        display=payload["display"],
        response=formatters.order_action_pending_text("CANCEL", order.order_number, approval.id),
    )


def fingerprint_is_current(db: Session, approval) -> bool:
    payload = approval_service.approval_payload(approval)
    action = payload.get("action")
    fingerprint = payload.get("fingerprint") or {}

    if action == "KHATA_PAYMENT":
        current = payment_fingerprint(
            db, shop_id=approval.shop_id, customer_id=int(payload["customer_id"])
        )
        return current == fingerprint

    if action == "ORDER_COMPLETE":
        order = order_service.get_order(
            db, shop_id=approval.shop_id, order_id=int(payload["order_id"])
        )
        return order_fingerprint(order) == fingerprint and order.status == OrderStatus.APPROVED

    if action == "ORDER_CANCEL":
        order = order_service.get_order(
            db, shop_id=approval.shop_id, order_id=int(payload["order_id"])
        )
        return order_fingerprint(order) == fingerprint

    return False


def execute(
    db: Session,
    *,
    approval,
    owner: User,
) -> tuple[str, str, dict[str, Any]]:
    """Execute an approved action through Phase 1 services.

    Returns (status, response_text, result_data). Raises DomainError on refusal.
    """
    payload = approval_service.approval_payload(approval)
    action = payload.get("action")
    currency = payload.get("currency", "PKR")

    if action == "KHATA_PAYMENT":
        customer = customer_service.get_customer(
            db, shop_id=owner.shop_id, customer_id=int(payload["customer_id"])
        )
        entry = khata_service.record_payment(
            db,
            user=owner,
            customer_id=customer.id,
            amount=Decimal(str(payload["amount"])),
            reference=payload.get("reference"),
            description=payload.get("note") or "Khata payment approved via AVENIQ",
            idempotency_key=f"approval:{approval.id}",
        )
        _debit, _credit, balance = khata_service.customer_balance(
            db, shop_id=owner.shop_id, customer_id=customer.id
        )
        return (
            "EXECUTED",
            formatters.payment_executed_text(customer.name, str(entry.amount), str(balance), currency),
            {"entry_id": entry.id, "balance_after": str(balance)},
        )

    if action == "ORDER_COMPLETE":
        order = order_service.get_order(
            db, shop_id=owner.shop_id, order_id=int(payload["order_id"])
        )
        completed = order_service.complete_order(db, user=owner, order_id=order.id)
        return (
            "EXECUTED",
            formatters.order_executed_text(completed.order_number, currency, str(completed.total)),
            {"order_id": completed.id, "status": completed.status.value},
        )

    if action == "ORDER_CANCEL":
        order = order_service.get_order(
            db, shop_id=owner.shop_id, order_id=int(payload["order_id"])
        )
        cancelled = order_service.cancel_order(db, user=owner, order_id=order.id)
        return (
            "EXECUTED",
            formatters.cancel_executed_text(cancelled.order_number),
            {"order_id": cancelled.id, "status": cancelled.status.value},
        )

    raise ValidationError(f"Unsupported approved action: {action}", code="unsupported_action")
