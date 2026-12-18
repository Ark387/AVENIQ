"""Synthetic demo data for AVENIQ.

All records are fictional and clearly labelled as demo data. No real business
data is imported. The seed is deterministic so the demo scenarios in the
blueprint (§14) reproduce exactly.

Usage:
    .venv/Scripts/python.exe scripts/seed_demo.py           # seed once
    .venv/Scripts/python.exe scripts/seed_demo.py --reset   # drop + reseed
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.money import money  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base, utcnow  # noqa: E402
from app.db.init_db import init_schema  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    AuditLog,
    Category,
    Customer,
    LedgerEntry,
    LedgerEntryType,
    LedgerSource,
    Order,
    OrderItem,
    OrderStatus,
    PaymentType,
    Product,
    Shop,
    StockMovement,
    StockMovementType,
    User,
    UserRole,
)

SHOP_NAME = "AVENIQ Demo Store"
OWNER_EMAIL = "owner@aveniqstore.com"
STAFF_EMAIL = "staff@aveniqstore.com"
OWNER_PASSWORD = "Owner123!"
STAFF_PASSWORD = "Staff123!"

# sku, name, category, price, cost, opening stock, reorder level, unit
PRODUCTS: list[tuple[str, str, str, str, str, int, int, str]] = [
    ("SH-BLS-M", "Blue Oxford Shirt (Medium)", "Shirts", "2450", "1600", 18, 6, "pcs"),
    ("SH-WHT-M", "White Formal Shirt (Medium)", "Shirts", "2450", "1600", 12, 6, "pcs"),
    ("SH-CHK-L", "Check Casual Shirt (Large)", "Shirts", "1990", "1250", 5, 6, "pcs"),
    ("SH-BLK-S", "Black Slim Shirt (Small)", "Shirts", "2690", "1750", 0, 4, "pcs"),
    ("TR-DNM-32", "Denim Jeans 32", "Trousers", "3200", "2100", 14, 5, "pcs"),
    ("TR-CHN-34", "Chino Trousers 34", "Trousers", "2850", "1900", 9, 5, "pcs"),
    ("TR-FRM-32", "Formal Trousers 32", "Trousers", "2650", "1700", 3, 5, "pcs"),
    ("TR-CGO-30", "Cargo Pants 30", "Trousers", "2990", "1950", 11, 4, "pcs"),
    ("FW-SNK-42", "White Sneakers (42)", "Footwear", "4500", "3100", 10, 4, "pcs"),
    ("FW-LOF-41", "Leather Loafers (41)", "Footwear", "5200", "3500", 4, 3, "pcs"),
    ("FW-SND-40", "Casual Sandals (40)", "Footwear", "1450", "900", 22, 8, "pcs"),
    ("FW-BTS-43", "Work Boots (43)", "Footwear", "6100", "4300", 6, 3, "pcs"),
    ("AC-BLT-BRN", "Leather Belt (Brown)", "Accessories", "1200", "700", 25, 8, "pcs"),
    ("AC-WLT-BLK", "Wallet (Black)", "Accessories", "950", "550", 30, 10, "pcs"),
    ("AC-CAP-NVY", "Baseball Cap (Navy)", "Accessories", "750", "400", 16, 6, "pcs"),
    ("AC-SCF-GRY", "Winter Scarf (Grey)", "Accessories", "1100", "650", 2, 6, "pcs"),
    ("EL-CHG-20", "20W Fast Charger", "Electronics", "2400", "1500", 20, 6, "pcs"),
    ("EL-EAR-BAS", "Wired Earphones", "Electronics", "850", "450", 40, 12, "pcs"),
    ("EL-PWB-10", "10000mAh Power Bank", "Electronics", "3800", "2600", 7, 4, "pcs"),
    ("EL-CBL-USBC", "USB-C Cable 1m", "Electronics", "450", "210", 60, 20, "pcs"),
    ("GR-RCE-5", "Basmati Rice 5kg", "Groceries", "1850", "1500", 24, 8, "bag"),
    ("GR-OIL-1", "Cooking Oil 1L", "Groceries", "620", "540", 36, 12, "bottle"),
    ("GR-TEA-500", "Black Tea 500g", "Groceries", "780", "610", 18, 6, "pack"),
    ("GR-SGR-1", "Sugar 1kg", "Groceries", "165", "140", 50, 15, "kg"),
]

# name, phone, address
CUSTOMERS: list[tuple[str, str, str]] = [
    ("Ali Raza", "0300-1234567", "Gulberg, Lahore"),
    ("Ahmed Siddiqui", "0321-2345678", "Clifton, Karachi"),
    ("Fatima Noor", "0333-3456789", "F-10, Islamabad"),
    ("Usman Tariq", "0345-4567890", "Saddar, Rawalpindi"),
    ("Hina Sheikh", "0301-5678901", "D Ground, Faisalabad"),
    ("Bilal Hussain", "0312-6789012", "Cantt, Multan"),
    ("Sana Iqbal", "0334-7890123", "University Road, Peshawar"),
    ("Hamza Malik", "0308-8901234", "Jinnah Road, Quetta"),
]

# number, days_ago, customer, [(sku, qty)], payment, status, discount
ORDERS: list[tuple[str, int, str | None, list[tuple[str, int]], str, OrderStatus, str]] = [
    ("ORD-00001", 6, "Ali Raza", [("SH-BLS-M", 1), ("AC-BLT-BRN", 1)], "CASH", OrderStatus.COMPLETED, "0"),
    ("ORD-00002", 5, "Ahmed Siddiqui", [("TR-DNM-32", 1), ("AC-WLT-BLK", 1)], "CREDIT", OrderStatus.COMPLETED, "0"),
    ("ORD-00003", 4, "Fatima Noor", [("GR-RCE-5", 2), ("GR-OIL-1", 3)], "CASH", OrderStatus.COMPLETED, "0"),
    ("ORD-00004", 3, "Usman Tariq", [("FW-SNK-42", 1), ("AC-CAP-NVY", 1)], "CREDIT", OrderStatus.COMPLETED, "0"),
    ("ORD-00005", 2, "Ali Raza", [("EL-PWB-10", 1), ("EL-CBL-USBC", 2)], "CASH", OrderStatus.COMPLETED, "0"),
    ("ORD-00006", 1, "Hina Sheikh", [("TR-CHN-34", 1), ("FW-LOF-41", 1)], "CASH", OrderStatus.COMPLETED, "250"),
    ("ORD-00007", 0, "Sana Iqbal", [("GR-TEA-500", 2), ("GR-SGR-1", 5)], "CREDIT", OrderStatus.COMPLETED, "0"),
    ("ORD-00008", 0, "Hamza Malik", [("FW-BTS-43", 1)], "CASH", OrderStatus.APPROVED, "0"),
    ("ORD-00009", 0, "Ahmed Siddiqui", [("SH-WHT-M", 2), ("TR-FRM-32", 1)], "CREDIT", OrderStatus.PENDING_APPROVAL, "0"),
    ("ORD-00010", 0, "Fatima Noor", [("EL-EAR-BAS", 2)], "CASH", OrderStatus.DRAFT, "0"),
]

# customer, amount, days_ago, reference
PAYMENTS: list[tuple[str, str, int, str]] = [
    ("Ahmed Siddiqui", "2000", 2, "CASH-2000"),
    ("Usman Tariq", "1250", 1, "BANK-1250"),
    ("Sana Iqbal", "1000", 0, "CASH-1000"),
]


def _at(days_ago: int, hour: int = 10) -> datetime:
    return datetime.combine((utcnow() - timedelta(days=days_ago)).date(), time(hour, 0))


def _add_order(
    db: Session,
    *,
    shop: Shop,
    staff: User,
    owner: User,
    products: dict[str, Product],
    customers: dict[str, Customer],
    number: str,
    days_ago: int,
    customer_name: str | None,
    items: list[tuple[str, int]],
    payment_type: str,
    status: OrderStatus,
    discount: str,
) -> Order:
    created = _at(days_ago)
    customer = customers.get(customer_name) if customer_name else None
    order = Order(
        shop_id=shop.id,
        customer_id=customer.id if customer else None,
        order_number=number,
        subtotal=Decimal("0.00"),
        discount=money(discount),
        total=Decimal("0.00"),
        status=status,
        payment_type=PaymentType(payment_type),
        created_by=staff.id,
        created_at=created,
        updated_at=created,
        notes="Synthetic demo order",
    )

    subtotal = Decimal("0.00")
    for sku, quantity in items:
        product = products[sku]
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
    order.subtotal = subtotal
    order.total = money(subtotal - Decimal(discount))
    db.add(order)
    db.flush()

    if status is OrderStatus.COMPLETED:
        completed_at = created + timedelta(hours=1)
        order.completed_at = completed_at
        order.approved_at = created
        order.approved_by = owner.id
        for item in order.items:
            product = products[
                next(sku for sku, _ in items if products[sku].id == item.product_id)
            ]
            product.stock_quantity -= item.quantity
            db.add(
                StockMovement(
                    shop_id=shop.id,
                    product_id=item.product_id,
                    movement_type=StockMovementType.OUT,
                    quantity=-item.quantity,
                    reference_type="ORDER",
                    reference_id=order.id,
                    note=f"Sold on {order.order_number}",
                    created_by=owner.id,
                    created_at=completed_at,
                )
            )
        if payment_type == "CREDIT" and customer is not None:
            db.add(
                LedgerEntry(
                    shop_id=shop.id,
                    customer_id=customer.id,
                    order_id=order.id,
                    entry_type=LedgerEntryType.DEBIT,
                    source=LedgerSource.SALE,
                    amount=order.total,
                    description=f"Credit sale {order.order_number}",
                    reference=order.order_number,
                    created_by=owner.id,
                    approved_by=owner.id,
                    created_at=completed_at,
                )
            )
        db.add(
            AuditLog(
                shop_id=shop.id,
                user_id=owner.id,
                action="ORDER_COMPLETE",
                entity_type="order",
                entity_id=str(order.id),
                after_json=f'{{"status": "COMPLETED", "total": "{order.total}"}}',
                created_at=completed_at,
            )
        )
    elif status is OrderStatus.APPROVED:
        order.approved_at = created
        order.approved_by = owner.id

    return order


def seed(reset: bool = False) -> bool:
    if reset:
        Base.metadata.drop_all(engine)
        init_schema(engine)
        print("Dropped and recreated the schema.")

    with SessionLocal() as db:
        existing = db.scalar(select(Shop).where(Shop.shop_name == SHOP_NAME))
        if existing is not None:
            print(f"Demo data already present (shop id {existing.id}). Use --reset to reseed.")
            return False

        shop = Shop(shop_name=SHOP_NAME, currency="PKR", timezone="Asia/Karachi")
        db.add(shop)
        db.flush()

        owner = User(
            shop_id=shop.id,
            name="Ayesha Khan",
            email=OWNER_EMAIL,
            password_hash=hash_password(OWNER_PASSWORD),
            role=UserRole.OWNER,
        )
        staff = User(
            shop_id=shop.id,
            name="Bilal Ahmed",
            email=STAFF_EMAIL,
            password_hash=hash_password(STAFF_PASSWORD),
            role=UserRole.STAFF,
        )
        db.add_all([owner, staff])
        db.flush()
        shop.owner_id = owner.id

        categories: dict[str, Category] = {}
        for _sku, _name, category_name, *_rest in PRODUCTS:
            if category_name not in categories:
                category = Category(shop_id=shop.id, name=category_name)
                db.add(category)
                db.flush()
                categories[category_name] = category

        products: dict[str, Product] = {}
        for sku, name, category_name, price, cost, stock, reorder, unit in PRODUCTS:
            product = Product(
                shop_id=shop.id,
                category_id=categories[category_name].id,
                sku=sku,
                name=name,
                price=money(price),
                cost_price=money(cost),
                stock_quantity=stock,
                reorder_level=reorder,
                unit=unit,
            )
            db.add(product)
            products[sku] = product
        db.flush()

        customers: dict[str, Customer] = {}
        for name, phone, address in CUSTOMERS:
            customer = Customer(shop_id=shop.id, name=name, phone=phone, address=address)
            db.add(customer)
            customers[name] = customer
        db.flush()

        for number, days_ago, customer_name, items, payment, status, discount in ORDERS:
            _add_order(
                db,
                shop=shop,
                staff=staff,
                owner=owner,
                products=products,
                customers=customers,
                number=number,
                days_ago=days_ago,
                customer_name=customer_name,
                items=items,
                payment_type=payment,
                status=status,
                discount=discount,
            )

        for customer_name, amount, days_ago, reference in PAYMENTS:
            entry = LedgerEntry(
                shop_id=shop.id,
                customer_id=customers[customer_name].id,
                entry_type=LedgerEntryType.CREDIT,
                source=LedgerSource.PAYMENT,
                amount=money(amount),
                description="Credit payment received",
                reference=reference,
                created_by=owner.id,
                approved_by=owner.id,
                created_at=_at(days_ago, hour=15),
            )
            db.add(entry)
            db.add(
                AuditLog(
                    shop_id=shop.id,
                    user_id=owner.id,
                    action="KHATA_PAYMENT",
                    entity_type="customer",
                    entity_id=str(customers[customer_name].id),
                    after_json=f'{{"amount": "{entry.amount}"}}',
                    created_at=entry.created_at,
                )
            )

        db.commit()

        print("AVENIQ demo data seeded (synthetic records only).")
        print(f"  Shop:   {SHOP_NAME} (id {shop.id})")
        print(f"  Owner:  {OWNER_EMAIL} / {OWNER_PASSWORD}")
        print(f"  Staff:  {STAFF_EMAIL} / {STAFF_PASSWORD}")
        print(f"  {len(products)} products, {len(customers)} customers, {len(ORDERS)} orders")
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic AVENIQ demo data.")
    parser.add_argument("--reset", action="store_true", help="drop all tables and reseed")
    args = parser.parse_args()

    init_schema(engine)
    seed(reset=args.reset)
    engine.dispose()


if __name__ == "__main__":
    main()
