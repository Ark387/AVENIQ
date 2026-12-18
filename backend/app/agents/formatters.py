"""Deterministic response text.

Every number written here comes from a service/tool result, never from the
LLM. Formatting is stable so tests and the UI can rely on it.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def money(value: str | Decimal | int, currency: str = "PKR") -> str:
    return f"{currency} {Decimal(str(value)):,.2f}"


def order_draft_text(order: dict[str, Any], customer_name: str, warnings: list[str], currency: str) -> str:
    lines = [
        f"Draft order {order['order_number']} created for {customer_name}.",
        f"Items: {len(order['items'])} line(s), total {money(order['total'], currency)} "
        f"({order['payment_type']}).",
        "Stock has not been deducted. The order stays a draft until it is approved and completed.",
    ]
    if warnings:
        lines.append("Stock check: " + " ".join(warnings))
    return "\n".join(lines)


def balance_text(customer_name: str, balance: str, currency: str) -> str:
    return f"{customer_name} has an outstanding Khata balance of {money(balance, currency)}."


def statement_text(
    customer_name: str, balance: str, transactions: list[dict[str, Any]], currency: str
) -> str:
    if not transactions:
        return f"{customer_name} has no ledger entries yet. Balance: {money(balance, currency)}."
    lines = [f"Khata statement for {customer_name} — balance {money(balance, currency)}."]
    for entry in transactions[:5]:
        lines.append(
            f"- {entry['created_at'][:10]} {entry['entry_type']} {money(entry['amount'], currency)}: "
            f"{entry['description']}"
        )
    return "\n".join(lines)


def khata_summary_text(summary: dict[str, Any], currency: str) -> str:
    lines = [
        f"Outstanding credit: {money(summary['outstanding_total'], currency)} "
        f"across {summary['customers_with_balance']} customer(s).",
        f"Payments received today: {money(summary['payments_today'], currency)}.",
    ]
    for row in summary.get("customers", [])[:5]:
        lines.append(f"- {row['customer_name']}: {money(row['balance'], currency)}")
    return "\n".join(lines)


def low_stock_text(products: list[dict[str, Any]]) -> str:
    if not products:
        return "No products are at or below their reorder level right now."
    lines = [f"{len(products)} product(s) need attention:"]
    for row in products[:8]:
        lines.append(
            f"- {row['name']} ({row['sku']}): {row['stock_quantity']} in stock, "
            f"reorder level {row['reorder_level']}, suggested reorder "
            f"{row['suggested_reorder_quantity']}."
        )
    return "\n".join(lines)


def inventory_text(products: list[dict[str, Any]], currency: str) -> str:
    if not products:
        return "No active products match that request."
    low = sum(1 for row in products if row["stock_status"] != "IN_STOCK")
    lines = [f"{len(products)} active product(s); {low} low or out of stock."]
    for row in products[:5]:
        price = row.get("price")
        detail = f" at {money(price, currency)}" if price is not None else ""
        lines.append(
            f"- {row['name']}: {row['stock_quantity']} in stock{detail} "
            f"({row['stock_status']})."
        )
    return "\n".join(lines)


def payment_pending_text(
    customer_name: str, amount: str, approval_id: int, currency: str
) -> str:
    return (
        f"Payment of {money(amount, currency)} for {customer_name} is prepared and waiting for "
        f"owner approval (approval #{approval_id}). No ledger entry has been recorded yet."
    )


def order_action_pending_text(
    action: str, order_number: str, approval_id: int
) -> str:
    verb = "completion" if action == "COMPLETE" else "cancellation"
    return (
        f"Order {order_number} {verb} is prepared and waiting for owner approval "
        f"(approval #{approval_id}). Nothing has been changed yet."
    )


def approval_rejected_text(approval_id: int) -> str:
    return f"Approval #{approval_id} was rejected by the owner. No changes were made."


def approval_stale_text() -> str:
    return (
        "The underlying record changed after this action was approved, so nothing was executed. "
        "Please ask again so a fresh approval can be prepared."
    )


def clarification_text(message: str) -> str:
    return message.strip()


def order_executed_text(order_number: str, currency: str, total: str) -> str:
    return (
        f"Order {order_number} completed for {money(total, currency)}. "
        "Stock was deducted exactly once and the totals were recorded by the business service."
    )


def cancel_executed_text(order_number: str) -> str:
    return (
        f"Order {order_number} cancelled. Stock was returned and any credit sale was reversed "
        "with a new ledger entry."
    )


def payment_executed_text(customer_name: str, amount: str, balance_after: str, currency: str) -> str:
    return (
        f"Payment of {money(amount, currency)} recorded for {customer_name}. "
        f"New outstanding balance: {money(balance_after, currency)}."
    )


def overview_text(facts: dict[str, Any], currency: str) -> str:
    """Readable fact sheet used for grounded, free-form questions."""
    counts = facts.get("shop_counts") or {}
    lines = [
        f"Shop fact sheet for {facts.get('date', 'today')}: "
        f"{counts.get('products', 0)} active products, {counts.get('customers', 0)} customers, "
        f"{counts.get('orders', 0)} orders in total."
    ]
    # Amounts arrive as plain decimal strings ("1250.00"); add the currency here.
    today = facts.get("today") or {}
    lines.append(
        f"Today: sales {money(today.get('sales', 0), currency)}, {today.get('orders', 0)} order(s), "
        f"payments received {money(today.get('payments', 0), currency)}."
    )
    week = facts.get("last_7_days") or {}
    lines.append(
        f"Last 7 days: sales {money(week.get('sales', 0), currency)} "
        f"from {week.get('orders', 0)} order(s)."
    )
    credit = facts.get("credit") or {}
    lines.append(
        f"Outstanding credit: {money(credit.get('outstanding', 0), currency)} across "
        f"{credit.get('customers_with_balance', 0)} customer(s) with a balance."
    )
    for row in credit.get("top_debtors", [])[:8]:
        lines.append(f"- {row['name']} owes {money(row['balance'], currency)}")
    prices = facts.get("price_extremes") or {}
    if prices.get("most_expensive"):
        dear = prices["most_expensive"]
        lines.append(
            f"Most expensive product: {dear['name']} ({dear['sku']}) at "
            f"{money(dear['price'], currency)}."
        )
    if prices.get("cheapest"):
        cheap = prices["cheapest"]
        lines.append(
            f"Cheapest product: {cheap['name']} ({cheap['sku']}) at "
            f"{money(cheap['price'], currency)}."
        )
    inventory = facts.get("inventory") or {}
    lines.append(
        f"Stock: {inventory.get('low_stock_count', 0)} product(s) at or below reorder level, "
        f"{inventory.get('out_of_stock_count', 0)} out of stock."
    )
    for row in inventory.get("low_stock", [])[:8]:
        lines.append(
            f"- {row['name']} ({row['sku']}): {row['stock_quantity']} in stock, "
            f"reorder level {row['reorder_level']}"
        )
    top = facts.get("top_products") or []
    if top:
        lines.append("Top products by revenue:")
        for row in top[:5]:
            lines.append(
                f"- {row['name']}: {row['quantity_sold']} sold, {money(row['revenue'], currency)}"
            )
    recent = facts.get("recent_orders") or []
    if recent:
        lines.append("Recent orders:")
        for row in recent[:5]:
            lines.append(
                f"- {row['order_number']} {row['customer']} "
                f"{money(row['total'], currency)} {row['status']} ({row['date']})"
            )
    return "\n".join(lines)


def overview_excerpt(facts: dict[str, Any], message: str, currency: str) -> str:
    """Short deterministic answer used when the model cannot write one.

    Only the sections the question is about are shown, so a provider failure
    never dumps the whole fact sheet.
    """
    text = (message or "").lower()
    counts = facts.get("shop_counts") or {}
    today = facts.get("today") or {}
    week = facts.get("last_7_days") or {}
    credit = facts.get("credit") or {}
    inventory = facts.get("inventory") or {}
    lines: list[str] = []

    wants_order = any(word in text for word in ("order", "orders", "bikri"))
    wants_credit = any(
        word in text
        for word in ("udhaar", "khata", "baqa", "credit", "owe", "debt", "customer")
    )
    wants_stock = any(word in text for word in ("stock", "inventory", "reorder", "shelf"))
    wants_price = any(
        word in text
        for word in ("price", "mehnga", "mehangi", "sasta", "sasti", "expensive", "cheap", "cost")
    )
    wants_top = any(
        word in text
        for word in ("top", "best", "most", "sells", "sell", "selling", "popular")
    )
    wants_sales = any(
        word in text for word in ("sale", "sales", "sold", "revenue", "business", "kamai")
    )
    generic = not (
        wants_order or wants_credit or wants_stock or wants_top or wants_sales or wants_price
    )

    if generic and len(text.split()) <= 8:
        return (
            "I can help with orders, customer credit (Khata), inventory and daily reports. "
            f"Right now: {counts.get('products', 0)} products, {counts.get('customers', 0)} customers, "
            f"{counts.get('orders', 0)} orders, sales today {money(today.get('sales', 0), currency)}."
        )

    if wants_sales or wants_top or generic:
        lines.append(
            f"Sales today: {money(today.get('sales', 0), currency)} from "
            f"{today.get('orders', 0)} order(s). Last 7 days: "
            f"{money(week.get('sales', 0), currency)} from {week.get('orders', 0)} order(s)."
        )
    if wants_top or generic:
        top = facts.get("top_products") or []
        if top:
            best = top[0]
            lines.append(
                f"Best seller by revenue: {best['name']} "
                f"({best['quantity_sold']} sold, {money(best['revenue'], currency)})."
            )
    if wants_credit or generic:
        lines.append(
            f"Outstanding credit: {money(credit.get('outstanding', 0), currency)} across "
            f"{credit.get('customers_with_balance', 0)} customer(s)."
        )
        debtors = credit.get("top_debtors") or []
        if debtors:
            lines.append(
                f"Biggest balance: {debtors[0]['name']} owes "
                f"{money(debtors[0]['balance'], currency)}."
            )
    if wants_price:
        prices = facts.get("price_extremes") or {}
        if prices.get("most_expensive"):
            dear = prices["most_expensive"]
            lines.append(
                f"Most expensive product: {dear['name']} ({dear['sku']}) at "
                f"{money(dear['price'], currency)}."
            )
        if prices.get("cheapest"):
            cheap = prices["cheapest"]
            lines.append(
                f"Cheapest product: {cheap['name']} ({cheap['sku']}) at "
                f"{money(cheap['price'], currency)}."
            )
    if wants_stock or generic:
        lines.append(
            f"Stock: {inventory.get('low_stock_count', 0)} product(s) at or below reorder level, "
            f"{inventory.get('out_of_stock_count', 0)} out of stock."
        )
        for row in (inventory.get("low_stock") or [])[:5]:
            lines.append(
                f"- {row['name']} ({row['sku']}): {row['stock_quantity']} in stock, "
                f"reorder level {row['reorder_level']}"
            )
    if wants_order:
        recent = facts.get("recent_orders") or []
        if recent:
            lines.append("Recent orders:")
            for row in recent[:5]:
                lines.append(
                    f"- {row['order_number']} {row['customer']} "
                    f"{money(row['total'], currency)} {row['status']} ({row['date']})"
                )
    return "\n".join(lines) if lines else overview_text(facts, currency)


def report_text(facts: dict[str, Any], currency: str, extra: dict[str, Any] | None = None) -> str:
    lines = [
        f"Daily business report — {facts['date']}",
        f"Sales: {money(facts['sales_total'], currency)} from "
        f"{facts['orders_completed']} completed order(s); average order "
        f"{money(facts['average_order_value'], currency)}.",
        f"Payments received: {money(facts['payments_received'], currency)}; "
        f"new credit issued: {money(facts['new_credit_issued'], currency)}.",
        f"Outstanding credit: {money(facts['outstanding_credit'], currency)}.",
        f"Inventory: {facts['low_stock_products']} low-stock, "
        f"{facts['out_of_stock_products']} out-of-stock product(s).",
    ]
    if extra:
        top = extra.get("top_products") or []
        if top:
            names = ", ".join(f"{row['product_name']} ({money(row['revenue'], currency)})" for row in top[:3])
            lines.append(f"Top products by revenue: {names}.")
        khata = extra.get("khata") or {}
        if khata:
            lines.append(
                f"Khata check: {khata.get('customers_with_balance', 0)} customer(s) with a balance; "
                f"payments today {money(khata.get('payments_today', '0'), currency)}."
            )
        low = extra.get("low_stock") or []
        if low:
            names = ", ".join(str(row.get("name", "?")) for row in low[:5])
            lines.append(f"Low stock: {names}.")
    return "\n".join(lines)
