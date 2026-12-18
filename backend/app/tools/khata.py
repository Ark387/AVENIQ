from __future__ import annotations

from sqlalchemy.orm import Session

from app.services import customers as customer_service
from app.services import khata as khata_service
from app.tools.registry import tool
from app.tools.schemas import CustomerInput, CustomerListInput, EmptyInput, ToolOutcome


@tool("get_customer_balance", CustomerInput, description="Get a customer's ledger-derived credit balance")
def get_customer_balance(ctx, db: Session, args: CustomerInput) -> ToolOutcome:
    customer = customer_service.get_customer(db, shop_id=ctx.shop_id, customer_id=args.customer_id)
    debit, credit, balance = khata_service.customer_balance(
        db, shop_id=ctx.shop_id, customer_id=args.customer_id
    )
    return ToolOutcome.success(
        {
            "customer_id": customer.id,
            "customer_name": customer.name,
            "balance": str(balance),
            "total_debit": str(debit),
            "total_credit": str(credit),
        },
        f"{customer.name} owes {balance}",
    )


@tool("get_customer_transactions", CustomerListInput, description="List a customer's ledger entries")
def get_customer_transactions(ctx, db: Session, args: CustomerListInput) -> ToolOutcome:
    customer = customer_service.get_customer(db, shop_id=ctx.shop_id, customer_id=args.customer_id)
    entries = khata_service.list_transactions(
        db, shop_id=ctx.shop_id, customer_id=args.customer_id, limit=args.limit
    )
    rows = [
        {
            "entry_id": entry.id,
            "entry_type": entry.entry_type.value,
            "source": entry.source.value,
            "amount": str(entry.amount),
            "description": entry.description,
            "created_at": entry.created_at.isoformat(),
        }
        for entry in entries
    ]
    return ToolOutcome.success(
        {"customer_id": customer.id, "customer_name": customer.name, "transactions": rows},
        f"{len(rows)} ledger entr(ies) for {customer.name}",
    )


@tool("get_khata_summary", EmptyInput, description="Shop-wide outstanding credit summary")
def get_khata_summary(ctx, db: Session, args: EmptyInput) -> ToolOutcome:
    data = khata_service.summary(db, shop_id=ctx.shop_id)
    payload = {
        "outstanding_total": str(data["outstanding_total"]),
        "payments_today": str(data["payments_today"]),
        "customers_with_balance": data["customers_with_balance"],
        "customers": [
            {
                "customer_id": row["customer_id"],
                "customer_name": row["customer_name"],
                "balance": str(row["balance"]),
            }
            for row in data["customers"][:5]
        ],
    }
    return ToolOutcome.success(
        payload,
        f"Outstanding credit {payload['outstanding_total']} across "
        f"{payload['customers_with_balance']} customer(s)",
    )
