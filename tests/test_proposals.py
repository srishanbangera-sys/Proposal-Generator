"""Unit tests for the Auraa quote engine, budget-fit logic, and A4 PDF builder."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

from fastapi.testclient import TestClient
import pytest

from backend.config import Settings
from backend.main import create_app
from backend.pdf import render_proposal_pdf
from backend.quotes import ProposalValidationError, build_proposal_quote, format_paise_inr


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


def test_quote_standard_within_budget_15000():
    quote = build_proposal_quote(
        client_name="  Demo   Café  ",
        service_id="social-media-management",
        budget_inr="15000",
    )
    data = quote.to_preview_dict()
    assert data["clientName"] == "Demo Café"
    assert data["pricingMode"] == "standard"
    assert data["selectedTierId"] == "standard"
    assert data["totalInr"] == 14000
    assert data["totalFormatted"] == "₹14,000"
    assert data["budgetRemainingInr"] == 1000
    assert data["overBudgetInr"] == 0
    assert data["isOverBudget"] is False


def test_quote_standard_over_budget_10000():
    quote = build_proposal_quote(
        client_name="Demo Café",
        service_id="social-media-management",
        budget_inr="10,000",
        pricing_mode="standard",
    )
    data = quote.to_preview_dict()
    assert data["selectedTierId"] == "standard"
    assert data["totalInr"] == 14000
    assert data["overBudgetInr"] == 4000
    assert data["overBudgetFormatted"] == "₹4,000"
    assert data["isOverBudget"] is True


def test_fit_to_budget_10000_regression_and_custom_post():
    quote = build_proposal_quote(
        client_name="Demo Café",
        service_id="social-media-management",
        budget_inr="10000",
        pricing_mode="fit_to_budget",
    )
    data = quote.to_preview_dict()
    assert data["selectedTierId"] == "growth"
    assert data["selectedTierName"] == "Growth"
    assert data["totalInr"] == 9000
    assert data["totalFormatted"] == "₹9,000"
    assert data["budgetRemainingInr"] == 1000
    assert data["reductionSummary"] == "2 fewer posts and 2 fewer reels"

    custom = build_proposal_quote(
        client_name="Demo Café",
        service_id="social-media-management",
        budget_inr="10000",
        pricing_mode="fit_to_budget",
        custom_quantities={"post": 7, "reel": 2},
    )
    cdata = custom.to_preview_dict()
    assert cdata["selectedTierId"] == "growth"
    assert cdata["isCustomized"] is True
    assert cdata["totalInr"] == 10000
    assert cdata["totalFormatted"] == "₹10,000"
    assert cdata["isOverBudget"] is False

    over = build_proposal_quote(
        client_name="Demo Café",
        service_id="social-media-management",
        budget_inr="10000",
        pricing_mode="fit_to_budget",
        custom_quantities={"post": 8, "reel": 2},
    )
    odata = over.to_preview_dict()
    assert odata["selectedTierId"] == "growth"
    assert odata["totalInr"] == 11000
    assert odata["isOverBudget"] is True
    assert odata["overBudgetFormatted"] == "₹1,000"


@pytest.mark.parametrize(
    ("budget", "expected_eligible", "expected_tier", "expected_total", "expected_rem_or_short"),
    [
        ("6000", False, None, 0, "₹1,000"),
        ("6999.99", False, None, 0, "₹0.01"),
        ("7000", True, "starter", 7000, "₹0"),
        ("8999.99", True, "starter", 7000, "₹1,999.99"),
        ("9000", True, "growth", 9000, "₹0"),
        ("13999.99", True, "growth", 9000, "₹4,999.99"),
        ("14000", True, "standard", 14000, "₹0"),
        ("15000", True, "standard", 14000, "₹1,000"),
    ],
)
def test_fit_to_budget_exact_thresholds(
    budget, expected_eligible, expected_tier, expected_total, expected_rem_or_short
):
    quote = build_proposal_quote(
        client_name="Demo Café",
        service_id="social-media-management",
        budget_inr=budget,
        pricing_mode="fit_to_budget",
    )
    data = quote.to_preview_dict()
    assert data["hasEligiblePackage"] is expected_eligible
    assert data["selectedTierId"] == expected_tier
    assert data["totalInr"] == expected_total
    if expected_eligible:
        assert data["budgetRemainingFormatted"] == expected_rem_or_short
    else:
        assert data["shortfallFormatted"] == expected_rem_or_short


def test_website_landing_page_and_isolation():
    quote = build_proposal_quote(
        client_name="Naya Roasters",
        service_id="website-landing-page",
        budget_inr="15000",
        pricing_mode="fit_to_budget",
    )
    data = quote.to_preview_dict()
    assert data["selectedTierId"] == "growth"
    assert data["totalInr"] == 13000
    assert data["budgetRemainingInr"] == 2000

    with pytest.raises(ProposalValidationError) as exc_info:
        build_proposal_quote(
            client_name="Naya Roasters",
            service_id="website-landing-page",
            budget_inr="15000",
            custom_quantities={"post": 8, "reel": 4},
        )
    assert "customQuantities" in exc_info.value.errors


@pytest.mark.parametrize(
    ("kwargs", "expected_error_keys"),
    [
        ({"client_name": "", "service_id": "", "budget_inr": ""}, {"clientName", "serviceId", "budgetInr"}),
        ({"client_name": "   ", "service_id": "social-media-management", "budget_inr": "15000"}, {"clientName"}),
        ({"client_name": "Demo Café", "service_id": "unknown", "budget_inr": "15000"}, {"serviceId"}),
        ({"client_name": "Demo Café", "service_id": "social-media-management", "budget_inr": "0"}, {"budgetInr"}),
        ({"client_name": "Demo Café", "service_id": "social-media-management", "budget_inr": "Infinity"}, {"budgetInr"}),
        ({"client_name": "Demo Café", "service_id": "social-media-management", "budget_inr": "15000", "pricing_mode": "bad"}, {"pricingMode"}),
        ({"client_name": "Demo Café", "service_id": "social-media-management", "budget_inr": "15000", "custom_quantities": {"post": 1.5}}, {"customQuantities"}),
        ({"client_name": "Demo Café", "service_id": "social-media-management", "budget_inr": "15000", "valid_until": "2026-02-30"}, {"validUntil"}),
    ],
)
def test_validation_rejects_bad_inputs(kwargs, expected_error_keys):
    with pytest.raises(ProposalValidationError) as exc_info:
        build_proposal_quote(**kwargs)
    assert expected_error_keys.issubset(set(exc_info.value.errors.keys()))


def test_pdf_unicode_accent_and_rupee_symbol():
    assert format_paise_inr(15000000) == "₹1,50,000"
    quote = build_proposal_quote(
        client_name="Demo Café",
        service_id="social-media-management",
        budget_inr="10000",
        pricing_mode="fit_to_budget",
    )
    pdf_bytes = render_proposal_pdf(quote)
    assert pdf_bytes.startswith(b"%PDF-")
    text = _extract_pdf_text(pdf_bytes)
    assert "Demo Café" in text
    assert "Growth" in text
    assert "₹6,000" in text
    assert "₹3,000" in text
    assert "₹9,000" in text
    assert "Next Steps" in text
    assert "₹10,000" not in text
    assert "remaining" not in text.lower()


def test_spa_route_refresh_and_api_404(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><html><body>Portal SPA</body></html>")
    (assets / "app.js").write_text("console.log('ok');")

    test_settings = Settings(
        app_env="development",
        database_url="postgresql+asyncpg://auraa:unused@127.0.0.1:5432/auraa_portal",
        auth_secret="test-only-ephemeral-secret-at-least-32-chars",
        cookie_secure=False,
        session_lifetime_seconds=3600,
        public_base_url="http://127.0.0.1:8000",
        allowed_hosts=("testserver", "127.0.0.1", "localhost"),
    )
    app = create_app(settings=test_settings, dist_dir=tmp_path)
    c = TestClient(app)

    for spa_route in ("/", "/login", "/portal", "/admin", "/accept-invite"):
        resp = c.get(spa_route)
        assert resp.status_code == 200
        assert "Portal SPA" in resp.text

    assert c.get("/api/auth/register").status_code == 404
    assert c.get("/api/nonexistent").status_code == 404
