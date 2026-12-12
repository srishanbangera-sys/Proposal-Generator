"""Authentication, role enforcement, and invite-only onboarding using fastapi-users."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import uuid

from fastapi import Depends, HTTPException, status
from fastapi_users import BaseUserManager, FastAPIUsers, InvalidPasswordException, UUIDIDMixin
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from fastapi_users.authentication.strategy.db import DatabaseStrategy
from fastapi_users.password import PasswordHelper
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyAccessTokenDatabase
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import Settings, get_settings
from .db import get_async_session
from .models import AccessToken, Invite, User

_MIN_PASSWORD_LEN = 10
_INVITE_TTL_DAYS = 7
password_helper = PasswordHelper()


def hash_invite_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    """Managed user lifecycle without public self-registration."""

    def __init__(
        self,
        user_db: SQLAlchemyUserDatabase[User, uuid.UUID],
        secret: str,
    ) -> None:
        super().__init__(user_db, password_helper=password_helper)
        self.reset_password_token_secret = secret
        self.verification_token_secret = secret

    async def validate_password(self, password: str, user: User | object) -> None:
        if len(password) < _MIN_PASSWORD_LEN:
            raise InvalidPasswordException(
                reason=f"Password must be at least {_MIN_PASSWORD_LEN} characters long."
            )
        email = getattr(user, "email", "") or ""
        if email and email.lower() in password.lower():
            raise InvalidPasswordException(
                reason="Password cannot contain your email address."
            )


async def get_user_db(
    session: AsyncSession = Depends(get_async_session),
) -> AsyncGenerator[SQLAlchemyUserDatabase[User, uuid.UUID], None]:
    yield SQLAlchemyUserDatabase(session, User)


async def get_access_token_db(
    session: AsyncSession = Depends(get_async_session),
) -> AsyncGenerator[SQLAlchemyAccessTokenDatabase[AccessToken], None]:
    yield SQLAlchemyAccessTokenDatabase(session, AccessToken)


async def get_user_manager(
    user_db: SQLAlchemyUserDatabase[User, uuid.UUID] = Depends(get_user_db),
    settings: Settings = Depends(get_settings),
) -> AsyncGenerator[UserManager, None]:
    yield UserManager(user_db, secret=settings.auth_secret)


def get_database_strategy(
    access_token_db: SQLAlchemyAccessTokenDatabase[AccessToken] = Depends(
        get_access_token_db
    ),
    settings: Settings = Depends(get_settings),
) -> DatabaseStrategy:
    return DatabaseStrategy(
        access_token_db,
        lifetime_seconds=settings.session_lifetime_seconds,
    )


def build_auth_backend(settings: Settings) -> AuthenticationBackend:
    cookie_transport = CookieTransport(
        cookie_name="auraa_session",
        cookie_max_age=settings.session_lifetime_seconds,
        cookie_secure=settings.cookie_secure,
        cookie_httponly=True,
        cookie_samesite="lax",
    )
    return AuthenticationBackend(
        name="database_cookie",
        transport=cookie_transport,
        get_strategy=get_database_strategy,
    )


def create_fastapi_users(settings: Settings) -> FastAPIUsers[User, uuid.UUID]:
    auth_backend = build_auth_backend(settings)
    return FastAPIUsers[User, uuid.UUID](get_user_manager, [auth_backend])


# Module-level dependency helper bound to a shared auth backend name; transport reads Settings cleanly.
_default_settings = None
try:
    _default_settings = get_settings()
except RuntimeError:
    # Allows unit-test modules to import auth helpers before configuring DATABASE_URL.
    _default_settings = None

fastapi_users = FastAPIUsers[User, uuid.UUID](
    get_user_manager,
    [
        AuthenticationBackend(
            name="database_cookie",
            transport=CookieTransport(
                cookie_name="auraa_session",
                cookie_max_age=28800,
                cookie_secure=False,
                cookie_httponly=True,
                cookie_samesite="lax",
            ),
            get_strategy=get_database_strategy,
        )
    ],
)

require_active_user = fastapi_users.current_user(active=True)


async def require_admin(user: User = Depends(require_active_user)) -> User:
    if user.role != "admin" or not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required.",
        )
    return user


async def create_user_invite(
    session: AsyncSession,
    *,
    email: str,
    role: str,
    full_name: str,
    business_name: str | None = None,
    invited_by_id: uuid.UUID | None = None,
    ttl_days: int = _INVITE_TTL_DAYS,
) -> tuple[Invite, str]:
    """Create a single-use invite token; returns (Invite, raw_token)."""
    normalized_email = email.strip().lower()
    if role not in {"client", "admin"}:
        raise ValueError("Role must be 'client' or 'admin'.")
    if not normalized_email or "@" not in normalized_email:
        raise ValueError("Enter a valid email address.")
    cleaned_name = " ".join(full_name.strip().split())
    if not cleaned_name:
        raise ValueError("Enter the invited person's full name.")

    existing_user = await session.scalar(
        select(User).where(User.email == normalized_email)
    )
    if existing_user is not None:
        raise ValueError("An account with this email already exists.")

    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_invite_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=ttl_days)
    cleaned_business = " ".join(business_name.strip().split()) if business_name else None

    invite = Invite(
        email=normalized_email,
        role=role,
        full_name=cleaned_name,
        business_name=cleaned_business or None,
        token_hash=token_hash,
        invited_by_id=invited_by_id,
        expires_at=expires_at,
    )
    session.add(invite)
    await session.commit()
    await session.refresh(invite)
    return invite, raw_token


async def get_valid_invite_by_token(
    session: AsyncSession, raw_token: str
) -> Invite | None:
    if not raw_token or len(raw_token) < 16:
        return None
    token_hash = hash_invite_token(raw_token.strip())
    invite = await session.scalar(
        select(Invite).where(Invite.token_hash == token_hash)
    )
    if invite is None or invite.accepted_at is not None:
        return None
    expires_at = (
        invite.expires_at
        if invite.expires_at.tzinfo is not None
        else invite.expires_at.replace(tzinfo=timezone.utc)
    )
    if expires_at <= datetime.now(timezone.utc):
        return None
    return invite


async def accept_user_invite(
    session: AsyncSession,
    *,
    raw_token: str,
    password: str,
    full_name: str | None = None,
    business_name: str | None = None,
) -> User:
    invite = await get_valid_invite_by_token(session, raw_token)
    if invite is None:
        raise ValueError("This invite link is invalid, already used, or expired.")

    if len(password) < _MIN_PASSWORD_LEN:
        raise ValueError(
            f"Password must be at least {_MIN_PASSWORD_LEN} characters long."
        )
    if invite.email in password.lower():
        raise ValueError("Password cannot contain your email address.")

    existing = await session.scalar(select(User).where(User.email == invite.email))
    if existing is not None:
        raise ValueError("An account with this email already exists.")

    resolved_name = (
        " ".join(full_name.strip().split()) if full_name and full_name.strip() else invite.full_name
    )
    resolved_business = (
        " ".join(business_name.strip().split())
        if business_name is not None and business_name.strip()
        else invite.business_name
    )

    user = User(
        email=invite.email,
        hashed_password=password_helper.hash(password),
        is_active=True,
        is_superuser=(invite.role == "admin"),
        is_verified=True,
        role=invite.role,
        full_name=resolved_name,
        business_name=resolved_business,
    )
    session.add(user)
    invite.accepted_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(user)
    return user

