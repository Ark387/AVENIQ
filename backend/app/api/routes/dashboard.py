from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.base import utcnow
from app.db.session import get_db
from app.models import User
from app.schemas.dashboard import (
    DailyReportOut,
    DashboardAlertsOut,
    DashboardSummaryOut,
    InventoryReportOut,
    SalesReportOut,
    SalesTrendPoint,
    TopProductRow,
)
from app.schemas.inventory import InventoryRow
from app.services import dashboard as dashboard_service
from app.services import inventory as inventory_service

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def summary(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> DashboardSummaryOut:
    return DashboardSummaryOut.model_validate(
        dashboard_service.summary(db, shop_id=user.shop_id)
    )


@router.get("/dashboard/sales-trend", response_model=list[SalesTrendPoint])
def sales_trend(
    days: int = Query(default=7, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SalesTrendPoint]:
    points = dashboard_service.sales_trend(db, shop_id=user.shop_id, days=days)
    return [SalesTrendPoint.model_validate(point) for point in points]


@router.get("/dashboard/top-products", response_model=list[TopProductRow])
def top_products(
    limit: int = Query(default=5, ge=1, le=20),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TopProductRow]:
    rows = dashboard_service.top_products(db, shop_id=user.shop_id, limit=limit)
    return [TopProductRow.model_validate(row) for row in rows]


@router.get("/dashboard/alerts", response_model=DashboardAlertsOut)
def alerts(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> DashboardAlertsOut:
    return DashboardAlertsOut.model_validate(
        dashboard_service.alerts(db, shop_id=user.shop_id)
    )


@router.get("/reports/daily", response_model=DailyReportOut)
def daily_report(
    day: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DailyReportOut:
    return DailyReportOut.model_validate(
        dashboard_service.daily_report(db, shop_id=user.shop_id, day=day or utcnow().date())
    )


@router.get("/reports/sales", response_model=SalesReportOut)
def sales_report(
    days: int = Query(default=30, ge=1, le=90),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SalesReportOut:
    trend = dashboard_service.sales_trend(db, shop_id=user.shop_id, days=days)
    total_sales = sum((point["sales"] for point in trend), Decimal("0.00"))
    return SalesReportOut(
        days=days,
        trend=[SalesTrendPoint.model_validate(point) for point in trend],
        total_sales=total_sales,
        total_orders=sum(point["orders"] for point in trend),
        top_products=[
            TopProductRow.model_validate(row)
            for row in dashboard_service.top_products(db, shop_id=user.shop_id)
        ],
    )


@router.get("/reports/inventory", response_model=InventoryReportOut)
def inventory_report(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> InventoryReportOut:
    low, out = inventory_service.counts(db, shop_id=user.shop_id)
    rows = inventory_service.list_inventory(db, shop_id=user.shop_id)
    return InventoryReportOut(
        inventory_value=inventory_service.inventory_value(db, shop_id=user.shop_id),
        low_stock_count=low,
        out_of_stock_count=out,
        rows=[InventoryRow.model_validate(row) for row in rows],
    )
