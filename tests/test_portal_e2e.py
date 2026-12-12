"""PostgreSQL end-to-end portal tests: auth, ownership isolation, workflow, immutable PDF snapshots."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import parse_qs, urlparse

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from backend.auth import create_user_invite
from backend.catalogue_store import seed_demo_catalogue
from backend.config import Settings, clear_settings_cache
from backend.db import configure_database, dispose_database, get_session_maker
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


def _get_test_db_url() -> str | None:
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        return None
    url = make_url(value)
    if url.drivername != "postgresql+asyncpg" or not (url.database or "").endswith("_test"):
        raise ValueError("Use a disposable PostgreSQL database whose name ends in _test.")
    return value


def test_portal_db_has_no_runtime_fallback(monkeypatch):
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://localhost/application")
    assert _get_test_db_url() is None


@pytest.mark.parametrize("value", [
    "postgresql+asyncpg://localhost/auraa",
    "sqlite+aiosqlite:///auraa_test",
])
def test_portal_db_rejects_non_test_targets(monkeypatch, value):
    monkeypatch.setenv("TEST_DATABASE_URL", value)
    with pytest.raises(ValueError, match="disposable PostgreSQL"):
        _get_test_db_url()


def test_portal_db_accepts_explicit_test_target(monkeypatch):
    value = "postgresql+asyncpg://localhost/auraa_test"
    monkeypatch.setenv("TEST_DATABASE_URL", value)
    assert _get_test_db_url() == value


@pytest.fixture
def portal_env():
    db_url = _get_test_db_url()
    if not db_url:
        pytest.skip("Set TEST_DATABASE_URL to a disposable PostgreSQL instance to run portal E2E tests.")

    old_env = {
        key: os.environ.get(key)
        for key in ("APP_ENV", "DATABASE_URL", "AUTH_SECRET", "COOKIE_SECURE", "ALLOWED_HOSTS")
    }
    os.environ["APP_ENV"] = "development"
    os.environ["DATABASE_URL"] = db_url
    os.environ["AUTH_SECRET"] = "test-suite-ephemeral-secret-minimum-32-chars"
    os.environ["COOKIE_SECURE"] = "false"
    os.environ["ALLOWED_HOSTS"] = "testserver,127.0.0.1,localhost"
    clear_settings_cache()

    alembic_cfg = Config("alembic.ini")
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")

    settings = Settings(
        app_env="development",
        database_url=db_url,
        auth_secret=os.environ["AUTH_SECRET"],
        cookie_secure=False,
        session_lifetime_seconds=3600,
        public_base_url="http://testserver",
        allowed_hosts=("testserver", "127.0.0.1", "localhost"),
    )

    yield settings

    clear_settings_cache()
    for key, val in old_env.items():
        if val is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = val


def _extract_invite_token(invite_url: str) -> str:
    parsed = urlparse(invite_url)
    return parse_qs(parsed.query)["token"][0]


def _login_cookies(client: TestClient, email: str, password: str) -> dict[str, str]:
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


def test_full_portal_workflow_isolation_snapshot_and_logout(portal_env):
    app = create_app(settings=portal_env)

    async def bootstrap_first_admin() -> str:
        engine = create_async_engine(portal_env.database_url, pool_pre_ping=True)
        configure_database(engine)
        try:
            sm = get_session_maker()
            async with sm() as session:
                await seed_demo_catalogue(session)
                _, token = await create_user_invite(
                    session,
                    email="admin@auraa.example",
                    role="admin",
                    full_name="Maya Admin",
                )
                return token
        finally:
            await dispose_database()

    admin_token = asyncio.run(bootstrap_first_admin())

    with TestClient(app) as client:
        # 1. Health & unauthenticated protection + no public signup
        assert client.get("/api/health").json()["database"] == "ok"
        assert (
            client.post(
                "/api/auth/register",
                json={"email": "x@y.com", "password": "Password123!"},
            ).status_code
            == 404
        )
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/services").status_code == 401
        assert client.get("/api/proposals").status_code == 401
        assert client.get("/api/admin/proposals").status_code == 401

        # 2. Admin accepts invite and logs in
        assert client.get(f"/api/auth/invites/{admin_token}").status_code == 200
        accept_admin = client.post(
            "/api/auth/accept-invite",
            json={"token": admin_token, "password": "AdminSecretPassword!99"},
        )
        assert accept_admin.status_code == 201
        assert accept_admin.json()["role"] == "admin"

        # Invite token cannot be reused
        assert (
            client.post(
                "/api/auth/accept-invite",
                json={"token": admin_token, "password": "AdminSecretPassword!99"},
            ).status_code
            == 422
        )

        admin_cookies = _login_cookies(
            client, "admin@auraa.example", "AdminSecretPassword!99"
        )

        # 3. Admin creates invites for Client A and Client B
        inv_a = client.post(
            "/api/admin/invites",
            cookies=admin_cookies,
            json={
                "email": "cafe@demo.example",
                "role": "client",
                "fullName": "Asha Cafe",
                "businessName": "Demo Café",
            },
        )
        assert inv_a.status_code == 201
        token_a = _extract_invite_token(inv_a.json()["inviteUrl"])

        inv_b = client.post(
            "/api/admin/invites",
            cookies=admin_cookies,
            json={
                "email": "roasters@demo.example",
                "role": "client",
                "fullName": "Rohan Roasters",
                "businessName": "Naya Roasters",
            },
        )
        assert inv_b.status_code == 201
        token_b = _extract_invite_token(inv_b.json()["inviteUrl"])

        # Client A & B accept invites and log in
        assert (
            client.post(
                "/api/auth/accept-invite",
                json={"token": token_a, "password": "ClientAPassword!99"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/auth/accept-invite",
                json={"token": token_b, "password": "ClientBPassword!99"},
            ).status_code
            == 201
        )
        client_a_cookies = _login_cookies(
            client, "cafe@demo.example", "ClientAPassword!99"
        )
        client_b_cookies = _login_cookies(
            client, "roasters@demo.example", "ClientBPassword!99"
        )

        # 4. Client A builds a ₹10,000 Fit-to-budget estimate (Growth ₹9,000), creates draft, and submits
        est = client.post(
            "/api/proposals/preview",
            cookies=client_a_cookies,
            json={
                "clientName": "Demo Café",
                "serviceId": "social-media-management",
                "budgetInr": "10000",
                "pricingMode": "fit_to_budget",
            },
        )
        assert est.status_code == 200
        assert est.json()["selectedTierId"] == "growth"
        assert est.json()["totalInr"] == 9000
        assert est.json()["isEstimate"] is True

        draft = client.post(
            "/api/proposals",
            cookies=client_a_cookies,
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
        assert draft.json()["status"] == "draft"
        assert draft.json()["canDownloadPdf"] is False

        # Cannot download PDF before approval
        assert (
            client.get(
                f"/api/proposals/{prop_id}/pdf", cookies=client_a_cookies
            ).status_code
            == 403
        )

        # Submit for review
        sub = client.post(
            f"/api/proposals/{prop_id}/submit", cookies=client_a_cookies
        )
        assert sub.status_code == 200
        assert sub.json()["status"] == "in_review"

        # Locked while in review
        assert (
            client.patch(
                f"/api/proposals/{prop_id}",
                cookies=client_a_cookies,
                json={
                    "clientName": "Demo Café",
                    "serviceId": "social-media-management",
                    "budgetInr": "10000",
                    "pricingMode": "fit_to_budget",
                },
            ).status_code
            == 409
        )

        # 5. Client B isolation & admin route RBAC checks
        assert client.get("/api/proposals", cookies=client_b_cookies).json() == []
        assert (
            client.get(
                f"/api/proposals/{prop_id}", cookies=client_b_cookies
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/proposals/{prop_id}/pdf", cookies=client_b_cookies
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/proposals/{prop_id}",
                cookies=client_b_cookies,
                json={
                    "clientName": "Hijack",
                    "serviceId": "social-media-management",
                    "budgetInr": "10000",
                },
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/proposals/{prop_id}/submit", cookies=client_b_cookies
            ).status_code
            == 404
        )

        # Client cannot call any admin endpoint
        assert (
            client.get("/api/admin/proposals", cookies=client_b_cookies).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/admin/proposals/{prop_id}/approve",
                cookies=client_b_cookies,
                json={},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/admin/proposals/{prop_id}/request-changes",
                cookies=client_b_cookies,
                json={"clientFeedback": "Nope"},
            ).status_code
            == 403
        )
        assert (
            client.get("/api/admin/catalogue", cookies=client_b_cookies).status_code
            == 403
        )
        assert (
            client.post(
                "/api/admin/invites",
                cookies=client_b_cookies,
                json={"email": "x@y.com", "role": "admin", "fullName": "X"},
            ).status_code
            == 403
        )

        # 6. Admin searches review queue & requests changes (internalNotes stays hidden from client)
        queue = client.get(
            "/api/admin/proposals?status=in_review&q=Demo", cookies=admin_cookies
        )
        assert queue.status_code == 200
        assert len(queue.json()) == 1
        assert queue.json()[0]["id"] == prop_id

        req_changes = client.post(
            f"/api/admin/proposals/{prop_id}/request-changes",
            cookies=admin_cookies,
            json={
                "clientFeedback": "Please add 1 extra social media post for the holiday launch.",
                "internalNotes": "INTERNAL_SECRET_MARGIN_NOTE_30_PCT",
            },
        )
        assert req_changes.status_code == 200
        assert req_changes.json()["status"] == "changes_requested"
        assert req_changes.json()["internalNotes"] == "INTERNAL_SECRET_MARGIN_NOTE_30_PCT"

        # Client A sees feedback, NEVER sees internalNotes
        a_view = client.get(f"/api/proposals/{prop_id}", cookies=client_a_cookies)
        assert a_view.status_code == 200
        a_json = a_view.json()
        assert a_json["status"] == "changes_requested"
        assert "add 1 extra social media post" in a_json["clientFeedback"]
        assert "internalNotes" not in a_json
        assert "INTERNAL_SECRET_MARGIN_NOTE_30_PCT" not in a_view.text

        # 7. Client A revises (+1 post -> ₹10,000) and resubmits
        revised = client.patch(
            f"/api/proposals/{prop_id}",
            cookies=client_a_cookies,
            json={
                "clientName": "Demo Café",
                "serviceId": "social-media-management",
                "budgetInr": "10000",
                "pricingMode": "fit_to_budget",
                "customQuantities": {"post": 7, "reel": 2},
                "objective": "Holiday cafe launch campaign across Instagram.",
                "timelineText": "Week 1: Holiday brief\nWeek 2: Posts go live",
                "validUntil": "2026-12-31",
            },
        )
        assert revised.status_code == 200
        assert revised.json()["quote"]["totalInr"] == 10000
        assert (
            client.post(
                f"/api/proposals/{prop_id}/submit", cookies=client_a_cookies
            ).json()["status"]
            == "in_review"
        )

        # 8. Admin approves -> immutable snapshot saved
        approved = client.post(
            f"/api/admin/proposals/{prop_id}/approve",
            cookies=admin_cookies,
            json={"clientFeedback": "Approved for holiday launch."},
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "approved"
        assert approved.json()["approvedByName"] == "Maya Admin"
        assert approved.json()["approvedSnapshot"]["totalInr"] == 10000

        # 9. Client A downloads official PDF (₹10,000, ₹ symbol, no internal notes)
        pdf_resp = client.get(f"/api/proposals/{prop_id}/pdf", cookies=client_a_cookies)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        pdf_text = " ".join(_extract_pdf_text(pdf_resp.content).split())
        assert "Demo Café" in pdf_text
        assert "Growth (Custom scope)" in pdf_text
        assert "₹7,000" in pdf_text
        assert "₹3,000" in pdf_text
        assert "₹10,000" in pdf_text
        assert "Maya Admin" in pdf_text
        assert "INTERNAL_SECRET_MARGIN_NOTE_30_PCT" not in pdf_text

        # Client B STILL cannot download Client A's approved PDF
        assert (
            client.get(
                f"/api/proposals/{prop_id}/pdf", cookies=client_b_cookies
            ).status_code
            == 404
        )

        # 10. Admin mutates catalogue rate (₹1,000 -> ₹2,500 per post); approved PDF MUST stay ₹10,000!
        cat = client.get("/api/admin/catalogue", cookies=admin_cookies).json()
        smm = next(s for s in cat if s["id"] == "social-media-management")
        updated_rates = [
            {**item, "unitPriceInr": 2500 if item["key"] == "post" else item["unitPriceInr"]}
            for item in smm["rateItems"]
        ]
        put_cat = client.put(
            "/api/admin/catalogue/services/social-media-management",
            cookies=admin_cookies,
            json={
                "id": smm["id"],
                "name": smm["name"],
                "durationLabel": smm["durationLabel"],
                "demoRatesNote": "Updated rate ₹2,500/post",
                "defaultObjective": smm["defaultObjective"],
                "deliverables": smm["deliverables"],
                "defaultTimelineText": smm["defaultTimelineText"],
                "standardTierId": smm["standardTierId"],
                "isDemo": smm["isDemo"],
                "isActive": True,
                "rateItems": updated_rates,
                "tiers": smm["tiers"],
            },
        )
        assert put_cat.status_code == 200

        # Re-download approved PDF -> immutable snapshot keeps ₹1,000/post & ₹10,000 total!
        pdf_after_cat = client.get(
            f"/api/proposals/{prop_id}/pdf", cookies=client_a_cookies
        )
        assert pdf_after_cat.status_code == 200
        pdf_after_text = _extract_pdf_text(pdf_after_cat.content)
        assert "₹7,000" in pdf_after_text
        assert "₹10,000" in pdf_after_text
        assert "₹2,500" not in pdf_after_text

        # 11. Logout ends access (even replaying old session cookie returns 401!)
        logout_resp = client.post("/api/auth/logout", cookies=client_a_cookies)
        assert logout_resp.status_code in (200, 204)
        assert (
            client.get("/api/auth/me", cookies=client_a_cookies).status_code == 401
        )
        assert (
            client.get("/api/proposals", cookies=client_a_cookies).status_code == 401
        )
        assert (
            client.get(
                f"/api/proposals/{prop_id}/pdf", cookies=client_a_cookies
            ).status_code
            == 401
        )


def test_production_mode_blocks_demo_rates_and_requires_secure_cookies(portal_env):
    prod_settings = Settings(
        app_env="production",
        database_url=portal_env.database_url,
        auth_secret="prod-test-only-random-secret-over-32-characters-long",
        cookie_secure=True,
        session_lifetime_seconds=3600,
        public_base_url="https://portal.example.com",
        allowed_hosts=("portal.example.com", "testserver"),
    )
    prod_app = create_app(settings=prod_settings)

    async def bootstrap_prod_admin_and_client() -> tuple[str, str]:
        engine = create_async_engine(prod_settings.database_url, pool_pre_ping=True)
        configure_database(engine)
        try:
            sm = get_session_maker()
            async with sm() as session:
                await seed_demo_catalogue(session)
                _, adm_tok = await create_user_invite(
                    session,
                    email="prod-admin@auraa.example",
                    role="admin",
                    full_name="Prod Admin",
                )
                _, cli_tok = await create_user_invite(
                    session,
                    email="prod-client@auraa.example",
                    role="client",
                    full_name="Prod Client",
                    business_name="Real Client Co",
                )
                return adm_tok, cli_tok
        finally:
            await dispose_database()

    adm_tok, cli_tok = asyncio.run(bootstrap_prod_admin_and_client())

    with TestClient(prod_app, base_url="https://portal.example.com") as prod_https:
        assert (
            prod_https.post(
                "/api/auth/accept-invite",
                json={"token": cli_tok, "password": "StrongClientPassword!123"},
            ).status_code
            == 201
        )
        login = prod_https.post(
            "/api/auth/login",
            data={
                "username": "prod-client@auraa.example",
                "password": "StrongClientPassword!123",
            },
        )
        assert login.status_code in (200, 204)
        set_cookie = login.headers.get("set-cookie", "").lower()
        assert "httponly" in set_cookie
        assert "secure" in set_cookie
        cli_cookies = {"auraa_session": login.cookies.get("auraa_session")}
        prod_https.cookies.clear()

        # Demo services must NOT be visible or usable in production!
        assert prod_https.get("/api/services", cookies=cli_cookies).json() == []
        blocked_preview = prod_https.post(
            "/api/proposals/preview",
            cookies=cli_cookies,
            json={
                "clientName": "Real Client Co",
                "serviceId": "social-media-management",
                "budgetInr": "15000",
            },
        )
        assert blocked_preview.status_code == 422

        # Admin configures a real production service (isDemo=False) -> client can now request estimates
        assert (
            prod_https.post(
                "/api/auth/accept-invite",
                json={"token": adm_tok, "password": "StrongAdminPassword!123"},
            ).status_code
            == 201
        )
        adm_cookies = _login_cookies(
            prod_https, "prod-admin@auraa.example", "StrongAdminPassword!123"
        )

        created_svc = prod_https.post(
            "/api/admin/catalogue/services",
            cookies=adm_cookies,
            json={
                "id": "brand-retainer",
                "name": "Brand Retainer",
                "durationLabel": "one month",
                "demoRatesNote": "Approved agency retainer rates.",
                "defaultObjective": "Consistent monthly creative production.",
                "deliverables": ["Monthly creative pack"],
                "defaultTimelineText": "Week 1: Kickoff\nWeek 4: Wrap-up",
                "standardTierId": "standard",
                "isDemo": False,
                "isActive": True,
                "rateItems": [
                    {
                        "key": "asset",
                        "label": "Creative assets",
                        "unitSingular": "asset",
                        "unitPlural": "assets",
                        "unitPriceInr": 2000,
                    }
                ],
                "tiers": [
                    {
                        "key": "starter",
                        "name": "Starter",
                        "summary": "Starter retainer",
                        "quantities": {"asset": 4},
                    },
                    {
                        "key": "standard",
                        "name": "Standard",
                        "summary": "Standard retainer",
                        "quantities": {"asset": 8},
                    },
                ],
            },
        )
        assert created_svc.status_code == 201
        assert [
            s["id"]
            for s in prod_https.get("/api/services", cookies=cli_cookies).json()
        ] == ["brand-retainer"]
