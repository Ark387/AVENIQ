"""Versioned API router assembly."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    ai,
    approvals,
    auth,
    customers,
    dashboard,
    inventory,
    khata,
    orders,
    products,
    system,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(products.router)
api_router.include_router(products.categories_router)
api_router.include_router(customers.router)
api_router.include_router(orders.router)
api_router.include_router(khata.router)
api_router.include_router(inventory.router)
api_router.include_router(dashboard.router)
api_router.include_router(system.router)
api_router.include_router(ai.router)
api_router.include_router(approvals.router)
