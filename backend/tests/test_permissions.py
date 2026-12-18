from __future__ import annotations

from decimal import Decimal


def test_requests_require_a_token(client):
    assert client.get("/api/v1/products").status_code == 401
    assert client.get("/api/v1/dashboard/summary").status_code == 401


def test_register_creates_a_shop_and_owner(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Nadia Farooq",
            "email": "nadia@example.com",
            "password": "Secret123!",
            "shop_name": "Nadia Textiles",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["role"] == "OWNER"
    assert body["shop"]["shop_name"] == "Nadia Textiles"
    assert body["shop"]["owner_id"] == body["user"]["id"]

    me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["shop"]["currency"] == "PKR"


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/v1/auth/login", json={"email": "owner-a@aveniqtest.com", "password": "nope"}
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_shop_data_isolation(client, demo, other_shop):
    # Cross-shop reads look like missing records.
    assert (
        client.get(
            f"/api/v1/products/{other_shop['product_id']}", headers=demo["owner_headers"]
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/customers/{other_shop['customer_id']}", headers=demo["owner_headers"]
        ).status_code
        == 404
    )

    # Cross-shop writes are impossible too.
    response = client.post(
        "/api/v1/orders",
        json={
            "customer_id": other_shop["customer_id"],
            "items": [{"product_id": demo["product_id"], "quantity": 1}],
        },
        headers=demo["owner_headers"],
    )
    assert response.status_code == 404


def test_staff_cannot_manage_catalog_stock_or_payments(client, demo):
    create_product = client.post(
        "/api/v1/products",
        json={"sku": "NEW-1", "name": "New Shirt", "price": "500"},
        headers=demo["staff_headers"],
    )
    assert create_product.status_code == 403

    adjust = client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": demo["product_id"], "quantity": 5, "reason": "Delivery"},
        headers=demo["staff_headers"],
    )
    assert adjust.status_code == 403

    assert (
        client.post(
            "/api/v1/khata/payments",
            json={"customer_id": demo["customer_id"], "amount": "100"},
            headers=demo["staff_headers"],
        ).status_code
        == 403
    )


def test_stock_adjustment_records_a_movement(client, demo):
    response = client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": demo["product_id"], "quantity": 4, "reason": "Supplier delivery"},
        headers=demo["owner_headers"],
    )
    assert response.status_code == 201
    assert response.json()["stock_quantity"] == 14

    movements = client.get(
        "/api/v1/inventory/movements", headers=demo["owner_headers"]
    ).json()["items"]
    assert movements[0]["movement_type"] == "ADJUSTMENT"
    assert movements[0]["quantity"] == 4


def test_stock_cannot_go_negative(client, demo):
    response = client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": demo["product_id"], "quantity": -11, "reason": "Damage"},
        headers=demo["owner_headers"],
    )
    assert response.status_code == 409
    assert response.json()["code"] == "insufficient_stock"

    product = client.get(f"/api/v1/products/{demo['product_id']}", headers=demo["owner_headers"]).json()
    assert product["stock_quantity"] == 10


def test_dashboard_and_reports_come_from_the_database(client, demo):
    summary = client.get("/api/v1/dashboard/summary", headers=demo["owner_headers"]).json()
    assert Decimal(summary["today_sales"]) == Decimal("0.00")
    assert summary["currency"] == "PKR"
    assert summary["recent_orders"] == []

    client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": demo["product_id"], "quantity": -8, "reason": "Damaged stock"},
        headers=demo["owner_headers"],
    )
    low_stock = client.get("/api/v1/dashboard/alerts", headers=demo["owner_headers"]).json()
    assert len(low_stock["low_stock"]) == 1
    assert low_stock["low_stock"][0]["stock_quantity"] == 2

    report = client.get("/api/v1/reports/inventory", headers=demo["owner_headers"]).json()
    assert report["low_stock_count"] == 1
    assert Decimal(report["inventory_value"]) == Decimal("1400.00")
