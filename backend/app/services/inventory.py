"""Inventory services: stock reads, adjustments and movement history."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.money import as_decimal
from app.core.permissions import require_owner
from app.models import Category, Product, StockMovement, StockMovementType, User
from app.services import audit
from app.services.products import get_product


def suggested_reorder_quantity(stock_quantity: int, reorder_level: int) -> int:
    """Simple, explainable replenishment target: 2x the reorder level."""
    target = max(reorder_level * 2, reorder_level + 5)
    return max(0, target - stock_quantity)


def _row(db: Session, product: Product, category_name: str | None = None) -> dict:
    return {
        "product_id": product.id,
        "sku": product.sku,
        "name": product.name,
        "category_name": category_name,
        "stock_quantity": product.stock_quantity,
        "reorder_level": product.reorder_level,
        "unit": product.unit,
        "price": product.price,
        "stock_status": product.stock_status,
        "suggested_reorder_quantity": suggested_reorder_quantity(
            product.stock_quantity, product.reorder_level
        ),
    }


def list_inventory(
    db: Session, *, shop_id: int, query: str | None = None, low_stock_only: bool = False
) -> list[dict]:
    stmt = select(Product).where(Product.shop_id == shop_id, Product.is_active.is_(True))
    if low_stock_only:
        stmt = stmt.where(Product.stock_quantity <= Product.reorder_level)
    if query:
        needle = f"%{query.strip().lower()}%"
        # A product name, an SKU or a category name all narrow the list.
        matching_categories = select(Category.id).where(func.lower(Category.name).like(needle))
        stmt = stmt.where(
            or_(
                func.lower(Product.name).like(needle),
                func.lower(Product.sku).like(needle),
                Product.category_id.in_(matching_categories),
            )
        )
    products = list(db.scalars(stmt.order_by(Product.stock_quantity, Product.name)))

    category_ids = {product.category_id for product in products if product.category_id is not None}
    names = (
        dict(db.execute(select(Category.id, Category.name).where(Category.id.in_(category_ids))).all())
        if category_ids
        else {}
    )
    return [_row(db, product, names.get(product.category_id)) for product in products]


def adjust_stock(
    db: Session, *, user: User, product_id: int, quantity: int, reason: str
) -> tuple[Product, StockMovement]:
    """Owner-only signed stock correction, recorded as a movement."""
    require_owner(user.role, action="adjust stock")
    if quantity == 0:
        raise ValidationError("Adjustment quantity cannot be zero", code="invalid_quantity")
    product = get_product(db, shop_id=user.shop_id, product_id=product_id)

    if quantity > 0:
        result = db.execute(
            update(Product)
            .where(Product.id == product.id, Product.shop_id == user.shop_id)
            .values(stock_quantity=Product.stock_quantity + quantity, version=Product.version + 1)
        )
    else:
        result = db.execute(
            update(Product)
            .where(
                Product.id == product.id,
                Product.shop_id == user.shop_id,
                Product.stock_quantity >= -quantity,
            )
            .values(stock_quantity=Product.stock_quantity + quantity, version=Product.version + 1)
        )
    if result.rowcount != 1:
        db.rollback()
        raise ConflictError("Adjustment would make stock negative", code="insufficient_stock")

    movement = StockMovement(
        shop_id=user.shop_id,
        product_id=product.id,
        movement_type=StockMovementType.ADJUSTMENT,
        quantity=quantity,
        reference_type="ADJUSTMENT",
        note=reason.strip(),
        created_by=user.id,
    )
    db.add(movement)
    audit.record(
        db,
        user=user,
        action="STOCK_ADJUST",
        entity_type="product",
        entity_id=product.id,
        before={"stock_quantity": product.stock_quantity},
        after={"stock_quantity": product.stock_quantity + quantity, "reason": reason},
    )
    db.commit()
    db.refresh(product)
    db.refresh(movement)
    return product, movement


def list_movements(
    db: Session, *, shop_id: int, product_id: int | None = None, limit: int = 50
) -> list[dict]:
    stmt = select(StockMovement).where(StockMovement.shop_id == shop_id)
    if product_id is not None:
        stmt = stmt.where(StockMovement.product_id == product_id)
    movements = list(db.scalars(stmt.order_by(StockMovement.created_at.desc(), StockMovement.id.desc()).limit(limit)))

    names: dict[int, str] = {}
    if movements:
        ids = {movement.product_id for movement in movements}
        names = dict(db.execute(select(Product.id, Product.name).where(Product.id.in_(ids))).all())

    return [
        {
            "id": movement.id,
            "product_id": movement.product_id,
            "product_name": names.get(movement.product_id, "Unknown product"),
            "movement_type": movement.movement_type,
            "quantity": movement.quantity,
            "reference_type": movement.reference_type,
            "reference_id": movement.reference_id,
            "note": movement.note,
            "created_at": movement.created_at,
        }
        for movement in movements
    ]


def inventory_value(db: Session, *, shop_id: int) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(Product.stock_quantity * Product.cost_price), 0)).where(
            Product.shop_id == shop_id, Product.is_active.is_(True)
        )
    )
    return as_decimal(total)


def counts(db: Session, *, shop_id: int) -> tuple[int, int]:
    low = db.scalar(
        select(func.count(Product.id)).where(
            Product.shop_id == shop_id,
            Product.is_active.is_(True),
            Product.stock_quantity <= Product.reorder_level,
            Product.stock_quantity > 0,
        )
    )
    out = db.scalar(
        select(func.count(Product.id)).where(
            Product.shop_id == shop_id, Product.is_active.is_(True), Product.stock_quantity <= 0
        )
    )
    return int(low or 0), int(out or 0)
