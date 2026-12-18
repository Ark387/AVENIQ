from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


class EmptyInput(BaseModel):
    pass


class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=120)


class ProductInput(BaseModel):
    product_id: int


class StockCheckInput(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=100_000)


class CustomerInput(BaseModel):
    customer_id: int


class CustomerListInput(BaseModel):
    customer_id: int
    limit: int = Field(default=10, ge=1, le=50)


class OrderReferenceInput(BaseModel):
    reference: str = Field(min_length=1, max_length=40)


class InventoryInput(BaseModel):
    low_only: bool = False
    query: str | None = Field(default=None, max_length=120)


class MovementsInput(BaseModel):
    product_id: int | None = None
    limit: int = Field(default=10, ge=1, le=50)


class DaysInput(BaseModel):
    days: int = Field(default=7, ge=1, le=30)


class TopProductsInput(BaseModel):
    limit: int = Field(default=5, ge=1, le=20)


class ReportInput(BaseModel):
    day: date | None = None


class DraftItemInput(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=10_000)


class CreateDraftInput(BaseModel):
    customer_id: int | None = None
    items: list[DraftItemInput] = Field(min_length=1, max_length=20)
    payment_type: Literal["CASH", "CREDIT"] = "CASH"
    discount: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: str | None = Field(default=None, max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=80)


@dataclass
class ToolOutcome:
    ok: bool
    data: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    error_code: str | None = None
    error_message: str | None = None

    @classmethod
    def success(cls, data: dict[str, Any], summary: str) -> "ToolOutcome":
        return cls(ok=True, data=data, summary=summary)

    @classmethod
    def failure(cls, code: str, message: str) -> "ToolOutcome":
        return cls(ok=False, error_code=code, error_message=message, summary=message)
