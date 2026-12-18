from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.auth import LoginRequest, MeOut, RegisterRequest, ShopOut, TokenOut, UserOut
from app.services.auth import authenticate, get_shop, issue_token, register_owner

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    user, shop = authenticate(db, email=payload.email, password=payload.password)
    token, expires_in = issue_token(user)
    return TokenOut(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
        shop=ShopOut.model_validate(shop),
    )


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenOut:
    user, shop = register_owner(db, payload)
    token, expires_in = issue_token(user)
    return TokenOut(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
        shop=ShopOut.model_validate(shop),
    )


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MeOut:
    shop = get_shop(db, user.shop_id)
    return MeOut(user=UserOut.model_validate(user), shop=ShopOut.model_validate(shop))
