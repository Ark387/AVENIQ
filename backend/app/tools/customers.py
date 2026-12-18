from __future__ import annotations

from sqlalchemy.orm import Session

from app.services import customers as customer_service
from app.tools.registry import tool
from app.tools.schemas import SearchInput, ToolOutcome


@tool("search_customers", SearchInput, description="Search customers by name or phone")
def search_customers(ctx, db: Session, args: SearchInput) -> ToolOutcome:
    rows = customer_service.list_customers(db, shop_id=ctx.shop_id, query=args.query)[:8]
    customers = [
        {
            "customer_id": row["id"],
            "name": row["name"],
            "phone": row["phone"],
            "balance": str(row["balance"]),
        }
        for row in rows
    ]
    return ToolOutcome.success(
        {"customers": customers},
        f"{len(customers)} customer match(es)",
    )
