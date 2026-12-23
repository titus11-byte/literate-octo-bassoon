from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import HTTPException


ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
EMAIL_CONFIRMATION_REDIRECT = "http://127.0.0.1:8000/auth/confirmed"


def load_settings():
    if not ENV_FILE.exists():
        raise HTTPException(status_code=500, detail="Supabase configuration file is missing.")

    settings = {}

    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            settings[name.strip()] = value.strip().strip('"').strip("'")

    url = settings.get("SUPABASE_URL", "").rstrip("/")
    key = settings.get("SUPABASE_PUBLISHABLE_KEY", "")

    if not url.startswith("https://") or not key.startswith("sb_publishable_"):
        raise HTTPException(status_code=500, detail="Supabase configuration is invalid.")

    return url, key


def supabase_request(method, endpoint, body=None, access_token=None):
    url, key = load_settings()

    headers = {
        "apikey": key,
        "Content-Type": "application/json"
    }

    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    try:
        with httpx.Client(timeout=20) as client:
            response = client.request(
                method,
                f"{url}{endpoint}",
                headers=headers,
                json=body
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Supabase request timed out.")
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not communicate with Supabase.")

    try:
        data = response.json()
    except ValueError:
        data = {}

    if not response.is_success:
        message = (
            data.get("msg")
            or data.get("message")
            or data.get("error_description")
            or "Supabase authentication request failed."
        )
        status = response.status_code
        if status >= 500:
            status = 502
        raise HTTPException(status_code=status, detail=message)

    return data


def register_user(email, password):
    redirect = quote(EMAIL_CONFIRMATION_REDIRECT, safe="")
    return supabase_request(
        "POST",
        "/auth/v1/signup?redirect_to=" + redirect,
        body={
            "email": email,
            "password": password
        }
    )


def login_user(email, password):
    return supabase_request(
        "POST",
        "/auth/v1/token?grant_type=password",
        body={
            "email": email,
            "password": password
        }
    )


def verify_user(access_token):
    return supabase_request(
        "GET",
        "/auth/v1/user",
        access_token=access_token
    )

def refresh_user(refresh_token):
    return supabase_request(
        "POST",
        "/auth/v1/token?grant_type=refresh_token",
        body={"refresh_token": refresh_token}
    )
