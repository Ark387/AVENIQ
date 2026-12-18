"""Authentication and shop onboarding."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AuthError, ConflictError, ValidationError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Shop, User, UserRole
from app.schemas.auth import RegisterRequest


def normalise_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == normalise_email(email)))


def register_owner(db: Session, payload: RegisterRequest) -> tuple[User, Shop]:
    """Create a new shop and its owner account (self-serve onboarding)."""
    email = normalise_email(payload.email)
    if get_user_by_email(db, email) is not None:
        raise ConflictError("An account with this email already exists", code="email_taken")

    shop = Shop(shop_name=payload.shop_name.strip(), currency=payload.currency.upper())
    db.add(shop)
    db.flush()

    user = User(
        shop_id=shop.id,
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=UserRole.OWNER,
        is_active=True,
    )
    db.add(user)
    db.flush()
    shop.owner_id = user.id

    db.commit()
    db.refresh(user)
    db.refresh(shop)
    return user, shop


def authenticate(db: Session, *, email: str, password: str) -> tuple[User, Shop]:
    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.password_hash):
        # Deliberately identical message: never reveal which part was wrong.
        raise AuthError("Incorrect email or password", code="invalid_credentials")
    if not user.is_active:
        raise AuthError("This account is disabled", code="account_disabled")
    if user.shop_id is None:
        raise ValidationError("Account is not linked to a shop")
    shop = db.get(Shop, user.shop_id)
    if shop is None:
        raise ValidationError("Shop not found for this account")
    return user, shop


def issue_token(user: User) -> tuple[str, int]:
    return create_access_token(subject=user.id, shop_id=user.shop_id, role=user.role.value)


def get_shop(db: Session, shop_id: int) -> Shop:
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise ValidationError("Shop not found")
    return shop
