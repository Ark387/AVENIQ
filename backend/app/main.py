"""AVENIQ FastAPI entrypoint.

The HTTP layer only validates, authenticates and delegates. Retail rules live
in app/services and, from Phase 3, will be reached by agents through tools that
call those same services.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.agents.container import AgentContainer
from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.init_db import init_schema
from app.db.session import SessionLocal, engine
from app.llm.errors import LLMGatewayError

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_schema(engine)
    agents = AgentContainer(session_factory=SessionLocal, settings=settings)
    agents.start()
    app.state.agents = agents
    try:
        yield
    finally:
        agents.close()
        engine.dispose()


app = FastAPI(
    title="AVENIQ API",
    version=settings.app_version,
    description="Agentic AI retail operations copilot.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message, "code": exc.code})


@app.exception_handler(LLMGatewayError)
async def llm_gateway_error_handler(_request: Request, exc: LLMGatewayError) -> JSONResponse:
    # Provider metadata only: never keys, prompts or customer data.
    return JSONResponse(
        status_code=503,
        content={
            "detail": exc.message,
            "code": "llm_unavailable",
            "category": exc.category.value,
            "attempts": [
                {key: attempt.get(key) for key in ("provider", "model", "category", "status_code")}
                for attempt in exc.attempts
            ],
        },
    )


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_request: Request, _exc: IntegrityError) -> JSONResponse:
    # Database constraints are the last line of defence; do not leak SQL detail.
    return JSONResponse(
        status_code=409,
        content={"detail": "The request conflicts with existing records", "code": "conflict"},
    )


@app.get("/health", tags=["system"])
def health() -> JSONResponse:
    """Report API and database reachability without exposing any secrets."""
    database_status = "ok"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - defensive path
        database_status = "unavailable"

    healthy = database_status == "ok"
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "ok" if healthy else "degraded",
            "app": settings.app_name,
            "version": settings.app_version,
            "database": database_status,
            "llm_mode": settings.effective_llm_mode,
        },
    )


app.include_router(api_router)
