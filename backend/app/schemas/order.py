from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import OrderStatus, PaymentType
from app.schemas.common import APIModel


class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=100_000)


class OrderCreate(BaseModel):
    customer_id: int | None = None
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)
    discount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    payment_type: PaymentType = PaymentType.CASH
    notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=80)


class OrderItemOut(APIModel):
    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class OrderOut(APIModel):
    id: int
    order_number: str
    customer_id: int | None
    customer_name: str | None
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    status: OrderStatus
    payment_type: PaymentType
    notes: str | None
    created_by: int | None
    approved_by: int | None
    created_at: datetime
    approved_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    items: list[OrderItemOut]


class OrderListOut(BaseModel):
    items: list[OrderOut]
    total: int
