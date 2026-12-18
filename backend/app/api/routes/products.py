from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.catalog import CategoryCreate, CategoryOut, ProductCreate, ProductOut, ProductUpdate
from app.services import products as product_service

router = APIRouter(prefix="/products", tags=["products"])
categories_router = APIRouter(prefix="/categories", tags=["products"])


def _out(db: Session, product) -> ProductOut:
    return ProductOut.model_validate(product_service.product_payload(db, product))


@router.get("", response_model=list[ProductOut])
def list_products(
    q: str | None = Query(default=None, max_length=80),
    category_id: int | None = None,
    include_inactive: bool = False,
    low_stock: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProductOut]:
    rows = product_service.list_products(
        db,
        shop_id=user.shop_id,
        query=q,
        category_id=category_id,
        include_inactive=include_inactive,
        low_stock_only=low_stock,
    )
    return [_out(db, product) for product in rows]


@router.get("/low-stock", response_model=list[ProductOut])
def low_stock_products(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ProductOut]:
    rows = product_service.list_products(db, shop_id=user.shop_id, low_stock_only=True)
    return [_out(db, product) for product in rows]


@router.post("", response_model=ProductOut, status_code=201)
def create_product(
    payload: ProductCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ProductOut:
    product = product_service.create_product(db, user=user, payload=payload)
    return _out(db, product)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ProductOut:
    product = product_service.get_product(db, shop_id=user.shop_id, product_id=product_id)
    return _out(db, product)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductOut:
    product = product_service.update_product(db, user=user, product_id=product_id, payload=payload)
    return _out(db, product)


@router.delete("/{product_id}", response_model=ProductOut)
def archive_product(
    product_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ProductOut:
    product = product_service.archive_product(db, user=user, product_id=product_id)
    return _out(db, product)


@categories_router.get("", response_model=list[CategoryOut])
def list_categories(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[CategoryOut]:
    return [
        CategoryOut.model_validate(category)
        for category in product_service.list_categories(db, user.shop_id)
    ]


@categories_router.post("", response_model=CategoryOut, status_code=201)
def create_category(
    payload: CategoryCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryOut:
    category = product_service.create_category(
        db, user=user, name=payload.name, description=payload.description
    )
    return CategoryOut.model_validate(category)
