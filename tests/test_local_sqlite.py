"""End-to-end portal tests using the zero-config SQLite local runtime."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import secrets
import sys
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import pytest

from backend.config import Settings, clear_settings_cache, get_settings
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


@pytest.mark.parametrize("reset_scope", [False, True])
def test_local_sqlite_auto_bootstrap_and_full_portal_flow(tmp_path, reset_scope):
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

            assert client.get("/api/auth/demo-accounts").status_code == 404

            def invited_account(role):
                account = {"email": f"{role}@example.org", "password": secrets.token_urlsafe(20)}
                invite = subprocess.check_output([
                    sys.executable, "-m", "backend.cli", "invite", "--role", role,
                    "--email", account["email"], "--name", f"Test {role}",
                ], text=True)
                token = parse_qs(urlparse(invite.splitlines()[-1].strip()).query)["token"][0]
                accepted = client.post("/api/auth/accept-invite", json={
                    "token": token, "password": account["password"],
                })
                assert accepted.status_code == 201
                return account

            client_acc = invited_account("client")
            admin_acc = invited_account("admin")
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
            pdf_url = f"/api/proposals/{prop_id}/pdf"
            assert client.get(pdf_url, cookies=client_cookies).status_code == 403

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

            # Omission retains a custom scope. Explicit null restores the package.
            if reset_scope:
                patch_url = f"/api/admin/proposals/{prop_id}"
                reset = client.patch(patch_url, cookies=admin_cookies, json={"customQuantities": None})
                assert reset.json()["quote"]["totalInr"] == 9000
                restored = client.patch(patch_url, cookies=admin_cookies,
                                        json={"customQuantities": {"post": 7, "reel": 2}})
                assert restored.json()["quote"]["totalInr"] == 10000
            approved = client.post(
                f"/api/admin/proposals/{prop_id}/approve",
                cookies=admin_cookies,
                json={"customQuantities": None} if reset_scope else {},
            )
            assert approved.status_code == 200

            assert client.get(pdf_url, cookies=client_b_cookies).status_code == 404
            pdf_resp = client.get(pdf_url, cookies=client_cookies)
            assert pdf_resp.status_code == 200
            text = _extract_pdf_text(pdf_resp.content)
            assert "Demo Café" in text
            expected_total = "₹9,000" if reset_scope else "₹10,000"
            assert approved.json()["quote"]["totalFormatted"] == expected_total
            assert expected_total in text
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

