import asyncpg
from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from app.auth import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_refresh_token,
)
from app.db import get_pool
from app.errors import ApiError

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterBody(BaseModel):
    email: EmailStr
    password: str


class LoginBody(BaseModel):
    email: EmailStr
    password: str


class RefreshBody(BaseModel):
    refresh_token: str


class TokensResponse(BaseModel):
    access_token: str
    refresh_token: str


@router.post("/register", status_code=201)
async def register(body: RegisterBody):
    pool = await get_pool()
    try:
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO users (email, password_hash) VALUES ($1, $2)",
                body.email,
                hash_password(body.password),
            )
    except asyncpg.UniqueViolationError:
        raise ApiError("VALIDATION_ERROR", "Пользователь с таким email уже существует", status_code=409)
    return {}


@router.post("/login", response_model=TokensResponse)
async def login(body: LoginBody):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, password_hash FROM users WHERE email = $1",
            body.email,
        )
    if not row or not verify_password(body.password, row["password_hash"]):
        raise ApiError("TOKEN_INVALID", "Неверный email или пароль", status_code=401)
    user_id = str(row["id"])
    return TokensResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


@router.post("/refresh", response_model=TokensResponse)
async def refresh(body: RefreshBody):
    payload = verify_refresh_token(body.refresh_token)
    user_id = payload["sub"]
    return TokensResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )
