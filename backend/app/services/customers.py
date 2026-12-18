"""Customer services, including ledger-derived balances."""

from __future__ import annotations

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.money import as_decimal
from app.models import Customer, LedgerEntry, LedgerEntryType, Order, User
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.services import audit


def balance_expression():
    """SQL expression: DEBIT adds to the balance, CREDIT reduces it."""
    return func.coalesce(
        func.sum(
            case(
                (LedgerEntry.entry_type == LedgerEntryType.DEBIT, LedgerEntry.amount),
                else_=-LedgerEntry.amount,
            )
        ),
        0,
    )


def balances_by_customer(db: Session, shop_id: int) -> dict[int, object]:
    rows = db.execute(
        select(LedgerEntry.customer_id, balance_expression())
        .where(LedgerEntry.shop_id == shop_id)
        .group_by(LedgerEntry.customer_id)
    ).all()
    return {customer_id: as_decimal(balance) for customer_id, balance in rows}


def get_customer(db: Session, *, shop_id: int, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.shop_id != shop_id:
        raise NotFoundError("Customer not found", code="customer_not_found")
    return customer


def list_customers(db: Session, *, shop_id: int, query: str | None = None) -> list[dict]:
    stmt = select(Customer).where(Customer.shop_id == shop_id)
    if query:
        needle = f"%{query.strip().lower()}%"
        stmt = stmt.where(
            func.lower(Customer.name).like(needle) | func.lower(Customer.phone).like(needle)
        )
    customers = list(db.scalars(stmt.order_by(Customer.name)))
    balances = balances_by_customer(db, shop_id)
    order_counts = dict(
        db.execute(
            select(Order.customer_id, func.count(Order.id))
            .where(Order.shop_id == shop_id, Order.customer_id.is_not(None))
            .group_by(Order.customer_id)
        ).all()
    )
    return [
        {
            "id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "address": customer.address,
            "notes": customer.notes,
            "created_at": customer.created_at,
            "balance": balances.get(customer.id, as_decimal(0)),
            "orders_count": int(order_counts.get(customer.id, 0)),
        }
        for customer in customers
    ]


def customer_overview(db: Session, *, shop_id: int, customer_id: int) -> dict:
    customer = get_customer(db, shop_id=shop_id, customer_id=customer_id)
    balances = balances_by_customer(db, shop_id)
    orders_count = db.scalar(
        select(func.count(Order.id)).where(Order.shop_id == shop_id, Order.customer_id == customer_id)
    )
    return {
        "id": customer.id,
        "name": customer.name,
        "phone": customer.phone,
        "address": customer.address,
        "notes": customer.notes,
        "created_at": customer.created_at,
        "balance": balances.get(customer.id, as_decimal(0)),
        "orders_count": int(orders_count or 0),
    }


def create_customer(db: Session, *, user: User, payload: CustomerCreate) -> Customer:
    phone = payload.phone.strip()
    duplicate = db.scalar(
        select(Customer).where(Customer.shop_id == user.shop_id, Customer.phone == phone)
    )
    if duplicate is not None:
        raise ConflictError("A customer with this phone already exists", code="duplicate_phone")
    customer = Customer(
        shop_id=user.shop_id,
        name=payload.name.strip(),
        phone=phone,
        address=payload.address,
        notes=payload.notes,
    )
    db.add(customer)
    db.flush()
    audit.record(
        db,
        user=user,
        action="CUSTOMER_CREATE",
        entity_type="customer",
        entity_id=customer.id,
        after={"name": customer.name, "phone": customer.phone},
    )
    db.commit()
    db.refresh(customer)
    return customer


def update_customer(db: Session, *, user: User, customer_id: int, payload: CustomerUpdate) -> Customer:
    customer = get_customer(db, shop_id=user.shop_id, customer_id=customer_id)
    changes = payload.model_dump(exclude_unset=True)
    if "phone" in changes and changes["phone"] is not None:
        phone = str(changes["phone"]).strip()
        duplicate = db.scalar(
            select(Customer).where(
                Customer.shop_id == user.shop_id,
                Customer.phone == phone,
                Customer.id != customer.id,
            )
        )
        if duplicate is not None:
            raise ConflictError("A customer with this phone already exists", code="duplicate_phone")
        changes["phone"] = phone
    before = {key: getattr(customer, key) for key in changes}
    for key, value in changes.items():
        setattr(customer, key, value)
    audit.record(
        db,
        user=user,
        action="CUSTOMER_UPDATE",
        entity_type="customer",
        entity_id=customer.id,
        before={k: str(v) for k, v in before.items()},
        after={k: str(v) for k, v in changes.items()},
    )
    db.commit()
    db.refresh(customer)
    return customer
