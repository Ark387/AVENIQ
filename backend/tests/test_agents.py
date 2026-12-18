from __future__ import annotations

from decimal import Decimal

import pytest
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import func, select

from app.agents.checkpoints import AgentCheckpointer
from app.agents.container import AgentContainer
from app.agents.context import AgentDeps
from app.agents.graph import build_agent_graph
from app.agents.llm import build_agent_gateway
from app.agents.runtime import AgentRuntime
from app.core.config import Settings
from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.models import (
    AgentEvent,
    Approval,
    ApprovalStatus,
    LedgerEntry,
    LedgerSource,
    Order,
    OrderStatus,
    Product,
    StockMovement,
    User,
)
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services import khata as khata_service
from app.services import orders as order_service
from app.agents import events


def _settings() -> Settings:
    return Settings(llm_mode="mock")


def _runtime(session_factory, saver=None) -> AgentRuntime:
    settings = _settings()
    deps = AgentDeps(
        gateway=build_agent_gateway(settings),
        session_factory=session_factory,
        settings=settings,
    )
    graph = build_agent_graph(deps, saver or MemorySaver())
    return AgentRuntime(graph=graph, session_factory=session_factory, settings=settings)


def _user(session_factory, user_id: int) -> User:
    with session_factory() as db:
        return db.get(User, user_id)


@pytest.fixture()
def credit(session_factory, demo):
    """Give Ali Raza a 5000.00 opening balance."""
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


def _approved_order(session_factory, demo, *, quantity: int = 2) -> Order:
    with session_factory() as db:
        owner = db.get(User, demo["owner_id"])
        order = order_service.create_order(
            db,
            user=owner,
            payload=OrderCreate(
                customer_id=demo["customer_id"],
                items=[OrderItemCreate(product_id=demo["product_id"], quantity=quantity)],
                payment_type="CASH",
            ),
        )
        order_service.submit_order(db, user=owner, order_id=order.id)
        return order_service.approve_order(db, user=owner, order_id=order.id)


def _draft_order(session_factory, demo) -> Order:
    with session_factory() as db:
        owner = db.get(User, demo["owner_id"])
        return order_service.create_order(
            db,
            user=owner,
            payload=OrderCreate(
                customer_id=demo["customer_id"],
                items=[OrderItemCreate(product_id=demo["product_id"], quantity=1)],
                payment_type="CASH",
            ),
        )


# ------------------------------------------------------------------- 3B graph
def test_order_draft_is_deterministic_and_does_not_move_stock(session_factory, demo):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message="Ali ko 2 blue shirts ka order bana do")

    assert result.status == "COMPLETED"
    assert result.intent == "ORDER"
    assert "Draft order" in result.response
    assert "2,000.00" in result.response
    assert "Stock has not been deducted" in result.response

    with session_factory() as db:
        orders = list(db.scalars(select(Order)))
        assert len(orders) == 1
        assert orders[0].status == OrderStatus.DRAFT
        assert str(orders[0].total) == "2000.00"
        product = db.get(Product, demo["product_id"])
        assert product.stock_quantity == 10
        assert db.scalar(select(func.count(StockMovement.id))) == 0


def test_duplicate_turn_submission_reuses_the_run(session_factory, demo):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    first = runtime.start_turn(
        user=owner,
        message="Ali ko 1 blue shirt ka order bana do",
        idempotency_key="turn-0001-abcdef",
    )
    second = runtime.start_turn(
        user=owner,
        message="Ali ko 1 blue shirt ka order bana do",
        conversation_id=first.conversation_id,
        idempotency_key="turn-0001-abcdef",
    )

    assert second.run_id == first.run_id
    assert second.response == first.response
    with session_factory() as db:
        assert db.scalar(select(func.count(Order.id))) == 1


def test_unknown_request_asks_for_clarification(session_factory, demo):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message="Hello there")

    assert result.intent == "UNKNOWN"
    assert "about an order, customer credit, inventory" in result.response


def test_khata_balance_matches_the_ledger(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message="Ali Raza ka kitna udhaar baqi hai?")

    assert "5,000.00" in result.response
    with session_factory() as db:
        debit, _credit, balance = khata_service.customer_balance(
            db, shop_id=demo["shop_id"], customer_id=demo["customer_id"]
        )
        assert str(balance) == "5000.00"
        assert str(debit) == "5000.00"


def test_khata_summary_and_statement(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    summary = runtime.start_turn(user=owner, message="Khata summary dikhao")
    assert "Outstanding credit" in summary.response
    assert "5,000.00" in summary.response

    statement = runtime.start_turn(user=owner, message="Ali Raza ka khata statement dikhao")
    assert "Opening balance" in statement.response
    assert "5,000.00" in statement.response


def test_inventory_low_stock_is_read_from_the_database(session_factory, demo):
    with session_factory() as db:
        product = db.get(Product, demo["product_id"])
        product.stock_quantity = 2
        db.commit()

    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])
    result = runtime.start_turn(user=owner, message="Kaun se products ka stock kam hai?")

    assert "Blue Shirt" in result.response
    assert "2 in stock" in result.response
    with session_factory() as db:
        assert db.get(Product, demo["product_id"]).stock_quantity == 2


def test_report_fans_out_and_uses_database_facts(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message="Aaj ka complete business report generate karo")

    assert result.status == "COMPLETED"
    assert "Daily business report" in result.response
    assert "PKR" in result.response
    assert "sales" in result.response.lower()
    assert result.agents == ["sales", "khata", "inventory", "analytics"]

    with session_factory() as db:
        names = {
            row.agent_name for row in db.scalars(select(AgentEvent).where(AgentEvent.agent_run_id == result.run_id))
        }
    assert {"report_sales", "report_khata", "report_inventory", "analytics"} <= names


def test_events_never_store_user_text(session_factory, demo):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message="Ali ko 1 blue shirt ka order bana do")

    with session_factory() as db:
        summaries = [
            row.summary or ""
            for row in db.scalars(select(AgentEvent).where(AgentEvent.agent_run_id == result.run_id))
        ]
    joined = " ".join(summaries).lower()
    # Business facts may appear; the raw request, prompts and secrets must not.
    assert "ali ko 1 blue shirt ka order bana do" not in joined
    assert "api_key" not in joined
    assert "chain of thought" not in joined
    assert "system" not in joined


# --------------------------------------------------------------- 3C approvals
def test_payment_waits_for_owner_and_executes_once(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    pending = runtime.start_turn(user=owner, message="Ali Raza ka 500 payment record karo")
    assert pending.status == "WAITING_APPROVAL"
    assert pending.approval_id is not None
    assert "waiting for owner approval" in pending.response

    with session_factory() as db:
        assert db.scalar(select(func.count(LedgerEntry.id))) == 1  # opening balance only
        approval = db.get(Approval, pending.approval_id)
        assert approval.status == ApprovalStatus.PENDING
        assert approval.decision_by is None

    executed = runtime.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")
    assert executed.status == "COMPLETED"
    assert "Payment of PKR 500.00" in executed.response
    assert "4,500.00" in executed.response

    again = runtime.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")
    assert again.run_id == executed.run_id
    assert "already" in again.response.lower()

    with session_factory() as db:
        payments = list(db.scalars(select(LedgerEntry).where(LedgerEntry.source == LedgerSource.PAYMENT)))
        assert len(payments) == 1
        _debit, _credit, balance = khata_service.customer_balance(
            db, shop_id=demo["shop_id"], customer_id=demo["customer_id"]
        )
        assert str(balance) == "4500.00"
        approval = db.get(Approval, pending.approval_id)
        assert approval.result_summary == "EXECUTED"


def test_rejected_approval_does_not_write_anything(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    pending = runtime.start_turn(user=owner, message="Ali Raza ka 200 payment record karo")
    result = runtime.resume(user=owner, approval_id=pending.approval_id, decision="REJECTED")

    assert "rejected" in result.response.lower()
    with session_factory() as db:
        assert db.scalar(select(func.count(LedgerEntry.id))) == 1
        assert db.get(Approval, pending.approval_id).status == ApprovalStatus.REJECTED


def test_staff_cannot_approve_payments(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])
    staff = _user(session_factory, demo["staff_id"])

    pending = runtime.start_turn(user=staff, message="Ali Raza ka 100 payment record karo")
    assert pending.status == "WAITING_APPROVAL"

    with pytest.raises(PermissionDenied):
        runtime.resume(user=staff, approval_id=pending.approval_id, decision="APPROVED")

    with session_factory() as db:
        assert db.scalar(select(func.count(LedgerEntry.id))) == 1


def test_payment_is_rejected_when_the_balance_changed(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    pending = runtime.start_turn(user=owner, message="Ali Raza ka 300 payment record karo")
    assert pending.status == "WAITING_APPROVAL"

    with session_factory() as db:
        owner_db = db.get(User, demo["owner_id"])
        khata_service.record_payment(
            db,
            user=owner_db,
            customer_id=demo["customer_id"],
            amount=Decimal("100.00"),
            description="Manual payment after approval request",
        )

    result = runtime.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")

    assert "changed" in result.response.lower()
    with session_factory() as db:
        payments = list(db.scalars(select(LedgerEntry).where(LedgerEntry.source == LedgerSource.PAYMENT)))
        assert len(payments) == 1
        assert str(payments[0].amount) == "100.00"
        assert db.get(Approval, pending.approval_id).result_summary.startswith("STALE")


def test_payment_above_balance_is_refused_before_approval(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message="Ali Raza ka 9000 payment record karo")

    assert result.status == "COMPLETED"
    assert "exceeds" in result.response.lower()
    with session_factory() as db:
        assert db.scalar(select(func.count(Approval.id))) == 0


def test_order_completion_requires_approval_and_deducts_once(session_factory, demo):
    order = _approved_order(session_factory, demo, quantity=2)
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    pending = runtime.start_turn(user=owner, message=f"Order {order.order_number} complete karo")
    assert pending.status == "WAITING_APPROVAL"
    with session_factory() as db:
        assert db.get(Product, demo["product_id"]).stock_quantity == 10

    executed = runtime.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")
    assert "completed" in executed.response.lower()

    runtime.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")
    with session_factory() as db:
        assert db.get(Order, order.id).status == OrderStatus.COMPLETED
        assert db.get(Product, demo["product_id"]).stock_quantity == 8
        assert db.scalar(select(func.count(StockMovement.id))) == 1


def test_draft_order_cannot_be_completed(session_factory, demo):
    order = _draft_order(session_factory, demo)
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    result = runtime.start_turn(user=owner, message=f"Order {order.order_number} complete karo")

    assert result.status == "COMPLETED"
    assert "cannot be completed" in result.response
    with session_factory() as db:
        assert db.scalar(select(func.count(Approval.id))) == 0
        assert db.get(Order, order.id).status == OrderStatus.DRAFT


def test_cancelling_a_completed_order_restores_stock(session_factory, demo):
    order = _approved_order(session_factory, demo, quantity=3)
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    with session_factory() as db:
        owner_db = db.get(User, demo["owner_id"])
        order_service.complete_order(db, user=owner_db, order_id=order.id)

    pending = runtime.start_turn(user=owner, message=f"Order {order.order_number} cancel karo")
    assert pending.status == "WAITING_APPROVAL"

    runtime.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")
    with session_factory() as db:
        assert db.get(Order, order.id).status == OrderStatus.CANCELLED
        assert db.get(Product, demo["product_id"]).stock_quantity == 10


def test_other_shop_cannot_resume_an_approval(session_factory, demo, other_shop, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])
    intruder = _user(session_factory, other_shop["owner_id"])

    pending = runtime.start_turn(user=owner, message="Ali Raza ka 100 payment record karo")

    with pytest.raises(NotFoundError):
        runtime.resume(user=intruder, approval_id=pending.approval_id, decision="APPROVED")

    with session_factory() as db:
        approval = db.get(Approval, pending.approval_id)
        assert approval.status == ApprovalStatus.PENDING
        assert approval.decision_by is None


def test_other_shop_cannot_complete_this_shop_order(session_factory, demo, other_shop):
    order = _approved_order(session_factory, demo, quantity=1)
    runtime = _runtime(session_factory)
    intruder = _user(session_factory, other_shop["owner_id"])

    result = runtime.start_turn(user=intruder, message=f"Order {order.order_number} complete karo")

    assert result.status == "COMPLETED"
    assert "could not find" in result.response.lower()
    with session_factory() as db:
        assert db.get(Order, order.id).status == OrderStatus.APPROVED


def test_resume_requires_a_decided_approval(session_factory, demo, credit):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])
    pending = runtime.start_turn(user=owner, message="Ali Raza ka 100 payment record karo")

    with pytest.raises(Exception) as exc:
        runtime.resume(user=owner, approval_id=pending.approval_id)

    assert "pending" in str(exc.value).lower() or "waiting" in str(exc.value).lower()


def test_long_messages_are_rejected(session_factory, demo):
    runtime = _runtime(session_factory)
    owner = _user(session_factory, demo["owner_id"])

    with pytest.raises(ValidationError):
        runtime.start_turn(user=owner, message="x" * 2500)


# ------------------------------------------------------------- persistence
def test_checkpoint_survives_a_restart(session_factory, demo, credit, tmp_path):
    url = f"sqlite:///{(tmp_path / 'checkpoints.db').as_posix()}"
    settings = Settings(llm_mode="mock", checkpoint_database_url=url)
    deps = AgentDeps(
        gateway=build_agent_gateway(settings),
        session_factory=session_factory,
        settings=settings,
    )
    checkpointer = AgentCheckpointer(url)
    runtime = AgentRuntime(
        graph=build_agent_graph(deps, checkpointer.open()),
        session_factory=session_factory,
        settings=settings,
    )
    owner = _user(session_factory, demo["owner_id"])
    pending = runtime.start_turn(user=owner, message="Ali Raza ka 100 payment record karo")
    assert pending.status == "WAITING_APPROVAL"
    checkpointer.close()

    restarted_saver = AgentCheckpointer(url)
    runtime2 = AgentRuntime(
        graph=build_agent_graph(deps, restarted_saver.open()),
        session_factory=session_factory,
        settings=settings,
    )
    result = runtime2.resume(user=owner, approval_id=pending.approval_id, decision="APPROVED")

    assert "Payment of PKR 100.00" in result.response
    with session_factory() as db:
        assert db.scalar(select(func.count(LedgerEntry.id))) == 2
    restarted_saver.close()


# ------------------------------------------------------------------- 3D tools
def test_tool_registry_revalidates_the_user(session_factory, demo):
    from app.agents.guardrails import ToolBudget
    from app.tools.context import ToolContext
    from app.tools.registry import invoke

    with session_factory() as db:
        user = db.get(User, demo["owner_id"])
        user.is_active = False
        db.commit()

    ctx = ToolContext(
        user_id=demo["owner_id"],
        shop_id=demo["shop_id"],
        conversation_id=1,
        agent_run_id=1,
        session_factory=session_factory,
        budget=ToolBudget(),
    )
    outcome = invoke(ctx, "search_customers", {"query": "Ali"})
    assert outcome.ok is False
    assert outcome.error_code == "inactive_user"


def test_unknown_tool_is_rejected(session_factory, demo):
    from app.agents.guardrails import ToolBudget
    from app.tools.context import ToolContext
    from app.tools.registry import invoke

    ctx = ToolContext(
        user_id=demo["owner_id"],
        shop_id=demo["shop_id"],
        conversation_id=1,
        agent_run_id=1,
        session_factory=session_factory,
        budget=ToolBudget(),
    )
    assert invoke(ctx, "drop_all_tables", {}).error_code == "unknown_tool"


def test_container_starts_and_closes(session_factory, tmp_path):
    settings = Settings(
        llm_mode="mock",
        checkpoint_database_url=f"sqlite:///{(tmp_path / 'container-checkpoints.db').as_posix()}",
    )
    container = AgentContainer(session_factory=session_factory, settings=settings)
    runtime = container.start()
    assert runtime is not None
    container.close()
