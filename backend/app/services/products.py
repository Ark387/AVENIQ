"""Product and category services.

Prices are always read from the database, never trusted from a client.
Stock quantity is changed only through inventory adjustments or order flows,
never through a product PATCH.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.money import money
from app.core.permissions import require_owner
from app.models import Category, Product, User
from app.schemas.catalog import ProductCreate, ProductUpdate
from app.services import audit


def _category_name(db: Session, category_id: int | None) -> str | None:
    if category_id is None:
        return None
    category = db.get(Category, category_id)
    return category.name if category else None


def product_payload(db: Session, product: Product) -> dict:
    return {
        "id": product.id,
        "shop_id": product.shop_id,
        "category_id": product.category_id,
        "category_name": _category_name(db, product.category_id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "price": product.price,
        "cost_price": product.cost_price,
        "stock_quantity": product.stock_quantity,
        "reorder_level": product.reorder_level,
        "unit": product.unit,
        "is_active": product.is_active,
        "is_low_stock": product.is_low_stock,
        "stock_status": product.stock_status,
        "version": product.version,
        "created_at": product.created_at,
    }


def list_categories(db: Session, shop_id: int) -> list[Category]:
    return list(db.scalars(select(Category).where(Category.shop_id == shop_id).order_by(Category.name)))


def create_category(db: Session, *, user: User, name: str, description: str | None) -> Category:
    require_owner(user.role, action="manage categories")
    clean = name.strip()
    existing = db.scalar(
        select(Category).where(Category.shop_id == user.shop_id, func.lower(Category.name) == clean.lower())
    )
    if existing is not None:
        raise ConflictError("A category with this name already exists", code="duplicate_category")
    category = Category(shop_id=user.shop_id, name=clean, description=description)
    db.add(category)
    audit.record(db, user=user, action="CATEGORY_CREATE", entity_type="category", after={"name": clean})
    db.commit()
    db.refresh(category)
    return category


def get_category(db: Session, *, shop_id: int, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None or category.shop_id != shop_id:
        raise NotFoundError("Category not found", code="category_not_found")
    return category


def list_products(
    db: Session,
    *,
    shop_id: int,
    query: str | None = None,
    category_id: int | None = None,
    include_inactive: bool = False,
    low_stock_only: bool = False,
) -> list[Product]:
    stmt = select(Product).where(Product.shop_id == shop_id)
    if not include_inactive:
        stmt = stmt.where(Product.is_active.is_(True))
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if low_stock_only:
        stmt = stmt.where(Product.stock_quantity <= Product.reorder_level)
    if query:
        needle = f"%{query.strip().lower()}%"
        stmt = stmt.where(
            func.lower(Product.name).like(needle) | func.lower(Product.sku).like(needle)
        )
    return list(db.scalars(stmt.order_by(Product.name)))


def get_product(db: Session, *, shop_id: int, product_id: int, include_inactive: bool = True) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.shop_id != shop_id:
        raise NotFoundError("Product not found", code="product_not_found")
    if not include_inactive and not product.is_active:
        raise NotFoundError("Product not found", code="product_not_found")
    return product


def _validate_category(db: Session, *, shop_id: int, category_id: int | None) -> None:
    if category_id is None:
        return
    category = db.get(Category, category_id)
    if category is None or category.shop_id != shop_id:
        raise NotFoundError("Category not found", code="category_not_found")


def create_product(db: Session, *, user: User, payload: ProductCreate) -> Product:
    require_owner(user.role, action="manage products")
    _validate_category(db, shop_id=user.shop_id, category_id=payload.category_id)
    sku = payload.sku.strip().upper()
    duplicate = db.scalar(select(Product).where(Product.shop_id == user.shop_id, Product.sku == sku))
    if duplicate is not None:
        raise ConflictError("This SKU is already used in your shop", code="duplicate_sku")

    product = Product(
        shop_id=user.shop_id,
        category_id=payload.category_id,
        sku=sku,
        name=payload.name.strip(),
        description=payload.description,
        price=money(payload.price),
        cost_price=money(payload.cost_price),
        stock_quantity=payload.stock_quantity,
        reorder_level=payload.reorder_level,
        unit=payload.unit.strip(),
        is_active=payload.is_active,
    )
    db.add(product)
    db.flush()
    audit.record(
        db,
        user=user,
        action="PRODUCT_CREATE",
        entity_type="product",
        entity_id=product.id,
        after={"sku": sku, "name": product.name, "price": str(product.price)},
    )
    db.commit()
    db.refresh(product)
    return product


def update_product(db: Session, *, user: User, product_id: int, payload: ProductUpdate) -> Product:
    require_owner(user.role, action="manage products")
    product = get_product(db, shop_id=user.shop_id, product_id=product_id)
    changes = payload.model_dump(exclude_unset=True)

    if "category_id" in changes:
        _validate_category(db, shop_id=user.shop_id, category_id=changes["category_id"])
    if "sku" in changes and changes["sku"] is not None:
        sku = str(changes["sku"]).strip().upper()
        duplicate = db.scalar(
            select(Product).where(
                Product.shop_id == user.shop_id, Product.sku == sku, Product.id != product.id
            )
        )
        if duplicate is not None:
            raise ConflictError("This SKU is already used in your shop", code="duplicate_sku")
        changes["sku"] = sku
    for price_field in ("price", "cost_price"):
        if changes.get(price_field) is not None:
            changes[price_field] = money(changes[price_field])

    before = {key: getattr(product, key) for key in changes}
    for key, value in changes.items():
        setattr(product, key, value)
    audit.record(
        db,
        user=user,
        action="PRODUCT_UPDATE",
        entity_type="product",
        entity_id=product.id,
        before={k: str(v) for k, v in before.items()},
        after={k: str(v) for k, v in changes.items()},
    )
    db.commit()
    db.refresh(product)
    return product


def archive_product(db: Session, *, user: User, product_id: int) -> Product:
    require_owner(user.role, action="manage products")
    product = get_product(db, shop_id=user.shop_id, product_id=product_id)
    if not product.is_active:
        raise ValidationError("Product is already archived", code="already_archived")
    product.is_active = False
    audit.record(
        db,
        user=user,
        action="PRODUCT_ARCHIVE",
        entity_type="product",
        entity_id=product.id,
        after={"is_active": False},
    )
    db.commit()
    db.refresh(product)
    return product
