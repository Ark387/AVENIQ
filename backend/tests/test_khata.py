from __future__ import annotations

from decimal import Decimal


def _completed_credit_order(client, demo, quantity: int = 2) -> dict:
    created = client.post(
        "/api/v1/orders",
        json={
            "customer_id": demo["customer_id"],
            "items": [{"product_id": demo["product_id"], "quantity": quantity}],
            "payment_type": "CREDIT",
        },
        headers=demo["staff_headers"],
    ).json()
    client.post(f"/api/v1/orders/{created['id']}/submit", headers=demo["staff_headers"])
    client.post(f"/api/v1/orders/{created['id']}/approve", headers=demo["owner_headers"])
    client.post(f"/api/v1/orders/{created['id']}/complete", headers=demo["owner_headers"])
    return created


def _balance(client, demo) -> Decimal:
    body = client.get(
        f"/api/v1/khata/customers/{demo['customer_id']}/balance", headers=demo["owner_headers"]
    ).json()
    return Decimal(body["balance"])


def test_payment_reduces_balance_and_is_owner_only(client, demo):
    _completed_credit_order(client, demo, quantity=2)  # 2000.00

    denied = client.post(
        "/api/v1/khata/payments",
        json={"customer_id": demo["customer_id"], "amount": "500"},
        headers=demo["staff_headers"],
    )
    assert denied.status_code == 403
    assert _balance(client, demo) == Decimal("2000.00")

    paid = client.post(
        "/api/v1/khata/payments",
        json={"customer_id": demo["customer_id"], "amount": "500", "reference": "CASH-1"},
        headers=demo["owner_headers"],
    )
    assert paid.status_code == 201
    assert paid.json()["entry_type"] == "CREDIT"
    assert paid.json()["source"] == "PAYMENT"
    assert _balance(client, demo) == Decimal("1500.00")


def test_payment_cannot_exceed_outstanding_balance(client, demo):
    _completed_credit_order(client, demo, quantity=1)  # 1000.00
    response = client.post(
        "/api/v1/khata/payments",
        json={"customer_id": demo["customer_id"], "amount": "1500"},
        headers=demo["owner_headers"],
    )
    assert response.status_code == 422
    assert response.json()["code"] == "payment_exceeds_balance"
    assert _balance(client, demo) == Decimal("1000.00")


def test_payment_is_idempotent(client, demo):
    _completed_credit_order(client, demo, quantity=2)
    payload = {
        "customer_id": demo["customer_id"],
        "amount": "750",
        "idempotency_key": "payment-key-0001",
    }
    first = client.post("/api/v1/khata/payments", json=payload, headers=demo["owner_headers"])
    second = client.post("/api/v1/khata/payments", json=payload, headers=demo["owner_headers"])

    assert first.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert _balance(client, demo) == Decimal("1250.00")

    ledger = client.get(
        f"/api/v1/khata/customers/{demo['customer_id']}/transactions",
        headers=demo["owner_headers"],
    ).json()
    payments = [row for row in ledger["transactions"] if row["source"] == "PAYMENT"]
    assert len(payments) == 1


def test_adjustment_changes_balance_and_is_audited(client, demo):
    created = client.post(
        "/api/v1/khata/adjustments",
        json={
            "customer_id": demo["customer_id"],
            "entry_type": "DEBIT",
            "amount": "300",
            "reason": "Opening balance carried forward",
        },
        headers=demo["owner_headers"],
    )
    assert created.status_code == 201
    assert _balance(client, demo) == Decimal("300.00")

    summary = client.get("/api/v1/khata/summary", headers=demo["owner_headers"]).json()
    assert Decimal(summary["outstanding_total"]) == Decimal("300.00")
    assert summary["customers_with_balance"] == 1


def test_cancelling_a_completed_credit_order_reverses_stock_and_ledger(client, demo):
    order = _completed_credit_order(client, demo, quantity=2)
    assert _balance(client, demo) == Decimal("2000.00")

    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=demo["owner_headers"])
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    assert _balance(client, demo) == Decimal("0.00")
    product = client.get(f"/api/v1/products/{demo['product_id']}", headers=demo["owner_headers"]).json()
    assert product["stock_quantity"] == 10

    ledger = client.get(
        f"/api/v1/khata/customers/{demo['customer_id']}/transactions",
        headers=demo["owner_headers"],
    ).json()
    sources = sorted(row["source"] for row in ledger["transactions"])
    assert sources == ["REVERSAL", "SALE"]

    # Cancelling again is a no-op: no second reversal entry.
    client.post(f"/api/v1/orders/{order['id']}/cancel", headers=demo["owner_headers"])
    ledger = client.get(
        f"/api/v1/khata/customers/{demo['customer_id']}/transactions",
        headers=demo["owner_headers"],
    ).json()
    assert len(ledger["transactions"]) == 2
