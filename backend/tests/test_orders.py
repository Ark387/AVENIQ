from __future__ import annotations

from decimal import Decimal


def _create_order(client, demo, *, quantity=2, payment_type="CASH", **extra):
    payload = {
        "customer_id": demo["customer_id"],
        "items": [{"product_id": demo["product_id"], "quantity": quantity}],
        "payment_type": payment_type,
        **extra,
    }
    return client.post("/api/v1/orders", json=payload, headers=demo["staff_headers"])


def _drive(client, demo, order_id, *, to="COMPLETED"):
    client.post(f"/api/v1/orders/{order_id}/submit", headers=demo["staff_headers"])
    client.post(f"/api/v1/orders/{order_id}/approve", headers=demo["owner_headers"])
    if to == "COMPLETED":
        return client.post(f"/api/v1/orders/{order_id}/complete", headers=demo["owner_headers"])
    return None


def test_cash_order_lifecycle_deducts_stock_exactly_once(client, demo):
    created = _create_order(client, demo)
    assert created.status_code == 201, created.text
    order = created.json()
    assert order["status"] == "DRAFT"
    assert order["order_number"].startswith("ORD-")
    assert Decimal(order["subtotal"]) == Decimal("2000.00")
    assert Decimal(order["total"]) == Decimal("2000.00")

    # Stock is untouched until completion.
    product = client.get(f"/api/v1/products/{demo['product_id']}", headers=demo["staff_headers"]).json()
    assert product["stock_quantity"] == 10

    submitted = client.post(
        f"/api/v1/orders/{order['id']}/submit", headers=demo["staff_headers"]
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "PENDING_APPROVAL"

    # Staff may not approve.
    denied = client.post(f"/api/v1/orders/{order['id']}/approve", headers=demo["staff_headers"])
    assert denied.status_code == 403

    approved = client.post(
        f"/api/v1/orders/{order['id']}/approve", headers=demo["owner_headers"]
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    completed = client.post(
        f"/api/v1/orders/{order['id']}/complete", headers=demo["owner_headers"]
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["completed_at"] is not None

    product = client.get(f"/api/v1/products/{demo['product_id']}", headers=demo["owner_headers"]).json()
    assert product["stock_quantity"] == 8

    # Repeating completion must not deduct again.
    again = client.post(f"/api/v1/orders/{order['id']}/complete", headers=demo["owner_headers"])
    assert again.status_code == 200
    product = client.get(f"/api/v1/products/{demo['product_id']}", headers=demo["owner_headers"]).json()
    assert product["stock_quantity"] == 8

    movements = client.get(
        "/api/v1/inventory/movements", headers=demo["owner_headers"]
    ).json()["items"]
    outs = [m for m in movements if m["reference_type"] == "ORDER"]
    assert len(outs) == 1
    assert outs[0]["quantity"] == -2


def test_credit_order_books_one_debit_entry(client, demo):
    created = _create_order(client, demo, quantity=3, payment_type="CREDIT").json()
    _drive(client, demo, created["id"])

    balance = client.get(
        f"/api/v1/khata/customers/{demo['customer_id']}/balance", headers=demo["owner_headers"]
    ).json()
    assert Decimal(balance["balance"]) == Decimal("3000.00")
    assert Decimal(balance["total_debit"]) == Decimal("3000.00")

    ledger = client.get(
        f"/api/v1/khata/customers/{demo['customer_id']}/transactions",
        headers=demo["owner_headers"],
    ).json()
    assert len(ledger["transactions"]) == 1
    assert ledger["transactions"][0]["source"] == "SALE"
    assert ledger["transactions"][0]["entry_type"] == "DEBIT"


def test_insufficient_stock_blocks_completion_without_side_effects(client, demo):
    created = _create_order(client, demo, quantity=25).json()
    client.post(f"/api/v1/orders/{created['id']}/submit", headers=demo["staff_headers"])
    client.post(f"/api/v1/orders/{created['id']}/approve", headers=demo["owner_headers"])

    response = client.post(
        f"/api/v1/orders/{created['id']}/complete", headers=demo["owner_headers"]
    )
    assert response.status_code == 409
    assert response.json()["code"] == "insufficient_stock"

    product = client.get(f"/api/v1/products/{demo['product_id']}", headers=demo["owner_headers"]).json()
    assert product["stock_quantity"] == 10
    order = client.get(f"/api/v1/orders/{created['id']}", headers=demo["owner_headers"]).json()
    assert order["status"] == "APPROVED"


def test_discount_cannot_exceed_subtotal(client, demo):
    response = _create_order(client, demo, quantity=1, discount="5000")
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_discount"


def test_order_draft_creation_is_idempotent(client, demo):
    payload = {
        "customer_id": demo["customer_id"],
        "items": [{"product_id": demo["product_id"], "quantity": 1}],
        "payment_type": "CASH",
        "idempotency_key": "order-key-0001",
    }
    first = client.post("/api/v1/orders", json=payload, headers=demo["staff_headers"])
    second = client.post("/api/v1/orders", json=payload, headers=demo["staff_headers"])

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    listing = client.get("/api/v1/orders", headers=demo["owner_headers"]).json()
    assert listing["total"] == 1


def test_credit_order_requires_customer(client, demo):
    response = client.post(
        "/api/v1/orders",
        json={
            "items": [{"product_id": demo["product_id"], "quantity": 1}],
            "payment_type": "CREDIT",
        },
        headers=demo["staff_headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == "credit_requires_customer"
