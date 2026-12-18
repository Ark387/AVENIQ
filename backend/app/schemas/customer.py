from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import APIModel


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=32)
    address: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=500)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, min_length=5, max_length=32)
    address: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=500)


class CustomerOut(APIModel):
    id: int
    name: str
    phone: str
    address: str | None
    notes: str | None
    created_at: datetime


class CustomerWithBalance(CustomerOut):
    balance: Decimal = Decimal("0.00")
    orders_count: int = 0
