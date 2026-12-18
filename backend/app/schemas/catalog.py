from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import APIModel


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=255)


class CategoryOut(APIModel):
    id: int
    name: str
    description: str | None


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=160)
    category_id: int | None = None
    description: str | None = Field(default=None, max_length=500)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    cost_price: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    stock_quantity: int = Field(default=0, ge=0, le=1_000_000)
    reorder_level: int = Field(default=0, ge=0, le=1_000_000)
    unit: str = Field(default="pcs", min_length=1, max_length=16)
    is_active: bool = True


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=40)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    category_id: int | None = None
    description: str | None = Field(default=None, max_length=500)
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    cost_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    reorder_level: int | None = Field(default=None, ge=0, le=1_000_000)
    unit: str | None = Field(default=None, min_length=1, max_length=16)
    is_active: bool | None = None


class ProductOut(APIModel):
    id: int
    shop_id: int
    category_id: int | None
    category_name: str | None = None
    sku: str
    name: str
    description: str | None
    price: Decimal
    cost_price: Decimal
    stock_quantity: int
    reorder_level: int
    unit: str
    is_active: bool
    is_low_stock: bool
    stock_status: str
    version: int
    created_at: datetime
