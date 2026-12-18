"""Phase 0 dependency smoke test for AVENIQ.

Proves the third-party stack actually works on this interpreter, not just
that it imports: a real SQLAlchemy transaction with FK enforcement, a real
LangGraph run checkpointed to SQLite with an interrupt/resume cycle (the
mechanism the approval workflow depends on), provider client construction,
password hashing and JWT round-trip.

No business features, no network calls, no API keys required.
Run: .venv/Scripts/python.exe scripts/smoke_stack.py
"""

import json
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

RESULTS: list[dict[str, object]] = []


# Module-level SQLAlchemy models: Mapped[...] annotations are resolved in the
# module namespace, so declaring them inside a function would fail.
from sqlalchemy import ForeignKey, String  # noqa: E402
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship  # noqa: E402


class _SqlAlchemyBase(DeclarativeBase):
    pass


class SmokeParent(_SqlAlchemyBase):
    __tablename__ = "smoke_parents"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    children: Mapped[list["SmokeChild"]] = relationship(back_populates="parent")


class SmokeChild(_SqlAlchemyBase):
    __tablename__ = "smoke_children"
    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("smoke_parents.id"))
    parent: Mapped[SmokeParent] = relationship(back_populates="children")


def check(name: str):
    def register(fn):
        try:
            detail = fn()
            RESULTS.append({"check": name, "status": "pass", "detail": detail})
        except Exception as exc:  # noqa: BLE001 - smoke test reports everything
            RESULTS.append(
                {"check": name, "status": "fail", "detail": f"{type(exc).__name__}: {exc}"}
            )
        return fn

    return register


@check("fastapi app serves a request")
def _fastapi():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()

    @app.get("/ping")
    def ping():
        return {"pong": True}

    response = TestClient(app).get("/ping")
    assert response.status_code == 200 and response.json() == {"pong": True}
    return "200 OK"


@check("pydantic v2 + pydantic-settings load env config")
def _pydantic():
    from pydantic import BaseModel, Field
    from pydantic_settings import BaseSettings

    class Item(BaseModel):
        name: str
        price: float = Field(gt=0)

    class Cfg(BaseSettings):
        aveniq_currency: str = "PKR"

    assert Item(name="x", price=1.5).name == "x"
    assert Cfg().aveniq_currency == "PKR"
    return "validation + defaults ok"


@check("sqlalchemy 2.x with SQLite foreign keys and rolled-back transaction")
def _sqlalchemy():
    from sqlalchemy import create_engine, event, func, select
    from sqlalchemy.orm import sessionmaker

    with tempfile.TemporaryDirectory() as tmp:
        engine = create_engine(f"sqlite:///{Path(tmp) / 'smoke.db'}")
        event.listen(
            engine,
            "connect",
            lambda c, _r: c.execute("PRAGMA foreign_keys=ON"),
        )
        _SqlAlchemyBase.metadata.create_all(engine)
        Session = sessionmaker(bind=engine, expire_on_commit=False)
        with Session() as session:
            parent = SmokeParent(name="shop")
            parent.children.append(SmokeChild())
            session.add(parent)
            session.commit()
            assert session.scalar(select(func.count()).select_from(SmokeChild)) == 1
        # A FK violation must be rejected by SQLite itself.
        rejected = False
        try:
            with Session() as session:
                session.add(SmokeChild(parent_id=999))
                session.commit()
        except Exception:
            rejected = True
        assert rejected, "foreign key enforcement is off"
        # Windows keeps the SQLite file locked until the engine pool is closed.
        # Test fixtures must dispose engines before removing their database.
        engine.dispose()
        return "FK enforced, commit + rollback ok"


@check("langgraph compile + SQLite checkpointer + interrupt/resume")
def _langgraph():
    from typing import TypedDict

    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command, interrupt

    class State(TypedDict, total=False):
        stage: str
        approved: bool

    def approval_gate(state: State) -> State:
        if "approved" not in state:
            decision = interrupt({"action_type": "RECORD_PAYMENT", "amount": 1500})
            return {"approved": bool(decision)}
        return {"stage": "already_decided"}

    builder = StateGraph(State)
    builder.add_node("approval_gate", approval_gate)
    builder.add_edge(START, "approval_gate")
    builder.add_edge("approval_gate", END)

    with tempfile.TemporaryDirectory() as tmp:
        conn = sqlite3.connect(str(Path(tmp) / "checkpoints.db"), check_same_thread=False)
        graph = builder.compile(checkpointer=SqliteSaver(conn))
        config = {"configurable": {"thread_id": "phase0-thread"}}

        first = graph.invoke({"stage": "start"}, config)
        assert "__interrupt__" in first, "graph did not pause at interrupt()"
        payload = first["__interrupt__"][0].value
        assert payload["action_type"] == "RECORD_PAYMENT"

        resumed = graph.invoke(Command(resume=True), config)
        assert resumed["approved"] is True, "resume did not deliver the decision"

        # State must survive in SQLite, proving checkpoint persistence.
        snapshot = graph.get_state(config)
        assert snapshot.values["approved"] is True
        conn.close()
    return "paused -> persisted -> resumed"


@check("langchain-core structured output schema")
def _langchain_core():
    from pydantic import BaseModel
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.utils.function_calling import convert_to_openai_tool

    class AgentDecision(BaseModel):
        intent: str
        agent: str

    prompt = ChatPromptTemplate.from_messages([("system", "route: {text}")])
    rendered = prompt.invoke({"text": "kaun si products ka stock kam hai?"})
    tool_schema = convert_to_openai_tool(AgentDecision)
    assert "kaun si products" in rendered.to_string()
    assert tool_schema["function"]["name"] == "AgentDecision"
    return "prompt + tool schema ok"


@check("groq and gemini chat clients construct offline")
def _providers():
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_groq import ChatGroq

    groq = ChatGroq(model="llama-3.3-70b-versatile", api_key="phase0-smoke-key", temperature=0)
    gemini = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash", google_api_key="phase0-smoke-key", temperature=0
    )
    assert groq.model_name == "llama-3.3-70b-versatile"
    assert gemini.model == "gemini-2.0-flash"
    return "clients instantiate without network"


@check("bcrypt password hashing + PyJWT round-trip")
def _security():
    import bcrypt
    import jwt

    digest = bcrypt.hashpw(b"owner-password", bcrypt.gensalt(rounds=12))
    assert bcrypt.checkpw(b"owner-password", digest)
    assert not bcrypt.checkpw(b"wrong", digest)

    secret = "phase0-secret"
    token = jwt.encode(
        {"sub": "1", "role": "OWNER", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )
    claims = jwt.decode(token, secret, algorithms=["HS256"])
    assert claims["role"] == "OWNER"
    return "bcrypt cost 12, HS256 verified"


def main() -> int:
    if not RESULTS:
        print("no checks registered", file=sys.stderr)
        return 1
    failed = [r for r in RESULTS if r["status"] == "fail"]
    print(json.dumps({"python": sys.version.split()[0], "results": RESULTS}, indent=2))
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
