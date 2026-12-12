"""End-to-end portal tests using the zero-config SQLite local runtime."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import pytest

from backend.config import Settings, clear_settings_cache, get_settings
from backend.dev_seed import LOCAL_DEMO_ACCOUNTS
from backend.main import create_app


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        pytest.skip("pdftotext binary not available on PATH")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(pdf_bytes)
        tmp_path = Path(tmp.name)
    try:
        result = subprocess.run(
            [pdftotext, "-layout", str(tmp_path), "-"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return result.stdout
    finally:
        tmp_path.unlink(missing_ok=True)


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    client.cookies.clear()
    resp = client.post(
        "/api/auth/login",
        data={"username": email, "password": password},
    )
    assert resp.status_code in (200, 204)
    token = resp.cookies.get("auraa_session")
    assert token
    client.cookies.clear()
    return {"auraa_session": token}


def test_default_settings_use_sqlite_without_env():
    old_db = os.environ.pop("DATABASE_URL", None)
    old_env = os.environ.pop("APP_ENV", None)
    clear_settings_cache()
    try:
        settings = get_settings()
        assert settings.is_development is True
        assert settings.is_sqlite is True
        assert settings.should_auto_bootstrap_local is True
        assert settings.database_url.startswith("sqlite+aiosqlite:///")
    finally:
        clear_settings_cache()
        if old_db is not None:
            os.environ["DATABASE_URL"] = old_db
        if old_env is not None:
            os.environ["APP_ENV"] = old_env


def test_local_sqlite_auto_bootstrap_and_full_portal_flow(tmp_path):
    db_file = tmp_path / "auraa_test_local.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    old_db = os.environ.get("DATABASE_URL")
    old_env = os.environ.get("APP_ENV")
    os.environ["APP_ENV"] = "development"
    os.environ["DATABASE_URL"] = db_url
    clear_settings_cache()

    try:
        settings = Settings(
            app_env="development",
            database_url=db_url,
            auth_secret="local-test-secret-minimum-32-characters-long",
            cookie_secure=False,
            session_lifetime_seconds=3600,
            public_base_url="http://testserver",
            allowed_hosts=("testserver", "127.0.0.1", "localhost"),
        )
        app = create_app(settings=settings)

        with TestClient(app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["database"] == "ok"

            demo_resp = client.get("/api/auth/demo-accounts")
            assert demo_resp.status_code == 200
            demo_list = demo_resp.json()["accounts"]
            assert len(demo_list) == len(LOCAL_DEMO_ACCOUNTS)

            client_acc = next(a for a in demo_list if a["role"] == "client")
            admin_acc = next(a for a in demo_list if a["role"] == "admin")

            client_cookies = _login(client, client_acc["email"], client_acc["password"])
            admin_cookies = _login(client, admin_acc["email"], admin_acc["password"])

            # Client creates ₹10,000 Fit-to-budget draft (Growth ₹9,000) & submits
            draft = client.post(
                "/api/proposals",
                cookies=client_cookies,
                json={
                    "clientName": "Demo Café",
                    "serviceId": "social-media-management",
                    "budgetInr": "10000",
                    "pricingMode": "fit_to_budget",
                    "validUntil": "2026-12-31",
                },
            )
            assert draft.status_code == 201
            prop_id = draft.json()["id"]
            assert draft.json()["quote"]["totalInr"] == 9000

            assert (
                client.post(f"/api/proposals/{prop_id}/submit", cookies=client_cookies).status_code
                == 200
            )

            # Invite a second client interactively via Admin endpoint & verify isolation
            inv_b = client.post(
                "/api/admin/invites",
                cookies=admin_cookies,
                json={
                    "email": "second@auraa.local",
                    "role": "client",
                    "fullName": "Second Client",
                    "businessName": "Second Roasters",
                },
            )
            assert inv_b.status_code == 201
            token_b = parse_qs(urlparse(inv_b.json()["inviteUrl"]).query)["token"][0]
            assert (
                client.post(
                    "/api/auth/accept-invite",
                    json={"token": token_b, "password": "SecondClientPass!1"},
                ).status_code
                == 201
            )
            client_b_cookies = _login(client, "second@auraa.local", "SecondClientPass!1")
            assert client.get(f"/api/proposals/{prop_id}", cookies=client_b_cookies).status_code == 404
            assert client.get("/api/admin/proposals", cookies=client_b_cookies).status_code == 403

            # Admin requests changes with internal note; client adds 1 post (₹10,000) & resubmits
            req_changes = client.post(
                f"/api/admin/proposals/{prop_id}/request-changes",
                cookies=admin_cookies,
                json={
                    "clientFeedback": "Please add 1 extra post.",
                    "internalNotes": "LOCAL_INTERNAL_NOTE_ONLY",
                },
            )
            assert req_changes.status_code == 200
            client_view = client.get(f"/api/proposals/{prop_id}", cookies=client_cookies)
            assert "LOCAL_INTERNAL_NOTE_ONLY" not in client_view.text

            revised = client.patch(
                f"/api/proposals/{prop_id}",
                cookies=client_cookies,
                json={
                    "clientName": "Demo Café",
                    "serviceId": "social-media-management",
                    "budgetInr": "10000",
                    "pricingMode": "fit_to_budget",
                    "customQuantities": {"post": 7, "reel": 2},
                    "objective": "Holiday social push.",
                    "timelineText": "Week 1: Kickoff\nWeek 2: Publish",
                    "validUntil": "2026-12-31",
                },
            )
            assert revised.status_code == 200
            assert revised.json()["quote"]["totalInr"] == 10000
            assert (
                client.post(f"/api/proposals/{prop_id}/submit", cookies=client_cookies).status_code
                == 200
            )

            # Admin approves -> client downloads PDF -> verify ₹10,000 + ₹ symbol
            approved = client.post(
                f"/api/admin/proposals/{prop_id}/approve",
                cookies=admin_cookies,
                json={},
            )
            assert approved.status_code == 200

            pdf_resp = client.get(f"/api/proposals/{prop_id}/pdf", cookies=client_cookies)
            assert pdf_resp.status_code == 200
            text = _extract_pdf_text(pdf_resp.content)
            assert "Demo Café" in text
            assert "₹10,000" in text
            assert "LOCAL_INTERNAL_NOTE_ONLY" not in text

            # Logout invalidates session
            client.post("/api/auth/logout", cookies=client_cookies)
            assert client.get("/api/proposals", cookies=client_cookies).status_code == 401
    finally:
        clear_settings_cache()
        if old_db is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db
        if old_env is None:
            os.environ.pop("APP_ENV", None)
        else:
            os.environ["APP_ENV"] = old_env

