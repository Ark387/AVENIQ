"""Role rules.

Owners approve money-moving actions; staff can read the shop and prepare
drafts. Mirrors spec §11 rule 8 and keeps the checks in one place so REST
routes and (later) LangGraph tools share them.
"""

from __future__ import annotations

from app.core.errors import PermissionDenied
from app.models.enums import UserRole


def require_owner(role: UserRole | str, *, action: str = "perform this action") -> None:
    value = role.value if isinstance(role, UserRole) else str(role)
    if value != UserRole.OWNER.value:
        raise PermissionDenied(f"Only the shop owner can {action}")


def require_staff_or_owner(role: UserRole | str, *, action: str = "perform this action") -> None:
    value = role.value if isinstance(role, UserRole) else str(role)
    if value not in {UserRole.OWNER.value, UserRole.STAFF.value}:
        raise PermissionDenied(f"You are not allowed to {action}")
