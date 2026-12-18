"""All ORM models. Importing this package registers every table."""

from __future__ import annotations

from app.db.base import Base
from app.models.ai import AgentEvent, AgentRun, Conversation, Message
from app.models.catalog import Product
from app.models.customer import Customer
from app.models.enums import (
    AgentRunStatus,
    ApprovalStatus,
    LedgerEntryType,
    LedgerSource,
    OrderStatus,
    PaymentType,
    SenderType,
    StockMovementType,
    UserRole,
)
from app.models.governance import Approval, AuditLog, SchemaVersion
from app.models.inventory import StockMovement
from app.models.ledger import LedgerEntry
from app.models.orders import Order, OrderItem
from app.models.shop import Category, Shop
from app.models.user import User

__all__ = [
    "AgentEvent",
    "AgentRun",
    "AgentRunStatus",
    "Approval",
    "ApprovalStatus",
    "AuditLog",
    "Base",
    "Category",
    "Conversation",
    "Customer",
    "LedgerEntry",
    "LedgerEntryType",
    "LedgerSource",
    "Message",
    "Order",
    "OrderItem",
    "OrderStatus",
    "PaymentType",
    "Product",
    "SchemaVersion",
    "SenderType",
    "Shop",
    "StockMovement",
    "StockMovementType",
    "User",
    "UserRole",
]
