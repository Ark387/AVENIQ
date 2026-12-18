from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import OrderStatus, User
from app.schemas.order import OrderCreate, OrderListOut, OrderOut
from app.services import orders as order_service

router = APIRouter(prefix="/orders", tags=["orders"])


def _out(db: Session, order) -> OrderOut:
    return OrderOut.model_validate(order_service.order_payload(db, order))


@router.get("", response_model=OrderListOut)
def list_orders(
    status: OrderStatus | None = None,
    customer_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderListOut:
    orders, total = order_service.list_orders(
        db,
        shop_id=user.shop_id,
        status=status,
        customer_id=customer_id,
        limit=limit,
        offset=offset,
    )
    return OrderListOut(items=[_out(db, order) for order in orders], total=total)


@router.post("", response_model=OrderOut, status_code=201)
def create_order(
    payload: OrderCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> OrderOut:
    order = order_service.create_order(db, user=user, payload=payload)
    return _out(db, order)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> OrderOut:
    order = order_service.get_order(db, shop_id=user.shop_id, order_id=order_id)
    return _out(db, order)


@router.post("/{order_id}/submit", response_model=OrderOut)
def submit_order(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> OrderOut:
    order = order_service.submit_order(db, user=user, order_id=order_id)
    return _out(db, order)


@router.post("/{order_id}/approve", response_model=OrderOut)
def approve_order(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> OrderOut:
    order = order_service.approve_order(db, user=user, order_id=order_id)
    return _out(db, order)


@router.post("/{order_id}/complete", response_model=OrderOut)
def complete_order(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> OrderOut:
    order = order_service.complete_order(db, user=user, order_id=order_id)
    return _out(db, order)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> OrderOut:
    order = order_service.cancel_order(db, user=user, order_id=order_id)
    return _out(db, order)
