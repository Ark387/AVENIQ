"""Structured LLM outputs used by the supervisor and specialists.

Models may classify and extract words/quantities only. Record ids, shop scope,
roles and financial totals never come from these models.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

IntentName = Literal[
    "ORDER",
    "ORDER_COMPLETE",
    "ORDER_CANCEL",
    "KHATA",
    "PAYMENT",
    "INVENTORY",
    "REPORT",
    "INSIGHT",
    "UNKNOWN",
]


class SupervisorDecision(BaseModel):
    intent: IntentName = "UNKNOWN"
    agents: list[Literal["order", "khata", "inventory", "analytics", "insight"]] = Field(
        default_factory=list
    )
    needs_clarification: bool = False
    clarification: str | None = None


class OrderItemPlan(BaseModel):
    product_query: str = Field(min_length=1, max_length=80)
    quantity: int = Field(gt=0, le=10_000)


class OrderPlan(BaseModel):
    action: Literal["DRAFT", "COMPLETE", "CANCEL"] = "DRAFT"
    customer_query: str | None = Field(default=None, max_length=80)
    items: list[OrderItemPlan] = Field(default_factory=list, max_length=20)
    payment_type: Literal["CASH", "CREDIT"] = "CASH"
    discount: Decimal = Field(default=Decimal("0.00"), ge=0)
    order_reference: str | None = Field(default=None, max_length=40)
    needs_clarification: bool = False
    clarification: str | None = None


class KhataPlan(BaseModel):
    action: Literal["BALANCE", "STATEMENT", "SUMMARY"] = "BALANCE"
    customer_query: str | None = Field(default=None, max_length=80)
    needs_clarification: bool = False
    clarification: str | None = None


class PaymentPlan(BaseModel):
    customer_query: str | None = Field(default=None, max_length=80)
    amount: Decimal | None = Field(default=None, gt=0)
    reference: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=200)
    needs_clarification: bool = False
    clarification: str | None = None


class InventoryPlan(BaseModel):
    scope: Literal["LOW_STOCK", "ALL", "MOVEMENTS", "REORDER"] = "LOW_STOCK"
    product_query: str | None = Field(default=None, max_length=80)
    needs_clarification: bool = False
    clarification: str | None = None


class ReportPlan(BaseModel):
    note: str | None = Field(default=None, max_length=200)
