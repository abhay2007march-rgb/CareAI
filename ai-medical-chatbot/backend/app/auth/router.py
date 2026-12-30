
import os
import re

from fastapi import APIRouter, HTTPException, Response, Depends, Cookie
from pydantic import BaseModel, Field

from app.auth.database import create_user, get_user_by_email, get_user_by_id
from app.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


router = APIRouter(prefix="/api/auth", tags=["authentication"])

COOKIE_NAME = "careai_access_token"
COOKIE_SECURE = os.getenv("CAREAI_COOKIE_SECURE", "false").lower() == "true"


class AuthRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=12, max_length=128)


def get_current_user(
    token: str | None = Cookie(default=None, alias=COOKIE_NAME),
):
    if not token:
        raise HTTPException(status_code=401, detail="Please log in.")

    user_id = decode_access_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")

    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User account not found.")

    return user


def set_auth_cookie(response: Response, user_id: str):
    token = create_access_token(user_id)

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="none",
        max_age=1800,
        path="/",
    )


@router.post("/register")
def register(payload: AuthRequest, response: Response):
    email = payload.email.strip().lower()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    if get_user_by_email(email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    try:
        user_id = create_user(email, hash_password(payload.password))
    except Exception:
        raise HTTPException(status_code=500, detail="Could not create your account.")

    set_auth_cookie(response, user_id)

    return {"message": "Account created successfully.", "email": email}


@router.post("/login")
def login(payload: AuthRequest, response: Response):
    user = get_user_by_email(payload.email.strip().lower())

    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    set_auth_cookie(response, user["id"])

    return {"message": "Login successful.", "email": user["email"]}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="none",
    )
    return {"message": "Logged out successfully."}


@router.get("/me")
def get_me(user=Depends(get_current_user)):
    return {"id": user["id"], "email": user["email"]}
