from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.inventory import (
    InventoryRow,
    StockAdjustmentCreate,
    StockMovementListOut,
    StockMovementOut,
)
from app.services import inventory as inventory_service

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("", response_model=list[InventoryRow])
def list_inventory(
    q: str | None = Query(default=None, max_length=80),
    low_stock: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InventoryRow]:
    rows = inventory_service.list_inventory(
        db, shop_id=user.shop_id, query=q, low_stock_only=low_stock
    )
    return [InventoryRow.model_validate(row) for row in rows]


@router.get("/low-stock", response_model=list[InventoryRow])
def low_stock(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[InventoryRow]:
    rows = inventory_service.list_inventory(db, shop_id=user.shop_id, low_stock_only=True)
    return [InventoryRow.model_validate(row) for row in rows]


@router.get("/movements", response_model=StockMovementListOut)
def stock_movements(
    product_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StockMovementListOut:
    rows = inventory_service.list_movements(
        db, shop_id=user.shop_id, product_id=product_id, limit=limit
    )
    return StockMovementListOut(
        items=[StockMovementOut.model_validate(row) for row in rows], total=len(rows)
    )


@router.post("/adjustments", response_model=InventoryRow, status_code=201)
def adjust_stock(
    payload: StockAdjustmentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InventoryRow:
    product, _movement = inventory_service.adjust_stock(
        db,
        user=user,
        product_id=payload.product_id,
        quantity=payload.quantity,
        reason=payload.reason,
    )
    row = next(
        item
        for item in inventory_service.list_inventory(db, shop_id=user.shop_id)
        if item["product_id"] == product.id
    )
    return InventoryRow.model_validate(row)
