"""Human approval gate and guarded execution.

``approval_gate`` is the only interrupt point and performs no side effects.
Execution re-loads the approval, re-checks the shop and approver, recomputes
the record fingerprint, claims the row atomically and only then calls the
Phase 1 service.
"""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt

from app.agents import approvals as approval_service
from app.agents import events, formatters, proposals
from app.agents.context import AgentDeps
from app.agents.state import AgentState
from app.core.errors import DomainError
from app.models import ApprovalStatus, AgentRunStatus, User


def approval_gate(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        approval_id = state.get("approval_id")
        pending = state.get("pending_action") or {}
        if not approval_id:
            return {
                "gate_decision": "MISSING",
                "execution_status": "FAILED",
                "final_response": "This action needs an approval record, so nothing was executed.",
                "error": "missing_approval",
            }

        # Pause here. No database writes happen before or inside this interrupt.
        interrupt(
            {
                "approval_id": approval_id,
                "action_type": pending.get("action_type"),
                "summary": pending.get("summary"),
                "display": pending.get("display", {}),
            }
        )

        with deps.session_factory() as db:
            approval = approval_service.get_for_shop(
                db, shop_id=int(state["shop_id"]), approval_id=int(approval_id)
            )
            status = approval.status.value
            summary = approval.result_summary

        if status == ApprovalStatus.REJECTED.value:
            events.record(
                deps.session_factory,
                agent_run_id=int(state["agent_run_id"]),
                agent_name="approval",
                event_type="APPROVAL_REJECTED",
                status="REJECTED",
                summary=f"approval #{approval_id}",
            )
            return {
                "gate_decision": status,
                "execution_status": "REJECTED",
                "final_response": formatters.approval_rejected_text(int(approval_id)),
            }

        if status == ApprovalStatus.PENDING.value:
            return {
                "gate_decision": status,
                "execution_status": "AWAITING_APPROVAL",
                "final_response": "This action is still waiting for owner approval. Nothing has been changed.",
            }

        return {"gate_decision": status, "execution_status": "AWAITING_APPROVAL"}

    return node


def route_after_gate(state: AgentState) -> str:
    return "execute_action" if state.get("gate_decision") == ApprovalStatus.APPROVED.value else "respond"


def execute_action(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        approval_id = int(state["approval_id"])

        # 1. Re-check the row, its shop and its approver; recompute the fingerprint.
        with deps.session_factory() as db:
            approval = approval_service.get_for_shop(
                db, shop_id=int(state["shop_id"]), approval_id=approval_id
            )
            if approval.status != ApprovalStatus.APPROVED:
                return _refuse(
                    deps,
                    state,
                    "REJECTED" if approval.status == ApprovalStatus.REJECTED else "FAILED",
                    "This approval is not approved, so nothing was executed.",
                )
            try:
                owner = approval_service.ensure_decider(db, approval, _load_user(db, state))
            except DomainError as exc:
                return _refuse(deps, state, "FAILED", exc.message)

            if not proposals.fingerprint_is_current(db, approval):
                approval_service.finish_execution(db, approval_id=approval_id, summary="STALE: records changed")
                events.record(
                    deps.session_factory,
                    agent_run_id=int(state["agent_run_id"]),
                    agent_name="approval",
                    event_type="APPROVAL_STALE",
                    status="ERROR",
                    summary=f"approval #{approval_id} rejected before execution",
                )
                return _refuse(deps, state, "STALE", formatters.approval_stale_text())

            already = approval.result_summary

        if already is not None:
            return _refuse(deps, state, "FAILED", _already_message(already))

        # 2. Atomic claim: only one resume can win this conditional update.
        with deps.session_factory() as db:
            claimed = approval_service.claim_execution(db, approval_id=approval_id)
        if not claimed:
            with deps.session_factory() as db:
                current = approval_service.get_for_shop(
                    db, shop_id=int(state["shop_id"]), approval_id=approval_id
                )
                summary = current.result_summary
            return _refuse(deps, state, "FAILED", _already_message(summary))

        # 3. Execute through Phase 1 services with the approving owner as actor.
        try:
            with deps.session_factory() as db:
                approval = approval_service.get_for_shop(
                    db, shop_id=int(state["shop_id"]), approval_id=approval_id
                )
                owner = approval_service.ensure_decider(db, approval, _load_user(db, state))
                status, text, data = proposals.execute(db, approval=approval, owner=owner)
                _payload_summary = (approval_service.approval_payload(approval).get("summary") or status)
        except DomainError as exc:
            with deps.session_factory() as db:
                approval_service.finish_execution(
                    db, approval_id=approval_id, summary=f"FAILED: {exc.code}"
                )
            return _refuse(
                deps,
                state,
                "FAILED",
                f"The approved action could not be completed: {exc.message} No changes were made.",
            )

        with deps.session_factory() as db:
            approval_service.finish_execution(db, approval_id=approval_id, summary=status)

        events.record(
            deps.session_factory,
            agent_run_id=int(state["agent_run_id"]),
            agent_name="approval",
            event_type="APPROVAL_EXECUTED",
            summary=f"approval #{approval_id}: {status}",
        )
        return {
            "gate_decision": "EXECUTED",
            "execution_status": status,
            "execution_result": data,
            "final_response": text,
        }

    return node


def _load_user(db, state: AgentState) -> User:
    user = db.get(User, int(state["user_id"]))
    if user is None:
        raise RuntimeError("Session user is missing")
    return user


def _already_message(summary: str | None) -> str:
    if summary == "EXECUTING":
        return "This approval is already being processed. No duplicate action was started."
    if summary and summary.startswith("STALE"):
        return formatters.approval_stale_text()
    if summary and summary.startswith("FAILED"):
        return "This approval was already attempted and failed. Nothing further was executed."
    return "This approval was already processed. No duplicate action was started."


def _refuse(deps, state, status: str, message: str) -> dict[str, Any]:
    return {
        "gate_decision": status,
        "execution_status": status,
        "final_response": message,
        "error": message[:400] if status == "FAILED" else None,
    }
