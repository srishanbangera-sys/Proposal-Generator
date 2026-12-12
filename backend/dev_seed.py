"""Zero-config local development bootstrap: SQLite schema and sample services.

Only runs when APP_ENV=development and should_auto_bootstrap_local is True.
Never runs in staging or production.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from .catalogue_store import seed_demo_catalogue
from .db import Base


async def ensure_local_dev_bootstrap(
    engine: AsyncEngine,
    session_maker: async_sessionmaker[AsyncSession],
) -> None:
    """Create missing local tables and local sample services."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_maker() as session:
        await seed_demo_catalogue(session)
