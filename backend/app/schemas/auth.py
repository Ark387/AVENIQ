from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import UserRole
from app.schemas.common import APIModel


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    shop_name: str = Field(min_length=2, max_length=160)
    currency: str = Field(default="PKR", min_length=2, max_length=8)
    phone: str | None = Field(default=None, max_length=32)


class UserOut(APIModel):
    id: int
    name: str
    email: str
    role: UserRole
    shop_id: int | None
    is_active: bool


class ShopOut(APIModel):
    id: int
    shop_name: str
    currency: str
    owner_id: int | None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
    shop: ShopOut


class LoginOut(TokenOut):
    pass


class MeOut(BaseModel):
    user: UserOut
    shop: ShopOut
