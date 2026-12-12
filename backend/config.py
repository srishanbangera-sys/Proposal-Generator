"""Environment-driven settings for the Auraa Proposal Portal."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

_PLACEHOLDER_PREFIXES = ("CHANGE_ME", "REPLACE_WITH", "dev-insecure", "example")


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_env: str
    database_url: str
    auth_secret: str
    cookie_secure: bool
    session_lifetime_seconds: int
    public_base_url: str
    allowed_hosts: tuple[str, ...]
    auto_bootstrap_local: bool | None = None

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def should_auto_bootstrap_local(self) -> bool:
        if not self.is_development:
            return False
        if self.auto_bootstrap_local is not None:
            return self.auto_bootstrap_local
        return self.is_sqlite

    @property
    def sync_database_url(self) -> str:
        if "+asyncpg" in self.database_url:
            return self.database_url.replace("+asyncpg", "+psycopg", 1)
        if "+aiosqlite" in self.database_url:
            return self.database_url.replace("+aiosqlite", "", 1)
        return self.database_url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    app_env = os.environ.get("APP_ENV", "development").strip().lower() or "development"
    if app_env not in {"development", "staging", "production"}:
        raise RuntimeError(
            f"Invalid APP_ENV '{app_env}'. Expected development, staging, or production."
        )

    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        if app_env == "development":
            local_db_path = (PROJECT_ROOT / "auraa_local.db").as_posix()
            database_url = f"sqlite+aiosqlite:///{local_db_path}"
        else:
            raise RuntimeError(
                "DATABASE_URL is required in staging/production. Configure PostgreSQL."
            )

    raw_auto = os.environ.get("AUTO_BOOTSTRAP_LOCAL", "").strip()
    auto_bootstrap_local = _parse_bool(raw_auto, default=False) if raw_auto else None

    auth_secret = os.environ.get("AUTH_SECRET", "").strip()
    if app_env in {"staging", "production"}:
        if (
            len(auth_secret) < 32
            or any(auth_secret.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)
        ):
            raise RuntimeError(
                "AUTH_SECRET must be set to a random 32+ character secret in staging/production."
            )
    elif not auth_secret or any(auth_secret.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES):
        # Local development fallback only when explicitly running APP_ENV=development
        auth_secret = "local-dev-ephemeral-secret-not-for-production"

    cookie_secure = _parse_bool(
        os.environ.get("COOKIE_SECURE"),
        default=(app_env in {"staging", "production"}),
    )
    if app_env == "production" and not cookie_secure:
        raise RuntimeError("COOKIE_SECURE must be true in production (HTTPS required).")

    raw_lifetime = os.environ.get("SESSION_LIFETIME_SECONDS", "28800").strip()
    session_lifetime_seconds = max(300, int(raw_lifetime))

    # A fresh development checkout serves React through Vite until dist exists.
    default_origin = "http://127.0.0.1:8000"
    if app_env == "development" and not (PROJECT_ROOT / "dist" / "index.html").is_file():
        default_origin = "http://localhost:5173"
    public_base_url = (os.environ.get("PUBLIC_BASE_URL", "").strip() or default_origin).rstrip("/")
    raw_hosts = os.environ.get("ALLOWED_HOSTS", "").strip()
    allowed_hosts = tuple(h.strip() for h in raw_hosts.split(",") if h.strip())

    return Settings(
        app_env=app_env,
        database_url=database_url,
        auth_secret=auth_secret,
        cookie_secure=cookie_secure,
        session_lifetime_seconds=session_lifetime_seconds,
        public_base_url=public_base_url,
        allowed_hosts=allowed_hosts,
        auto_bootstrap_local=auto_bootstrap_local,
    )


def clear_settings_cache() -> None:
    get_settings.cache_clear()

