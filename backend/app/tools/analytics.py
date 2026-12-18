from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.money import money
from app.db.base import utcnow
from app.services import dashboard as dashboard_service
from app.tools.registry import tool
from app.tools.schemas import DaysInput, EmptyInput, ReportInput, ToolOutcome, TopProductsInput


@tool("get_dashboard_summary", EmptyInput, description="Today's sales, orders, credit and stock alerts")
def get_dashboard_summary(ctx, db: Session, args: EmptyInput) -> ToolOutcome:
    summary = dashboard_service.summary(db, shop_id=ctx.shop_id)
    data = {
        "date": summary["date"].isoformat(),
        "currency": summary["currency"],
        "today_sales": str(summary["today_sales"]),
        "today_orders": summary["today_orders"],
        "outstanding_credit": str(summary["outstanding_credit"]),
        "low_stock_count": summary["low_stock_count"],
        "pending_approvals": summary["pending_approvals"],
    }
    return ToolOutcome.success(
        data, f"Today: {data['today_sales']} sales, {data['today_orders']} order(s)"
    )


def _price_extremes(products) -> dict:
    active = [product for product in products if product.is_active]
    if not active:
        return {}
    dearest = max(active, key=lambda product: product.price)
    cheapest = min(active, key=lambda product: product.price)
    return {
        "most_expensive": {
            "name": dearest.name,
            "sku": dearest.sku,
            "price": str(dearest.price),
        },
        "cheapest": {"name": cheapest.name, "sku": cheapest.sku, "price": str(cheapest.price)},
    }


@tool(
    "get_shop_overview",
    EmptyInput,
    description="One fact sheet for the shop: sales, credit, stock, products, customers, recent orders",
)
def get_shop_overview(ctx, db: Session, args: EmptyInput) -> ToolOutcome:
    """Compact, read-only facts that answer almost any business question."""
    from app.services import customers as customer_service
    from app.services import inventory as inventory_service
    from app.services import khata as khata_service
    from app.services import orders as order_service
    from app.services import products as product_service

    today = dashboard_service.summary(db, shop_id=ctx.shop_id)
    trend = dashboard_service.sales_trend(db, shop_id=ctx.shop_id, days=7)
    top = dashboard_service.top_products(db, shop_id=ctx.shop_id, limit=5)
    credit = khata_service.summary(db, shop_id=ctx.shop_id)
    products = product_service.list_products(db, shop_id=ctx.shop_id)
    customers = customer_service.list_customers(db, shop_id=ctx.shop_id)
    low_all = inventory_service.list_inventory(db, shop_id=ctx.shop_id, low_stock_only=True)
    _recent, order_total = order_service.list_orders(db, shop_id=ctx.shop_id, limit=1)

    week_sales = sum((point["sales"] for point in trend), Decimal("0"))
    week_orders = sum(point["orders"] for point in trend)

    data = {
        "date": today["date"].isoformat(),
        "currency": today["currency"],
        "shop_counts": {
            "products": len(products),
            "customers": len(customers),
            "orders": int(order_total),
        },
        "today": {
            "sales": today["today_sales"],
            "orders": today["today_orders"],
            "payments": money(credit["payments_today"]),
        },
        "last_7_days": {"sales": money(week_sales), "orders": week_orders},
        "credit": {
            "outstanding": credit["outstanding_total"],
            "customers_with_balance": credit["customers_with_balance"],
            "top_debtors": [
                {"name": row["customer_name"], "balance": money(row["balance"])}
                for row in credit["customers"][:8]
            ],
        },
        "inventory": {
            "low_stock_count": len(low_all),
            "out_of_stock_count": sum(1 for product in products if product.stock_quantity <= 0),
            "low_stock": [
                {
                    "name": row["name"],
                    "sku": row["sku"],
                    "stock_quantity": row["stock_quantity"],
                    "reorder_level": row["reorder_level"],
                    "suggested_reorder_quantity": row["suggested_reorder_quantity"],
                }
                for row in low_all[:8]
            ],
        },
        "price_extremes": _price_extremes(products),
        "top_products": [
            {
                "name": row["product_name"],
                "quantity_sold": row["quantity_sold"],
                "revenue": money(row["revenue"]),
            }
            for row in top
        ],
        "recent_orders": [
            {
                "order_number": row["order_number"],
                "customer": row.get("customer_name") or "Walk-in customer",
                "total": money(row["total"]),
                "status": row["status"],
                "date": str(row["created_at"])[:10],
            }
            for row in today["recent_orders"]
        ],
    }
    return ToolOutcome.success(
        data,
        f"Overview: sales today {data['today']['sales']}, {len(customers)} customers, "
        f"{len(low_all)} low-stock product(s)",
    )


@tool("get_sales_trend", DaysInput, description="Daily sales totals for the last N days")
def get_sales_trend(ctx, db: Session, args: DaysInput) -> ToolOutcome:
    points = dashboard_service.sales_trend(db, shop_id=ctx.shop_id, days=args.days)
    data = [
        {"date": point["date"].isoformat(), "sales": str(point["sales"]), "orders": point["orders"]}
        for point in points
    ]
    return ToolOutcome.success({"points": data}, f"{len(data)} day(s) of sales data")


@tool("get_top_products", TopProductsInput, description="Best-selling products by revenue")
def get_top_products(ctx, db: Session, args: TopProductsInput) -> ToolOutcome:
    rows = dashboard_service.top_products(db, shop_id=ctx.shop_id, limit=args.limit)
    data = [
        {
            "product_id": row["product_id"],
            "product_name": row["product_name"],
            "quantity_sold": row["quantity_sold"],
            "revenue": str(row["revenue"]),
        }
        for row in rows
    ]
    return ToolOutcome.success({"products": data}, f"{len(data)} top product(s)")


@tool("get_daily_report_facts", ReportInput, description="Database facts for a daily business report")
def get_daily_report_facts(ctx, db: Session, args: ReportInput) -> ToolOutcome:
    day = args.day or utcnow().date()
    report = dashboard_service.daily_report(db, shop_id=ctx.shop_id, day=day)
    data = {
        "date": report["date"].isoformat(),
        "currency": report["currency"],
        "sales_total": str(report["sales_total"]),
        "orders_completed": report["orders_completed"],
        "average_order_value": str(report["average_order_value"]),
        "payments_received": str(report["payments_received"]),
        "new_credit_issued": str(report["new_credit_issued"]),
        "outstanding_credit": str(report["outstanding_credit"]),
        "low_stock_products": report["low_stock_products"],
        "out_of_stock_products": report["out_of_stock_products"],
    }
    return ToolOutcome.success(
        data, f"Daily facts for {data['date']}: sales {data['sales_total']}"
    )
