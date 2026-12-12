"""Zero-config local development bootstrap: SQLite schema, demo services, and test users.

Only runs when APP_ENV=development and should_auto_bootstrap_local is True.
Never runs in staging or production.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from .auth import password_helper
from .catalogue_store import seed_demo_catalogue
from .db import Base
from .models import User

LOCAL_DEMO_ACCOUNTS: tuple[dict[str, str], ...] = (
    {
        "role": "client",
        "label": "Client account (Demo Café)",
        "email": "client@auraa.local",
        "password": "AuraaClient123!",
        "full_name": "Asha Cafe",
        "business_name": "Demo Café",
    },
    {
        "role": "admin",
        "label": "Admin account (Maya Admin)",
        "email": "admin@auraa.local",
        "password": "AuraaAdmin123!",
        "full_name": "Maya Admin",
        "business_name": "",
    },
)


async def ensure_local_dev_bootstrap(
    engine: AsyncEngine,
    session_maker: async_sessionmaker[AsyncSession],
) -> None:
    """Create missing local tables, demo services, and ready-to-use local test accounts."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_maker() as session:
        await seed_demo_catalogue(session)

        for account in LOCAL_DEMO_ACCOUNTS:
            existing = await session.scalar(
                select(User).where(User.email == account["email"])
            )
            if existing is not None:
                continue

            is_admin = account["role"] == "admin"
            session.add(
                User(
                    email=account["email"],
                    hashed_password=password_helper.hash(account["password"]),
                    is_active=True,
                    is_superuser=is_admin,
                    is_verified=True,
                    role=account["role"],
                    full_name=account["full_name"],
                    business_name=account["business_name"] or None,
                )
            )
        await session.commit()

