from __future__ import annotations

from sqlalchemy.orm import Session

from app.services import inventory as inventory_service
from app.services import products as product_service
from app.tools.registry import tool
from app.tools.schemas import EmptyInput, InventoryInput, MovementsInput, ProductInput, ToolOutcome


@tool("get_inventory", InventoryInput, description="List products with stock levels and reorder suggestions")
def get_inventory(ctx, db: Session, args: InventoryInput) -> ToolOutcome:
    rows = inventory_service.list_inventory(
        db, shop_id=ctx.shop_id, query=args.query, low_stock_only=args.low_only
    )
    items = [
        {
            "product_id": row["product_id"],
            "sku": row["sku"],
            "name": row["name"],
            "stock_quantity": row["stock_quantity"],
            "reorder_level": row["reorder_level"],
            "stock_status": row["stock_status"],
            "suggested_reorder_quantity": row["suggested_reorder_quantity"],
        }
        for row in rows[:40]
    ]
    return ToolOutcome.success({"products": items}, f"{len(items)} product(s) in inventory")


@tool("get_low_stock_products", EmptyInput, description="List low and out-of-stock products")
def get_low_stock_products(ctx, db: Session, args) -> ToolOutcome:
    rows = inventory_service.list_inventory(db, shop_id=ctx.shop_id, low_stock_only=True)
    items = [
        {
            "product_id": row["product_id"],
            "name": row["name"],
            "sku": row["sku"],
            "stock_quantity": row["stock_quantity"],
            "reorder_level": row["reorder_level"],
            "stock_status": row["stock_status"],
            "suggested_reorder_quantity": row["suggested_reorder_quantity"],
        }
        for row in rows
    ]
    return ToolOutcome.success({"products": items}, f"{len(items)} low-stock product(s)")


@tool("get_stock_movements", MovementsInput, description="Recent stock movements for the shop or one product")
def get_stock_movements(ctx, db: Session, args: MovementsInput) -> ToolOutcome:
    rows = inventory_service.list_movements(
        db, shop_id=ctx.shop_id, product_id=args.product_id, limit=args.limit
    )
    items = [
        {
            "product_name": row["product_name"],
            "movement_type": row["movement_type"].value
            if hasattr(row["movement_type"], "value")
            else str(row["movement_type"]),
            "quantity": row["quantity"],
            "reference_type": row["reference_type"],
            "created_at": row["created_at"].isoformat(),
        }
        for row in rows
    ]
    return ToolOutcome.success({"movements": items}, f"{len(items)} stock movement(s)")


@tool("calculate_reorder_quantity", ProductInput, description="Suggest a reorder quantity for one product")
def calculate_reorder_quantity(ctx, db: Session, args: ProductInput) -> ToolOutcome:
    product = product_service.get_product(db, shop_id=ctx.shop_id, product_id=args.product_id)
    suggested = inventory_service.suggested_reorder_quantity(
        product.stock_quantity, product.reorder_level
    )
    data = {
        "product_id": product.id,
        "name": product.name,
        "stock_quantity": product.stock_quantity,
        "reorder_level": product.reorder_level,
        "suggested_reorder_quantity": suggested,
    }
    return ToolOutcome.success(
        data, f"Suggested reorder for {product.name}: {suggested} {product.unit}"
    )
