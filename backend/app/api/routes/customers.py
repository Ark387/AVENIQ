from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.customer import CustomerCreate, CustomerOut, CustomerUpdate, CustomerWithBalance
from app.schemas.khata import LedgerEntryOut, LedgerListOut
from app.schemas.order import OrderListOut, OrderOut
from app.services import customers as customer_service
from app.services import khata as khata_service
from app.services import orders as order_service

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=list[CustomerWithBalance])
def list_customers(
    q: str | None = Query(default=None, max_length=80),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CustomerWithBalance]:
    rows = customer_service.list_customers(db, shop_id=user.shop_id, query=q)
    return [CustomerWithBalance.model_validate(row) for row in rows]


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(
    payload: CustomerCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerOut:
    return CustomerOut.model_validate(customer_service.create_customer(db, user=user, payload=payload))


@router.get("/{customer_id}", response_model=CustomerWithBalance)
def get_customer(
    customer_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> CustomerWithBalance:
    return CustomerWithBalance.model_validate(
        customer_service.customer_overview(db, shop_id=user.shop_id, customer_id=customer_id)
    )


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerOut:
    customer = customer_service.update_customer(
        db, user=user, customer_id=customer_id, payload=payload
    )
    return CustomerOut.model_validate(customer)


@router.get("/{customer_id}/orders", response_model=OrderListOut)
def customer_orders(
    customer_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderListOut:
    customer_service.get_customer(db, shop_id=user.shop_id, customer_id=customer_id)
    orders, total = order_service.list_orders(
        db, shop_id=user.shop_id, customer_id=customer_id, limit=limit
    )
    return OrderListOut(
        items=[OrderOut.model_validate(order_service.order_payload(db, order)) for order in orders],
        total=total,
    )


@router.get("/{customer_id}/ledger", response_model=LedgerListOut)
def customer_ledger(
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
