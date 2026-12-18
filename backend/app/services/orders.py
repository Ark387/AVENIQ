"""Order lifecycle.

DRAFT -> PENDING_APPROVAL -> APPROVED -> COMPLETED, with CANCELLED reachable
from any state. Money is computed here from database prices only. Stock is
deducted exactly once, atomically, at completion. A credit sale writes one
DEBIT ledger entry at completion; cancelling a completed order writes a
reversing CREDIT entry and returns the stock.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.money import ZERO, money
from app.core.permissions import require_owner
from app.db.base import utcnow
from app.models import (
    Customer,
    LedgerEntry,
    LedgerEntryType,
    LedgerSource,
    Order,
    OrderItem,
    OrderStatus,
    PaymentType,
    Product,
    StockMovement,
    StockMovementType,
    User,
)
from app.schemas.order import OrderCreate
from app.services import audit


def _next_order_number(db: Session, shop_id: int) -> str:
    count = db.scalar(select(func.count()).select_from(Order).where(Order.shop_id == shop_id)) or 0
    sequence = int(count) + 1
    while db.scalar(
        select(Order.id).where(Order.shop_id == shop_id, Order.order_number == f"ORD-{sequence:05d}")
    ):
        sequence += 1
    return f"ORD-{sequence:05d}"


def get_order(db: Session, *, shop_id: int, order_id: int) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id, Order.shop_id == shop_id))
    if order is None:
        raise NotFoundError("Order not found", code="order_not_found")
    return order


def find_order(db: Session, *, shop_id: int, reference: str) -> Order:
    """Look an order up by numeric id or by its ORD-xxxxx number."""
    cleaned = reference.strip()
    if cleaned.upper().startswith("ORD-"):
        order = db.scalar(
            select(Order).where(
                Order.shop_id == shop_id, Order.order_number == cleaned.upper()
            )
        )
    else:
        try:
            order = db.scalar(
                select(Order).where(Order.shop_id == shop_id, Order.id == int(cleaned))
            )
        except ValueError:
            order = None
    if order is None:
        raise NotFoundError("Order not found", code="order_not_found")
    return order


def create_order(db: Session, *, user: User, payload: OrderCreate) -> Order:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Order).where(
                Order.shop_id == user.shop_id, Order.idempotency_key == payload.idempotency_key
            )
        )
        if existing is not None:
            return existing

    customer: Customer | None = None
    if payload.customer_id is not None:
        customer = db.get(Customer, payload.customer_id)
        if customer is None or customer.shop_id != user.shop_id:
            raise NotFoundError("Customer not found", code="customer_not_found")
    elif payload.payment_type == PaymentType.CREDIT:
        raise ValidationError("Credit orders require a customer", code="credit_requires_customer")

    merged: dict[int, int] = {}
    for item in payload.items:
        merged[item.product_id] = merged.get(item.product_id, 0) + item.quantity

    products = {
        product.id: product
        for product in db.scalars(
            select(Product).where(Product.shop_id == user.shop_id, Product.id.in_(merged.keys()))
        )
    }
    missing = set(merged) - set(products)
    if missing:
        raise NotFoundError(
            f"Product not found in this shop: {sorted(missing)}", code="product_not_found"
        )

    order = Order(
        shop_id=user.shop_id,
        customer_id=customer.id if customer else None,
        order_number=_next_order_number(db, user.shop_id),
        subtotal=ZERO,
        discount=ZERO,
        total=ZERO,
        status=OrderStatus.DRAFT,
        payment_type=payload.payment_type,
        idempotency_key=payload.idempotency_key,
        notes=payload.notes,
        created_by=user.id,
    )

    subtotal = ZERO
    for product_id, quantity in merged.items():
        product = products[product_id]
        if not product.is_active:
            raise ValidationError(f"{product.name} is archived and cannot be sold", code="product_archived")
        unit_price = money(product.price)
        line_total = money(unit_price * quantity)
        subtotal += line_total
        order.items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    subtotal = money(subtotal)
    discount = money(payload.discount)
    if discount > subtotal:
        raise ValidationError("Discount cannot exceed the subtotal", code="invalid_discount")
    total = money(subtotal - discount)
    if total <= ZERO:
        raise ValidationError("Order total must be greater than zero", code="invalid_total")

    order.subtotal = subtotal
    order.discount = discount
    order.total = total

    db.add(order)
    db.flush()
    audit.record(
        db,
        user=user,
        action="ORDER_CREATE",
        entity_type="order",
        entity_id=order.id,
        after={
            "order_number": order.order_number,
            "total": str(order.total),
            "payment_type": order.payment_type.value,
        },
    )
    db.commit()
    db.refresh(order)
    return order


def list_orders(
    db: Session,
    *,
    shop_id: int,
    status: OrderStatus | None = None,
    customer_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Order], int]:
    filters = [Order.shop_id == shop_id]
    if status is not None:
        filters.append(Order.status == status)
    if customer_id is not None:
        filters.append(Order.customer_id == customer_id)
    total = db.scalar(select(func.count()).select_from(Order).where(*filters)) or 0
    orders = list(
        db.scalars(
            select(Order)
            .where(*filters)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return orders, int(total)


def order_payload(db: Session, order: Order) -> dict:
    customer = db.get(Customer, order.customer_id) if order.customer_id else None
    return {
        "id": order.id,
        "order_number": order.order_number,
        "customer_id": order.customer_id,
        "customer_name": customer.name if customer else None,
        "subtotal": order.subtotal,
        "discount": order.discount,
        "total": order.total,
        "status": order.status,
        "payment_type": order.payment_type,
        "notes": order.notes,
        "created_by": order.created_by,
        "approved_by": order.approved_by,
        "created_at": order.created_at,
        "approved_at": order.approved_at,
        "completed_at": order.completed_at,
        "cancelled_at": order.cancelled_at,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            }
            for item in order.items
        ],
    }


def submit_order(db: Session, *, user: User, order_id: int) -> Order:
    order = get_order(db, shop_id=user.shop_id, order_id=order_id)
    if order.status == OrderStatus.PENDING_APPROVAL:
        return order
    if order.status != OrderStatus.DRAFT:
        raise ConflictError(
            f"Only draft orders can be submitted for approval (current: {order.status.value})",
            code="invalid_status",
        )
    order.status = OrderStatus.PENDING_APPROVAL
    audit.record(
        db, user=user, action="ORDER_SUBMIT", entity_type="order", entity_id=order.id, after={"status": "PENDING_APPROVAL"}
    )
    db.commit()
    db.refresh(order)
    return order


def approve_order(db: Session, *, user: User, order_id: int) -> Order:
    require_owner(user.role, action="approve orders")
    order = get_order(db, shop_id=user.shop_id, order_id=order_id)
    if order.status == OrderStatus.APPROVED:
        return order
    if order.status != OrderStatus.PENDING_APPROVAL:
        raise ConflictError(
            f"Only orders awaiting approval can be approved (current: {order.status.value})",
            code="invalid_status",
        )
    order.status = OrderStatus.APPROVED
    order.approved_by = user.id
    order.approved_at = utcnow()
    audit.record(
        db, user=user, action="ORDER_APPROVE", entity_type="order", entity_id=order.id, after={"status": "APPROVED"}
    )
    db.commit()
    db.refresh(order)
    return order


def complete_order(db: Session, *, user: User, order_id: int) -> Order:
    require_owner(user.role, action="complete orders")
    order = get_order(db, shop_id=user.shop_id, order_id=order_id)

    # Idempotent: completing twice must never deduct stock twice.
    if order.status == OrderStatus.COMPLETED:
        return order
    if order.status == OrderStatus.CANCELLED:
        raise ConflictError("Cancelled orders cannot be completed", code="invalid_status")
    if order.status != OrderStatus.APPROVED:
        raise ConflictError(
            f"Order must be approved before completion (current: {order.status.value})",
            code="invalid_status",
        )

    for item in order.items:
        result = db.execute(
            update(Product)
            .where(
                Product.id == item.product_id,
                Product.shop_id == user.shop_id,
                Product.stock_quantity >= item.quantity,
            )
            .values(
                stock_quantity=Product.stock_quantity - item.quantity,
                version=Product.version + 1,
            )
        )
        if result.rowcount != 1:
            db.rollback()
            raise ConflictError(
                f"Insufficient stock for {item.product_name}", code="insufficient_stock"
            )
        db.add(
            StockMovement(
                shop_id=user.shop_id,
                product_id=item.product_id,
                movement_type=StockMovementType.OUT,
                quantity=-item.quantity,
                reference_type="ORDER",
                reference_id=order.id,
                note=f"Sold on {order.order_number}",
                created_by=user.id,
            )
        )

    if order.payment_type == PaymentType.CREDIT and order.customer_id is not None:
        already_booked = db.scalar(
            select(LedgerEntry.id).where(
                LedgerEntry.order_id == order.id, LedgerEntry.source == LedgerSource.SALE
            )
        )
        if already_booked is None:
            db.add(
                LedgerEntry(
                    shop_id=user.shop_id,
                    customer_id=order.customer_id,
                    order_id=order.id,
                    entry_type=LedgerEntryType.DEBIT,
                    source=LedgerSource.SALE,
                    amount=order.total,
                    description=f"Credit sale {order.order_number}",
                    reference=order.order_number,
                    created_by=user.id,
                    approved_by=user.id,
                )
            )

    order.status = OrderStatus.COMPLETED
    order.completed_at = utcnow()
    order.approved_by = order.approved_by or user.id
    audit.record(
        db,
        user=user,
        action="ORDER_COMPLETE",
        entity_type="order",
        entity_id=order.id,
        after={"status": "COMPLETED", "total": str(order.total)},
    )
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, *, user: User, order_id: int) -> Order:
    require_owner(user.role, action="cancel orders")
    order = get_order(db, shop_id=user.shop_id, order_id=order_id)
    if order.status == OrderStatus.CANCELLED:
        return order

    was_completed = order.status == OrderStatus.COMPLETED
    if was_completed:
        for item in order.items:
            db.execute(
                update(Product)
                .where(Product.id == item.product_id, Product.shop_id == user.shop_id)
                .values(
                    stock_quantity=Product.stock_quantity + item.quantity,
                    version=Product.version + 1,
                )
            )
            db.add(
                StockMovement(
                    shop_id=user.shop_id,
                    product_id=item.product_id,
                    movement_type=StockMovementType.IN,
                    quantity=item.quantity,
                    reference_type="ORDER_REVERSAL",
                    reference_id=order.id,
                    note=f"Cancellation of {order.order_number}",
                    created_by=user.id,
                )
            )
        sale_entry = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.order_id == order.id,
                LedgerEntry.source == LedgerSource.SALE,
                LedgerEntry.entry_type == LedgerEntryType.DEBIT,
            )
        )
        reversal_exists = db.scalar(
            select(LedgerEntry.id).where(
                LedgerEntry.order_id == order.id, LedgerEntry.source == LedgerSource.REVERSAL
            )
        )
        if sale_entry is not None and reversal_exists is None:
            db.add(
                LedgerEntry(
                    shop_id=user.shop_id,
                    customer_id=order.customer_id,
                    order_id=order.id,
                    entry_type=LedgerEntryType.CREDIT,
                    source=LedgerSource.REVERSAL,
                    amount=sale_entry.amount,
                    description=f"Reversal of cancelled order {order.order_number}",
                    reference=order.order_number,
                    created_by=user.id,
                    approved_by=user.id,
                )
            )
        order.reversed_at = utcnow()

    order.status = OrderStatus.CANCELLED
    order.cancelled_at = utcnow()
    audit.record(
        db,
        user=user,
        action="ORDER_CANCEL",
        entity_type="order",
        entity_id=order.id,
        after={"status": "CANCELLED", "reversed_completed_sale": was_completed},
    )
    db.commit()
    db.refresh(order)
    return order


def totals_by_payment_type(db: Session, *, shop_id: int, start, end) -> dict[str, Decimal]:
    rows = db.execute(
        select(Order.payment_type, func.coalesce(func.sum(Order.total), 0))
        .where(
            Order.shop_id == shop_id,
            Order.status == OrderStatus.COMPLETED,
            Order.completed_at >= start,
            Order.completed_at < end,
        )
        .group_by(Order.payment_type)
    ).all()
    result = {"CASH": ZERO, "CREDIT": ZERO}
    for payment_type, total in rows:
        key = payment_type.value if hasattr(payment_type, "value") else str(payment_type)
        result[key] = money(total)
    return result
