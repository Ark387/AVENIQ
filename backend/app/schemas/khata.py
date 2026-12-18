from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import LedgerEntryType, LedgerSource
from app.schemas.common import APIModel


class PaymentCreate(BaseModel):
    customer_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reference: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=80)


class AdjustmentCreate(BaseModel):
    customer_id: int
    entry_type: LedgerEntryType
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=255)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=80)


class LedgerEntryOut(APIModel):
    id: int
    customer_id: int
    order_id: int | None
    entry_type: LedgerEntryType
    source: LedgerSource
    amount: Decimal
    description: str
    reference: str | None
    created_by: int | None
    approved_by: int | None
    created_at: datetime


class BalanceOut(BaseModel):
    customer_id: int
    customer_name: str
    balance: Decimal
    total_debit: Decimal
    total_credit: Decimal


class KhataCustomerRow(BaseModel):
    customer_id: int
    customer_name: str
    phone: str
    balance: Decimal


class KhataSummaryOut(BaseModel):
    outstanding_total: Decimal
    payments_today: Decimal
    customers_with_balance: int
    customers: list[KhataCustomerRow]


class LedgerListOut(BaseModel):
    customer_id: int
    balance: Decimal
    transactions: list[LedgerEntryOut]
