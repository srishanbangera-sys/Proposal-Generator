"""Authentication session inspection and invite-only onboarding routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import accept_user_invite, get_valid_invite_by_token, require_active_user
from .config import Settings, get_settings
from .db import get_async_session
from .dev_seed import LOCAL_DEMO_ACCOUNTS
from .models import User
from .serializers import serialize_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


class AcceptInviteRequest(BaseModel):
    token: str
    password: str
    fullName: str | None = None
    businessName: str | None = None


@router.get("/demo-accounts")
async def get_local_demo_accounts(
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Return ready-to-use test credentials in zero-config local dev mode only."""
    if not settings.should_auto_bootstrap_local:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local demo accounts are disabled.",
        )
    return {
        "enabled": True,
        "accounts": [
            {
                "role": acc["role"],
                "label": acc["label"],
                "email": acc["email"],
                "password": acc["password"],
            }
            for acc in LOCAL_DEMO_ACCOUNTS
        ],
    }


@router.get("/me")
async def get_current_user_profile(
    user: User = Depends(require_active_user),
) -> dict[str, Any]:
    return serialize_user(user)


@router.get("/invites/{token}")
async def inspect_invite(
    token: str,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    invite = await get_valid_invite_by_token(session, token)
    if invite is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This invite link is invalid, already used, or expired.",
        )
    return {
        "email": invite.email,
        "role": invite.role,
        "fullName": invite.full_name,
        "businessName": invite.business_name,
        "expiresAt": invite.expires_at.isoformat(),
    }


@router.post("/accept-invite", status_code=status.HTTP_201_CREATED)
async def accept_invite_endpoint(
    payload: AcceptInviteRequest,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    try:
        user = await accept_user_invite(
            session,
            raw_token=payload.token,
            password=payload.password,
            full_name=payload.fullName,
            business_name=payload.businessName,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    return serialize_user(user)
