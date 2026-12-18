from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.inventory import InventoryRow


class RecentOrderRow(BaseModel):
    id: int
    order_number: str
    customer_name: str | None
    total: Decimal
    status: str
    created_at: str


class DashboardSummaryOut(BaseModel):
    date: date
    currency: str
    today_sales: Decimal
    today_orders: int
    outstanding_credit: Decimal
    low_stock_count: int
    pending_approvals: int
    recent_orders: list[RecentOrderRow]


class SalesTrendPoint(BaseModel):
    date: date
    sales: Decimal
    orders: int


class TopProductRow(BaseModel):
    product_id: int
    product_name: str
    quantity_sold: int
    revenue: Decimal


class LowStockRow(BaseModel):
    product_id: int
    name: str
    sku: str
    stock_quantity: int
    reorder_level: int
    suggested_reorder_quantity: int


class DashboardAlertsOut(BaseModel):
    low_stock: list[LowStockRow]
    out_of_stock: list[LowStockRow]
    pending_approval_orders: int


class DailyReportOut(BaseModel):
    date: date
    currency: str
    sales_total: Decimal
    orders_completed: int
    average_order_value: Decimal
    payments_received: Decimal
    new_credit_issued: Decimal
    outstanding_credit: Decimal
    low_stock_products: int
    out_of_stock_products: int


class SalesReportOut(BaseModel):
    days: int
    trend: list[SalesTrendPoint]
    total_sales: Decimal
    total_orders: int
    top_products: list[TopProductRow]


class InventoryReportOut(BaseModel):
    inventory_value: Decimal
    low_stock_count: int
    out_of_stock_count: int
    rows: list[InventoryRow]
