from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import StockMovementType
from app.schemas.common import APIModel


class StockAdjustmentCreate(BaseModel):
    product_id: int
    quantity: int = Field(ge=-1_000_000, le=1_000_000)
    reason: str = Field(min_length=3, max_length=255)


class InventoryRow(BaseModel):
    product_id: int
    sku: str
    name: str
    category_name: str | None
    stock_quantity: int
    reorder_level: int
    unit: str
    price: Decimal
    stock_status: str
    suggested_reorder_quantity: int


class StockMovementOut(APIModel):
    id: int
    product_id: int
    product_name: str
    movement_type: StockMovementType
    quantity: int
    reference_type: str
    reference_id: int | None
    note: str | None
    created_at: datetime


class StockMovementListOut(BaseModel):
    items: list[StockMovementOut]
    total: int
