from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.schemas.order import OrderCreate, OrderItemCreate
from app.services import customers as customer_service
from app.services import orders as order_service
from app.services import products as product_service
from app.tools.registry import tool
from app.tools.schemas import (
    CreateDraftInput,
    CustomerListInput,
    OrderReferenceInput,
    ProductInput,
    SearchInput,
    StockCheckInput,
    ToolOutcome,
)

_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "ka",
    "ki",
    "ke",
    "ko",
    "order",
    "banao",
    "chahiye",
    "size",
    "medium",
    "large",
    "small",
}


def _tokens(query: str) -> list[str]:
    return [t for t in re.findall(r"[a-zA-Z]+", query.lower()) if len(t) > 2 and t not in _STOPWORDS]


def _product_row(product) -> dict:
    return {
        "product_id": product.id,
        "sku": product.sku,
        "name": product.name,
        "price": str(product.price),
        "stock_quantity": product.stock_quantity,
        "reorder_level": product.reorder_level,
        "stock_status": product.stock_status,
    }


@tool("search_products", SearchInput, description="Search products by name or SKU")
def search_products(ctx, db: Session, args: SearchInput) -> ToolOutcome:
    rows = product_service.list_products(db, shop_id=ctx.shop_id, query=args.query)
    if not rows:
        # Collect every token hit, then rank by how many words of the query matched.
        found: dict[int, Any] = {}
        score: dict[int, int] = {}
        for token in _tokens(args.query)[:5]:
            for product in product_service.list_products(db, shop_id=ctx.shop_id, query=token):
                found[product.id] = product
                score[product.id] = score.get(product.id, 0) + 1
        if found:
            rows = sorted(found.values(), key=lambda product: (-score[product.id], product.name))
    if not rows:
        # A category word ("electronics", "garments") is not product text.
        tokens = _tokens(args.query)
        for category in product_service.list_categories(db, shop_id=ctx.shop_id):
            name = category.name.lower()
            if any(token in name or name in token for token in tokens):
                rows.extend(
                    product_service.list_products(
                        db, shop_id=ctx.shop_id, category_id=category.id
                    )
                )
    products = [_product_row(product) for product in rows[:8]]
    return ToolOutcome.success({"products": products}, f"{len(products)} product match(es)")


@tool("check_stock", StockCheckInput, description="Check whether a product has enough stock")
def check_stock(ctx, db: Session, args: StockCheckInput) -> ToolOutcome:
    product = product_service.get_product(db, shop_id=ctx.shop_id, product_id=args.product_id)
    available = product.stock_quantity >= args.quantity
    data = {
        "product_id": product.id,
        "name": product.name,
        "requested": args.quantity,
        "stock_quantity": product.stock_quantity,
        "available": available,
        "shortfall": max(0, args.quantity - product.stock_quantity),
    }
    summary = (
        f"{product.name}: {product.stock_quantity} in stock, {args.quantity} requested"
        + ("" if available else f" ({data['shortfall']} short)")
    )
    return ToolOutcome.success(data, summary)


@tool("get_product", ProductInput, description="Get one product with stock and price")
def get_product(ctx, db: Session, args: ProductInput) -> ToolOutcome:
    product = product_service.get_product(db, shop_id=ctx.shop_id, product_id=args.product_id)
    return ToolOutcome.success(
        {"product": _product_row(product)}, f"{product.name}: {product.stock_quantity} in stock"
    )


@tool(
    "create_order_draft",
    CreateDraftInput,
    description="Create a draft order. Totals are computed by the business service.",
    kind="write",
)
def create_order_draft(ctx, db: Session, args: CreateDraftInput) -> ToolOutcome:
    payload = OrderCreate(
        customer_id=args.customer_id,
        items=[OrderItemCreate(product_id=item.product_id, quantity=item.quantity) for item in args.items],
        discount=args.discount,
        payment_type=args.payment_type,
        notes=args.notes,
        idempotency_key=args.idempotency_key,
    )
    from app.models import User

    user = db.get(User, ctx.user_id)
    if user is None:  # checked by the registry; defensive
        return ToolOutcome.failure("inactive_user", "Your session is no longer valid")

    order = order_service.create_order(db, user=user, payload=payload)
    data = {
        "order_id": order.id,
        "order_number": order.order_number,
        "status": order.status.value,
        "subtotal": str(order.subtotal),
        "discount": str(order.discount),
        "total": str(order.total),
        "payment_type": order.payment_type.value,
        "customer_id": order.customer_id,
        "items": [
            {
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "line_total": str(item.line_total),
            }
            for item in order.items
        ],
    }
    return ToolOutcome.success(
        data, f"Draft {order.order_number} created for {order.total} (status {order.status.value})"
    )


@tool("get_customer_orders", CustomerListInput, description="List a customer's recent orders")
def get_customer_orders(ctx, db: Session, args: CustomerListInput) -> ToolOutcome:
    customer_service.get_customer(db, shop_id=ctx.shop_id, customer_id=args.customer_id)
    orders, total = order_service.list_orders(
        db, shop_id=ctx.shop_id, customer_id=args.customer_id, limit=args.limit
    )
    rows = [
        {
            "order_id": order.id,
            "order_number": order.order_number,
            "status": order.status.value,
            "total": str(order.total),
            "payment_type": order.payment_type.value,
            "created_at": order.created_at.isoformat(),
        }
        for order in orders
    ]
    return ToolOutcome.success(
        {"orders": rows, "total": total}, f"{len(rows)} order(s) for customer {args.customer_id}"
    )


@tool("find_order", OrderReferenceInput, description="Find an order by id or ORD-xxxxx number")
def find_order(ctx, db: Session, args: OrderReferenceInput) -> ToolOutcome:
    order = order_service.find_order(db, shop_id=ctx.shop_id, reference=args.reference)
    data = {
        "order_id": order.id,
        "order_number": order.order_number,
        "status": order.status.value,
        "payment_type": order.payment_type.value,
        "subtotal": str(order.subtotal),
        "discount": str(order.discount),
        "total": str(order.total),
        "customer_id": order.customer_id,
        "items": [
            {
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
            }
            for item in order.items
        ],
    }
    return ToolOutcome.success(
        data, f"{order.order_number}: {order.status.value}, total {order.total}"
    )
