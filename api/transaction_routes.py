from uuid import UUID
from decimal import Decimal
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from .supabase_auth import supabase_request, verify_user

router = APIRouter(
    prefix="/cloud/transactions",
    tags=["Cloud Transactions"]
)

security = HTTPBearer()


class TransactionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_code: str | None = Field(default=None, max_length=100)
    amount: Decimal = Field(ge=0, max_digits=15, decimal_places=2)
    phone_number: str | None = Field(default=None, max_length=30)
    recipient: str | None = Field(default=None, max_length=200)
    transaction_date: datetime | None = None
    message: str | None = Field(default=None, max_length=10000)
    message_hash: str | None = Field(default=None, max_length=128)
    transaction_type: str = Field(default="UNCLASSIFIED", max_length=40)
    transaction_cost: Decimal | None = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    account_balance: Decimal | None = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )


class TransactionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_code: str | None = Field(default=None, max_length=100)
    amount: Decimal | None = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    phone_number: str | None = Field(default=None, max_length=30)
    recipient: str | None = Field(default=None, max_length=200)
    transaction_date: datetime | None = None
    message: str | None = Field(default=None, max_length=10000)
    message_hash: str | None = Field(default=None, max_length=128)
    transaction_type: str | None = Field(default=None, max_length=40)
    transaction_cost: Decimal | None = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    account_balance: Decimal | None = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )


def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    user = verify_user(credentials.credentials)
    user_id = user.get("id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid user session."
        )

    return user_id, credentials.credentials


@router.get("")
def list_cloud_transactions(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    session=Depends(get_authenticated_user)
):
    user_id, token = session

    return supabase_request(
        "GET",
        "/rest/v1/mpesa_transactions"
        f"?select=*&user_id=eq.{user_id}"
        "&order=created_at.desc"
        f"&limit={limit}&offset={offset}",
        access_token=token
    )


@router.post("", status_code=201)
def create_cloud_transaction(
    data: TransactionCreate,
    session=Depends(get_authenticated_user)
):
    user_id, token = session

    payload = data.model_dump(mode="json", exclude_none=True)
    payload["user_id"] = user_id

    return supabase_request(
        "POST",
        "/rest/v1/mpesa_transactions",
        body=payload,
        access_token=token
    )


@router.patch("/{transaction_id}")
def update_cloud_transaction(
    transaction_id: UUID,
    data: TransactionUpdate,
    session=Depends(get_authenticated_user)
):
    user_id, token = session

    payload = data.model_dump(
        mode="json",
        exclude_unset=True
    )

    if not payload:
        raise HTTPException(
            status_code=400,
            detail="No transaction changes were provided."
        )

    return supabase_request(
        "PATCH",
        "/rest/v1/mpesa_transactions"
        f"?id=eq.{transaction_id}&user_id=eq.{user_id}",
        body=payload,
        access_token=token
    )


@router.delete("/{transaction_id}")
def delete_cloud_transaction(
    transaction_id: UUID,
    session=Depends(get_authenticated_user)
):
    user_id, token = session

    return supabase_request(
        "DELETE",
        "/rest/v1/mpesa_transactions"
        f"?id=eq.{transaction_id}&user_id=eq.{user_id}",
        access_token=token
    )
