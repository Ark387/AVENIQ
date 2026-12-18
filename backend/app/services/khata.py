"""Append-only Khata (customer credit) ledger services.

Balance = total DEBIT - total CREDIT. Nothing is ever updated or deleted;
corrections and reversals are new entries.
"""

from __future__ import annotations

from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.money import ZERO, as_decimal, money
from app.core.permissions import require_owner
from app.db.base import utcnow
from app.models import Customer, LedgerEntry, LedgerEntryType, LedgerSource, User
from app.services import audit
from app.services.customers import balance_expression, get_customer


def customer_balance(db: Session, *, shop_id: int, customer_id: int) -> tuple[Decimal, Decimal, Decimal]:
    row = db.execute(
        select(
            func.coalesce(
                func.sum(
                    case(
                        (LedgerEntry.entry_type == LedgerEntryType.DEBIT, LedgerEntry.amount),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    case(
                        (LedgerEntry.entry_type == LedgerEntryType.CREDIT, LedgerEntry.amount),
                        else_=0,
                    )
                ),
                0,
            ),
        ).where(LedgerEntry.shop_id == shop_id, LedgerEntry.customer_id == customer_id)
    ).one()
    debit = as_decimal(row[0])
    credit = as_decimal(row[1])
    return debit, credit, money(debit - credit)


def list_transactions(db: Session, *, shop_id: int, customer_id: int, limit: int = 50) -> list[LedgerEntry]:
    return list(
        db.scalars(
            select(LedgerEntry)
            .where(LedgerEntry.shop_id == shop_id, LedgerEntry.customer_id == customer_id)
            .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
            .limit(limit)
        )
    )


def record_payment(
    db: Session,
    *,
    user: User,
    customer_id: int,
    amount: Decimal,
    reference: str | None = None,
    description: str | None = None,
    idempotency_key: str | None = None,
) -> LedgerEntry:
    """Owner records a cash/bank payment against a customer's credit balance."""
    require_owner(user.role, action="record payments")
    payment = money(amount)
    if payment <= ZERO:
        raise ValidationError("Payment amount must be greater than zero", code="invalid_amount")
    customer = get_customer(db, shop_id=user.shop_id, customer_id=customer_id)

    if idempotency_key:
        existing = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.shop_id == user.shop_id, LedgerEntry.idempotency_key == idempotency_key
            )
        )
        if existing is not None:
            return existing

    _debit, _credit, balance = customer_balance(db, shop_id=user.shop_id, customer_id=customer_id)
    if payment > balance:
        raise ValidationError(
            f"Payment exceeds the outstanding balance of {balance}",
            code="payment_exceeds_balance",
        )

    entry = LedgerEntry(
        shop_id=user.shop_id,
        customer_id=customer.id,
        order_id=None,
        entry_type=LedgerEntryType.CREDIT,
        source=LedgerSource.PAYMENT,
        amount=payment,
        description=description or "Credit payment received",
        reference=reference,
        idempotency_key=idempotency_key,
        created_by=user.id,
        approved_by=user.id,
    )
    db.add(entry)
    db.flush()
    audit.record(
        db,
        user=user,
        action="KHATA_PAYMENT",
        entity_type="customer",
        entity_id=customer.id,
        after={"amount": str(payment), "entry_id": entry.id, "balance_after": str(balance - payment)},
    )
    db.commit()
    db.refresh(entry)
    return entry


def create_adjustment(
    db: Session,
    *,
    user: User,
    customer_id: int,
    entry_type: LedgerEntryType,
    amount: Decimal,
    reason: str,
    idempotency_key: str | None = None,
) -> LedgerEntry:
    """Owner-only manual correction (e.g. opening balance, goodwill credit)."""
    require_owner(user.role, action="adjust customer balances")
    value = money(amount)
    if value <= ZERO:
        raise ValidationError("Adjustment amount must be greater than zero", code="invalid_amount")
    customer = get_customer(db, shop_id=user.shop_id, customer_id=customer_id)

    if idempotency_key:
        existing = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.shop_id == user.shop_id, LedgerEntry.idempotency_key == idempotency_key
            )
        )
        if existing is not None:
            return existing

    entry = LedgerEntry(
        shop_id=user.shop_id,
        customer_id=customer.id,
        order_id=None,
        entry_type=entry_type,
        source=LedgerSource.ADJUSTMENT,
        amount=value,
        description=reason.strip(),
        reference=None,
        idempotency_key=idempotency_key,
        created_by=user.id,
        approved_by=user.id,
    )
    db.add(entry)
    db.flush()
    audit.record(
        db,
        user=user,
        action="KHATA_ADJUSTMENT",
        entity_type="customer",
        entity_id=customer.id,
        after={"entry_type": entry_type.value, "amount": str(value), "reason": reason, "entry_id": entry.id},
    )
    db.commit()
    db.refresh(entry)
    return entry


def summary(db: Session, *, shop_id: int) -> dict:
    balances = db.execute(
        select(LedgerEntry.customer_id, balance_expression())
        .where(LedgerEntry.shop_id == shop_id)
        .group_by(LedgerEntry.customer_id)
    ).all()

    rows: list[dict] = []
    total = ZERO
    for customer_id, balance in balances:
        value = as_decimal(balance)
        if value <= ZERO:
            continue
        customer = db.get(Customer, customer_id)
        if customer is None:
            continue
        rows.append(
            {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "phone": customer.phone,
                "balance": value,
            }
        )
        total += value
    rows.sort(key=lambda row: row["balance"], reverse=True)

    start_of_day = datetime.combine(utcnow().date(), time.min)
    payments_today = as_decimal(
        db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.shop_id == shop_id,
                LedgerEntry.source == LedgerSource.PAYMENT,
                LedgerEntry.created_at >= start_of_day,
            )
        )
    )

    return {
        "outstanding_total": money(total),
        "payments_today": payments_today,
        "customers_with_balance": len(rows),
        "customers": rows,
    }
