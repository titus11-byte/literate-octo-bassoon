import re

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from .supabase_auth import (
    register_user,
    login_user,
    verify_user,
    refresh_user
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
security = HTTPBearer()


class AuthRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        value = value.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("A valid email address is required.")

        return value


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=4096)


@router.post("/register", status_code=201)
def register(data: AuthRequest):
    result = register_user(data.email, data.password)
    user = result.get("user") or result

    return {
        "message": "Registration request processed. Check your email if confirmation is required.",
        "user": {
            "id": user.get("id"),
            "email": user.get("email")
        },
        "confirmation_required": not bool(result.get("access_token"))
    }


@router.post("/login")
def login(data: AuthRequest):
    result = login_user(data.email, data.password)

    return {
        "message": "Login successful.",
        "access_token": result.get("access_token"),
        "refresh_token": result.get("refresh_token"),
        "token_type": result.get("token_type", "bearer"),
        "expires_in": result.get("expires_in"),
        "user": result.get("user")
    }


@router.post("/refresh")
def refresh(data: RefreshRequest):
    result = refresh_user(data.refresh_token)

    return {
        "access_token": result.get("access_token"),
        "refresh_token": result.get("refresh_token"),
        "token_type": result.get("token_type", "bearer"),
        "expires_in": result.get("expires_in")
    }


@router.get("/confirmed", response_class=HTMLResponse)
def email_confirmed():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>M-PESA Analytics Pro - Email Confirmation</title>
      <style>
        body { font-family: Arial, sans-serif; background: #f3f6fa;
               display: grid; place-items: center; min-height: 100vh; margin: 0; }
        main { background: white; padding: 32px; border-radius: 14px;
               max-width: 440px; margin: 20px; text-align: center; }
        h2 { color: #137547; }
        p { color: #384454; line-height: 1.6; }
      </style>
    </head>
    <body>
      <main>
        <h2>Email confirmation complete</h2>
        <p>Your confirmation link has returned to M-PESA Analytics Pro.</p>
        <p>You can now return to the desktop app and sign in using your registered email and password.</p>
        <p>You may close this browser tab.</p>
      </main>
    </body>
    </html>
    """


@router.get("/me")
def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    user = verify_user(credentials.credentials)

    return {
        "authenticated": True,
        "user": {
            "id": user.get("id"),
            "email": user.get("email")
        }
    }
