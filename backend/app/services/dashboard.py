"""Dashboard aggregates. Every figure is a database query, never hardcoded."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.money import as_decimal, money
from app.db.base import utcnow
from app.models import (
    Approval,
    ApprovalStatus,
    Customer,
    LedgerEntry,
    LedgerEntryType,
    LedgerSource,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    Shop,
)
from app.services.customers import balance_expression
from app.services.inventory import counts, suggested_reorder_quantity


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min)
    return start, start + timedelta(days=1)


def currency_for(db: Session, shop_id: int) -> str:
    shop = db.get(Shop, shop_id)
    return shop.currency if shop else "PKR"


def summary(db: Session, *, shop_id: int) -> dict:
    today = utcnow().date()
    start, end = day_bounds(today)

    today_sales = as_decimal(
        db.scalar(
            select(func.coalesce(func.sum(Order.total), 0)).where(
                Order.shop_id == shop_id,
                Order.status == OrderStatus.COMPLETED,
                Order.completed_at >= start,
                Order.completed_at < end,
            )
        )
    )
    today_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.shop_id == shop_id, Order.created_at >= start, Order.created_at < end
            )
        )
        or 0
    )
    outstanding = as_decimal(
        db.scalar(select(balance_expression()).where(LedgerEntry.shop_id == shop_id))
    )
    low_stock, _out_of_stock = counts(db, shop_id=shop_id)
    pending = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.shop_id == shop_id, Order.status == OrderStatus.PENDING_APPROVAL
            )
        )
        or 0
    )

    recent = list(
        db.scalars(
            select(Order)
            .where(Order.shop_id == shop_id)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(5)
        )
    )
    customer_names = {
        customer_id: name
        for customer_id, name in db.execute(
            select(Customer.id, Customer.name).where(Customer.shop_id == shop_id)
        ).all()
    }

    return {
        "date": today,
        "currency": currency_for(db, shop_id),
        "today_sales": money(today_sales),
        "today_orders": today_orders,
        "outstanding_credit": money(outstanding),
        "low_stock_count": low_stock,
        "pending_approvals": pending,
        "recent_orders": [
            {
                "id": order.id,
                "order_number": order.order_number,
                "customer_name": customer_names.get(order.customer_id) if order.customer_id else None,
                "total": order.total,
                "status": order.status.value,
                "created_at": order.created_at.isoformat(),
            }
            for order in recent
        ],
    }


def sales_trend(db: Session, *, shop_id: int, days: int = 7) -> list[dict]:
    days = max(1, min(days, 30))
    today = utcnow().date()
    first_day = today - timedelta(days=days - 1)
    start, _ = day_bounds(first_day)

    rows = db.execute(
        select(
            func.date(Order.completed_at),
            func.coalesce(func.sum(Order.total), 0),
            func.count(Order.id),
        )
        .where(
            Order.shop_id == shop_id,
            Order.status == OrderStatus.COMPLETED,
            Order.completed_at >= start,
        )
        .group_by(func.date(Order.completed_at))
    ).all()
    by_day = {str(day): (as_decimal(total), int(count)) for day, total, count in rows}

    points = []
    for offset in range(days):
        current = first_day + timedelta(days=offset)
        sales, orders = by_day.get(current.isoformat(), (money(0), 0))
        points.append({"date": current, "sales": sales, "orders": orders})
    return points


def top_products(db: Session, *, shop_id: int, limit: int = 5) -> list[dict]:
    rows = db.execute(
        select(
            OrderItem.product_id,
            OrderItem.product_name,
            func.sum(OrderItem.quantity),
            func.sum(OrderItem.line_total),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.shop_id == shop_id, Order.status == OrderStatus.COMPLETED)
        .group_by(OrderItem.product_id, OrderItem.product_name)
        .order_by(func.sum(OrderItem.line_total).desc())
        .limit(max(1, min(limit, 20)))
    ).all()
    return [
        {
            "product_id": product_id,
            "product_name": name,
            "quantity_sold": int(quantity),
            "revenue": as_decimal(revenue),
        }
        for product_id, name, quantity, revenue in rows
    ]


def alerts(db: Session, *, shop_id: int) -> dict:
    products = list(
        db.scalars(
            select(Product)
            .where(
                Product.shop_id == shop_id,
                Product.is_active.is_(True),
                Product.stock_quantity <= Product.reorder_level,
            )
            .order_by(Product.stock_quantity)
        )
    )
    low = [
        {
            "product_id": product.id,
            "name": product.name,
            "sku": product.sku,
            "stock_quantity": product.stock_quantity,
            "reorder_level": product.reorder_level,
            "suggested_reorder_quantity": suggested_reorder_quantity(
                product.stock_quantity, product.reorder_level
            ),
        }
        for product in products
        if product.stock_quantity > 0
    ]
    out = [
        {
            "product_id": product.id,
            "name": product.name,
            "sku": product.sku,
            "stock_quantity": product.stock_quantity,
            "reorder_level": product.reorder_level,
            "suggested_reorder_quantity": suggested_reorder_quantity(
                product.stock_quantity, product.reorder_level
            ),
        }
        for product in products
        if product.stock_quantity <= 0
    ]
    pending_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.shop_id == shop_id, Order.status == OrderStatus.PENDING_APPROVAL
            )
        )
        or 0
    )
    pending_approvals = int(
        db.scalar(
            select(func.count(Approval.id)).where(
                Approval.shop_id == shop_id, Approval.status == ApprovalStatus.PENDING
            )
        )
        or 0
    )
    return {
        "low_stock": low,
        "out_of_stock": out,
        "pending_approval_orders": pending_orders + pending_approvals,
    }


def daily_report(db: Session, *, shop_id: int, day: date) -> dict:
    """Facts-only business report (recommendations are the agent's job in Phase 3)."""
    start, end = day_bounds(day)
    sales = as_decimal(
        db.scalar(
            select(func.coalesce(func.sum(Order.total), 0)).where(
                Order.shop_id == shop_id,
                Order.status == OrderStatus.COMPLETED,
                Order.completed_at >= start,
                Order.completed_at < end,
            )
        )
    )
    orders_completed = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.shop_id == shop_id,
                Order.status == OrderStatus.COMPLETED,
                Order.completed_at >= start,
                Order.completed_at < end,
            )
        )
        or 0
    )
    payments = as_decimal(
        db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.shop_id == shop_id,
                LedgerEntry.source == LedgerSource.PAYMENT,
                LedgerEntry.created_at >= start,
                LedgerEntry.created_at < end,
            )
        )
    )
    new_credit = as_decimal(
        db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.shop_id == shop_id,
                LedgerEntry.source == LedgerSource.SALE,
                LedgerEntry.entry_type == LedgerEntryType.DEBIT,
                LedgerEntry.created_at >= start,
                LedgerEntry.created_at < end,
            )
        )
    )
    outstanding = as_decimal(
        db.scalar(select(balance_expression()).where(LedgerEntry.shop_id == shop_id))
    )
    low_stock, out_of_stock = counts(db, shop_id=shop_id)

    return {
        "date": day,
        "currency": currency_for(db, shop_id),
        "sales_total": money(sales),
        "orders_completed": orders_completed,
        "average_order_value": money(sales / orders_completed) if orders_completed else money(0),
        "payments_received": payments,
        "new_credit_issued": new_credit,
        "outstanding_credit": money(outstanding),
        "low_stock_products": low_stock,
        "out_of_stock_products": out_of_stock,
    }
