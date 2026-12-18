"""Approval API tests (Phase 4C): visibility, authorization and safe execution."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models import Approval, ApprovalStatus, LedgerEntry, LedgerSource, User
from app.services import khata as khata_service


@pytest.fixture()
def credit(session_factory, demo):
    with session_factory() as db:
        owner = db.get(User, demo["owner_id"])
        khata_service.create_adjustment(
            db,
            user=owner,
            customer_id=demo["customer_id"],
            entry_type=khata_service.LedgerEntryType.DEBIT,
            amount=Decimal("5000.00"),
            reason="Opening balance",
        )


def request_payment(client, headers, amount: int = 500) -> dict:
    response = client.post(
        "/api/v1/ai/chat?wait=true",
        json={"message": f"Ali Raza ka {amount} payment record karo"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "WAITING_APPROVAL"
    assert body["approval_id"] is not None
    return body


def payment_count(session_factory) -> int:
    with session_factory() as db:
        return int(
            db.scalar(
                select(func.count(LedgerEntry.id)).where(
                    LedgerEntry.source == LedgerSource.PAYMENT
                )
            )
            or 0
        )


def test_approval_endpoints_require_authentication(ai_client):
    assert ai_client.get("/api/v1/ai/approvals").status_code == 401
    assert ai_client.get("/api/v1/ai/approvals/1").status_code == 401
    assert (
        ai_client.post("/api/v1/ai/approvals/1/decision", json={"decision": "APPROVED"}).status_code
        == 401
    )


def test_visibility_is_owner_shop_wide_and_staff_own_only(ai_client, demo, credit):
    staff_request = request_payment(ai_client, demo["staff_headers"], 100)
    owner_request = request_payment(ai_client, demo["owner_headers"], 200)

    staff_list = ai_client.get(
        "/api/v1/ai/approvals?status=PENDING", headers=demo["staff_headers"]
    ).json()
    assert [item["approval_id"] for item in staff_list["items"]] == [staff_request["approval_id"]]

    owner_list = ai_client.get(
        "/api/v1/ai/approvals?status=PENDING", headers=demo["owner_headers"]
    ).json()
    ids = {item["approval_id"] for item in owner_list["items"]}
    assert {staff_request["approval_id"], owner_request["approval_id"]} <= ids
    assert owner_list["items"][0]["requested_by"]["name"]

    # Staff cannot read an owner-requested approval; owner can read staff's.
    hidden = ai_client.get(
        f"/api/v1/ai/approvals/{owner_request['approval_id']}", headers=demo["staff_headers"]
    )
    assert hidden.status_code == 404
    visible = ai_client.get(
        f"/api/v1/ai/approvals/{staff_request['approval_id']}", headers=demo["owner_headers"]
    )
    assert visible.status_code == 200
    assert visible.json()["status"] == "PENDING"


def test_staff_cannot_decide_and_nothing_executes(ai_client, demo, credit, session_factory):
    pending = request_payment(ai_client, demo["staff_headers"], 100)

    response = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=demo["staff_headers"],
    )

    assert response.status_code == 403
    assert payment_count(session_factory) == 0
    approval = ai_client.get(
        f"/api/v1/ai/approvals/{pending['approval_id']}", headers=demo["owner_headers"]
    ).json()
    assert approval["status"] == "PENDING"
    assert approval["decision_by"] is None


def test_owner_approves_once_and_repeat_is_a_noop(ai_client, demo, credit, session_factory):
    pending = request_payment(ai_client, demo["owner_headers"], 500)

    first = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=demo["owner_headers"],
    )
    assert first.status_code == 200
    body = first.json()
    assert body["status"] == "COMPLETED"
    assert "Payment of PKR 500.00" in body["response"]
    assert payment_count(session_factory) == 1

    second = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=demo["owner_headers"],
    )
    assert second.status_code == 200
    assert second.json()["run_id"] == body["run_id"]
    assert "already" in second.json()["response"].lower()
    assert payment_count(session_factory) == 1

    approval = ai_client.get(
        f"/api/v1/ai/approvals/{pending['approval_id']}", headers=demo["owner_headers"]
    ).json()
    assert approval["status"] == "APPROVED"
    assert approval["result"] == "EXECUTED"
    assert approval["decision_by"]["user_id"] == demo["owner_id"]

    pending_list = ai_client.get("/api/v1/ai/approvals", headers=demo["owner_headers"]).json()
    assert pending_list["total"] == 0
    approved_list = ai_client.get(
        "/api/v1/ai/approvals?status=APPROVED", headers=demo["owner_headers"]
    ).json()
    assert approved_list["total"] == 1


def test_other_shop_cannot_see_or_decide(ai_client, demo, other_shop, credit, session_factory):
    pending = request_payment(ai_client, demo["owner_headers"], 100)

    other_list = ai_client.get(
        "/api/v1/ai/approvals", headers=other_shop["owner_headers"]
    ).json()
    assert other_list["total"] == 0

    assert (
        ai_client.get(
            f"/api/v1/ai/approvals/{pending['approval_id']}",
            headers=other_shop["owner_headers"],
        ).status_code
        == 404
    )
    decision = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=other_shop["owner_headers"],
    )
    assert decision.status_code == 404
    assert payment_count(session_factory) == 0


def test_stale_approval_executes_nothing(ai_client, demo, credit, session_factory):
    pending = request_payment(ai_client, demo["owner_headers"], 300)

    with session_factory() as db:
        owner = db.get(User, demo["owner_id"])
        khata_service.record_payment(
            db,
            user=owner,
            customer_id=demo["customer_id"],
            amount=Decimal("100.00"),
            description="Manual payment after request",
        )

    response = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=demo["owner_headers"],
    )

    assert response.status_code == 200
    assert "changed" in response.json()["response"].lower()
    assert payment_count(session_factory) == 1
    approval = ai_client.get(
        f"/api/v1/ai/approvals/{pending['approval_id']}", headers=demo["owner_headers"]
    ).json()
    assert approval["result"] == "STALE"


def test_executing_approval_is_never_executed_again(ai_client, demo, credit, session_factory):
    pending = request_payment(ai_client, demo["owner_headers"], 400)
    with session_factory() as db:
        approval = db.get(Approval, pending["approval_id"])
        approval.status = ApprovalStatus.APPROVED
        approval.result_summary = "EXECUTING"
        db.commit()

    response = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=demo["owner_headers"],
    )

    assert response.status_code == 200
    assert response.json()["status"] == "WAITING_APPROVAL"
    assert "already being processed" in response.json()["response"].lower()
    assert payment_count(session_factory) == 0


def test_rejected_approval_cannot_later_be_executed(ai_client, demo, credit, session_factory):
    pending = request_payment(ai_client, demo["owner_headers"], 100)

    rejected = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "REJECTED"},
        headers=demo["owner_headers"],
    )
    assert rejected.status_code == 200
    assert "rejected" in rejected.json()["response"].lower()
    assert payment_count(session_factory) == 0

    again = ai_client.post(
        f"/api/v1/ai/approvals/{pending['approval_id']}/decision",
        json={"decision": "APPROVED"},
        headers=demo["owner_headers"],
    )
    assert again.status_code == 200
    assert "rejected" in again.json()["response"].lower()
    assert payment_count(session_factory) == 0


def test_unknown_approval_and_invalid_decision(ai_client, demo):
    assert (
        ai_client.get("/api/v1/ai/approvals/999999", headers=demo["owner_headers"]).status_code
        == 404
    )
    assert (
        ai_client.post(
            "/api/v1/ai/approvals/999999/decision",
            json={"decision": "APPROVED"},
            headers=demo["owner_headers"],
        ).status_code
        == 404
    )
    invalid = ai_client.post(
        "/api/v1/ai/approvals/1/decision",
        json={"decision": "MAYBE"},
        headers=demo["owner_headers"],
    )
    assert invalid.status_code == 422
