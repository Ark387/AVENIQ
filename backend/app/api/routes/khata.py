from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.khata import (
    AdjustmentCreate,
    BalanceOut,
    KhataSummaryOut,
    LedgerEntryOut,
    LedgerListOut,
    PaymentCreate,
)
from app.services import customers as customer_service
from app.services import khata as khata_service

router = APIRouter(prefix="/khata", tags=["khata"])


@router.get("/summary", response_model=KhataSummaryOut)
def khata_summary(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> KhataSummaryOut:
    return KhataSummaryOut.model_validate(khata_service.summary(db, shop_id=user.shop_id))


@router.get("/customers/{customer_id}/balance", response_model=BalanceOut)
def customer_balance(
    customer_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> BalanceOut:
    customer = customer_service.get_customer(db, shop_id=user.shop_id, customer_id=customer_id)
    debit, credit, balance = khata_service.customer_balance(
        db, shop_id=user.shop_id, customer_id=customer_id
    )
    return BalanceOut(
        customer_id=customer.id,
        customer_name=customer.name,
        balance=balance,
        total_debit=debit,
        total_credit=credit,
    )


@router.get("/customers/{customer_id}/transactions", response_model=LedgerListOut)
def customer_transactions(
    customer_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LedgerListOut:
    customer_service.get_customer(db, shop_id=user.shop_id, customer_id=customer_id)
    _debit, _credit, balance = khata_service.customer_balance(
        db, shop_id=user.shop_id, customer_id=customer_id
    )
    entries = khata_service.list_transactions(
        db, shop_id=user.shop_id, customer_id=customer_id, limit=limit
    )
    return LedgerListOut(
        customer_id=customer_id,
        balance=balance,
        transactions=[LedgerEntryOut.model_validate(entry) for entry in entries],
    )


@router.post("/payments", response_model=LedgerEntryOut, status_code=201)
def record_payment(
    payload: PaymentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LedgerEntryOut:
    entry = khata_service.record_payment(
        db,
        user=user,
        customer_id=payload.customer_id,
        amount=payload.amount,
        reference=payload.reference,
        description=payload.description,
        idempotency_key=payload.idempotency_key,
    )
    return LedgerEntryOut.model_validate(entry)


@router.post("/adjustments", response_model=LedgerEntryOut, status_code=201)
def create_adjustment(
    payload: AdjustmentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LedgerEntryOut:
    entry = khata_service.create_adjustment(
        db,
        user=user,
        customer_id=payload.customer_id,
        entry_type=payload.entry_type,
        amount=payload.amount,
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
    )
    return LedgerEntryOut.model_validate(entry)
