from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.agents.container import AgentContainer
from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import build_engine, get_db
from app.main import app
from app.models import Category, Customer, Product, Shop, User, UserRole


@pytest.fixture()
def db_engine(tmp_path):
    engine = build_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session_factory(db_engine):
    return sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False, future=True)


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def ai_client(client, session_factory, tmp_path):
    """App client whose agent container runs on the test DB and a temp checkpoint."""
    settings = Settings(
        llm_mode="mock",
        checkpoint_database_url=f"sqlite:///{(tmp_path / 'ai-checkpoints.db').as_posix()}",
        agent_queue_capacity=8,
    )
    container = AgentContainer(session_factory=session_factory, settings=settings)
    container.start()
    previous = app.state.agents
    app.state.agents = container
    previous.close()
    try:
        yield client
    finally:
        app.state.agents = previous
        container.close()


def _headers(user: User) -> dict[str, str]:
    token, _expires = create_access_token(subject=user.id, shop_id=user.shop_id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def _seed_shop(
    session: Session,
    *,
    shop_name: str,
    email_prefix: str,
    sku: str,
    phone: str,
    stock: int = 10,
) -> dict:
    shop = Shop(shop_name=shop_name, currency="PKR")
    session.add(shop)
    session.flush()

    owner = User(
        shop_id=shop.id,
        name=f"{shop_name} Owner",
        email=f"owner-{email_prefix}@aveniqtest.com",
        password_hash=hash_password("Owner123!"),
        role=UserRole.OWNER,
    )
    staff = User(
        shop_id=shop.id,
        name=f"{shop_name} Staff",
        email=f"staff-{email_prefix}@aveniqtest.com",
        password_hash=hash_password("Staff123!"),
        role=UserRole.STAFF,
    )
    session.add_all([owner, staff])
    session.flush()
    shop.owner_id = owner.id

    category = Category(shop_id=shop.id, name="Shirts")
    customer = Customer(shop_id=shop.id, name="Ali Raza", phone=phone)
    session.add_all([category, customer])
    session.flush()

    product = Product(
        shop_id=shop.id,
        category_id=category.id,
        sku=sku,
        name="Blue Shirt",
        price=Decimal("1000.00"),
        cost_price=Decimal("700.00"),
        stock_quantity=stock,
        reorder_level=3,
    )
    session.add(product)
    session.commit()

    return {
        "shop_id": shop.id,
        "product_id": product.id,
        "customer_id": customer.id,
        "owner_id": owner.id,
        "staff_id": staff.id,
        "owner_headers": _headers(owner),
        "staff_headers": _headers(staff),
    }


@pytest.fixture()
def demo(session_factory) -> dict:
    """Shop A with one product (1000.00, stock 10) and one customer."""
    with session_factory() as session:
        return _seed_shop(
            session, shop_name="Demo Shop", email_prefix="a", sku="SH-A-1", phone="0300-0000001"
        )


@pytest.fixture()
def other_shop(session_factory) -> dict:
    """An unrelated shop, used for isolation tests."""
    with session_factory() as session:
        return _seed_shop(
            session, shop_name="Other Shop", email_prefix="b", sku="SH-B-1", phone="0300-0000002"
        )
