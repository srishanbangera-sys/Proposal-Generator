"""FastAPI application for the Auraa Proposal Portal."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_fastapi_users, build_auth_backend
from .config import Settings, get_settings
from .db import dispose_database, get_async_session, get_engine, get_session_maker
from .dev_seed import ensure_local_dev_bootstrap
from .quotes import ProposalValidationError
from .routes_admin import router as admin_router
from .routes_auth import router as auth_extra_router
from .routes_proposals import router as proposals_router

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "dist"


def create_app(
    *,
    settings: Settings | None = None,
    dist_dir: Path | None = None,
) -> FastAPI:
    resolved_settings = settings if settings is not None else get_settings()
    resolved_dist = dist_dir if dist_dir is not None else DIST_DIR

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Ensure a fresh engine bound to the active server event loop.
        await dispose_database()
        engine = get_engine()
        if resolved_settings.should_auto_bootstrap_local:
            await ensure_local_dev_bootstrap(engine, get_session_maker())
        yield
        await dispose_database()

    app = FastAPI(
        title="Auraa Proposal Portal API",
        version="0.2.0",
        lifespan=lifespan,
        docs_url="/api/docs" if not resolved_settings.is_production else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if not resolved_settings.is_production else None,
    )
    app.dependency_overrides[get_settings] = lambda: resolved_settings

    if resolved_settings.allowed_hosts:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=list(resolved_settings.allowed_hosts),
        )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        if resolved_settings.cookie_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.exception_handler(ProposalValidationError)
    async def handle_proposal_validation_error(
        _request: Request, exc: ProposalValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": exc.message,
                "errors": exc.errors,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Please check your submitted request fields.",
                "errors": {},
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(
        _request: Request, _exc: SQLAlchemyError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Database is unavailable or migrations have not been applied (run 'alembic upgrade head').",
            },
        )

    @app.get("/api/health")
    async def health(
        session: AsyncSession = Depends(get_async_session),
    ) -> JSONResponse:
        try:
            await session.execute(text("SELECT 1"))
            return JSONResponse(
                status_code=200,
                content={
                    "status": "ok",
                    "database": "ok",
                    "environment": resolved_settings.app_env,
                },
            )
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "error",
                    "database": "unavailable",
                    "environment": resolved_settings.app_env,
                },
            )

    # Maintained fastapi-users auth routes (login/logout ONLY; invite-only onboarding, no register router).
    auth_backend = build_auth_backend(resolved_settings)
    users_app = create_fastapi_users(resolved_settings)
    app.include_router(
        users_app.get_auth_router(auth_backend),
        prefix="/api/auth",
        tags=["auth"],
    )
    app.include_router(auth_extra_router)
    app.include_router(proposals_router)
    app.include_router(admin_router)

    @app.api_route(
        "/api/{rest:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
        include_in_schema=False,
    )
    def unknown_api_route(rest: str) -> JSONResponse:
        _ = rest
        return JSONResponse(
            status_code=404,
            content={"detail": "API endpoint not found."},
        )

    # Serve production frontend build (dist/) together with API when present.
    index_file = resolved_dist / "index.html"
    if index_file.is_file():
        assets_dir = resolved_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        dist_root = resolved_dist.resolve()

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API endpoint not found.")

            if full_path:
                candidate = (dist_root / full_path).resolve()
                if candidate.is_file() and candidate.is_relative_to(dist_root):
                    return FileResponse(str(candidate))

            return FileResponse(str(index_file))

    return app


def get_app() -> FastAPI:
    return create_app()


def __getattr__(name: str) -> Any:
    if name == "app":
        return create_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
