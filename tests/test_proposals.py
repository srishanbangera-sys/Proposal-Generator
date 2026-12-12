"""Backend tests for the Auraa Proposal Generator API, package modes, and PDF builder."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

from fastapi.testclient import TestClient
import pytest

from backend.main import app, create_app
from backend.quotes import format_paise_inr

client = TestClient(app)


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


def test_health_and_services():
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    services = client.get("/api/services")
    assert services.status_code == 200
    assert services.json() == [
        {
            "id": "social-media-management",
            "name": "Social Media Management",
            "durationLabel": "one month",
        }
    ]


def test_preview_standard_default_within_budget_15000():
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "  Demo   Café  ",
            "serviceId": "social-media-management",
            "budgetInr": "15000",
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["clientName"] == "Demo Café"
    assert data["serviceId"] == "social-media-management"
    assert data["serviceName"] == "Social Media Management"
    assert data["pricingMode"] == "standard"
    assert data["isSample"] is True
    assert data["isDemoRates"] is True
    assert data["hasEligiblePackage"] is True
    assert data["selectedTierId"] == "standard"
    assert data["selectedTierName"] == "Standard"
    assert data["reductionSummary"] is None
    assert data["reductionsFromStandard"] == []

    assert data["lineItems"] == [
        {
            "id": "post",
            "label": "Social media posts",
            "quantity": 8,
            "unitPricePaise": 100000,
            "unitPriceInr": 1000,
            "unitPriceFormatted": "₹1,000",
            "amountPaise": 800000,
            "amountInr": 8000,
            "amountFormatted": "₹8,000",
        },
        {
            "id": "reel",
            "label": "Short-form reels",
            "quantity": 4,
            "unitPricePaise": 150000,
            "unitPriceInr": 1500,
            "unitPriceFormatted": "₹1,500",
            "amountPaise": 600000,
            "amountInr": 6000,
            "amountFormatted": "₹6,000",
        },
    ]
    assert data["budgetInr"] == 15000
    assert data["budgetFormatted"] == "₹15,000"
    assert data["totalInr"] == 14000
    assert data["totalFormatted"] == "₹14,000"
    assert data["overBudgetInr"] == 0
    assert data["isOverBudget"] is False
    assert data["budgetRemainingInr"] == 1000
    assert data["budgetRemainingFormatted"] == "₹1,000"


def test_preview_standard_over_budget_10000():
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10,000",
            "pricingMode": "standard",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["selectedTierId"] == "standard"
    assert data["selectedTierName"] == "Standard"
    assert data["totalInr"] == 14000
    assert data["totalFormatted"] == "₹14,000"
    assert data["budgetInr"] == 10000
    assert data["overBudgetPaise"] == 400000
    assert data["overBudgetInr"] == 4000
    assert data["overBudgetFormatted"] == "₹4,000"
    assert data["budgetRemainingInr"] == 0
    assert data["isOverBudget"] is True


def test_fit_to_budget_10000_picks_growth():
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["pricingMode"] == "fit_to_budget"
    assert data["hasEligiblePackage"] is True
    assert data["selectedTierId"] == "growth"
    assert data["selectedTierName"] == "Growth"
    assert data["totalInr"] == 9000
    assert data["totalFormatted"] == "₹9,000"
    assert data["budgetRemainingInr"] == 1000
    assert data["budgetRemainingFormatted"] == "₹1,000"
    assert data["isOverBudget"] is False
    assert data["reductionSummary"] == "2 fewer posts and 2 fewer reels"
    assert [(i["id"], i["quantity"], i["amountInr"]) for i in data["lineItems"]] == [
        ("post", 6, 6000),
        ("reel", 2, 3000),
    ]


def test_fit_to_budget_15000_picks_standard():
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "15000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["hasEligiblePackage"] is True
    assert data["selectedTierId"] == "standard"
    assert data["selectedTierName"] == "Standard"
    assert data["totalInr"] == 14000
    assert data["totalFormatted"] == "₹14,000"
    assert data["budgetRemainingInr"] == 1000
    assert data["budgetRemainingFormatted"] == "₹1,000"
    assert data["reductionSummary"] is None


def test_fit_to_budget_6000_no_eligible_package():
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "6000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["hasEligiblePackage"] is False
    assert data["selectedTierId"] is None
    assert data["selectedTierName"] is None
    assert data["lineItems"] == []
    assert data["totalInr"] == 0
    assert data["minimumTierName"] == "Starter"
    assert data["minimumPackageInr"] == 7000
    assert data["minimumPackageFormatted"] == "₹7,000"
    assert data["shortfallInr"] == 1000
    assert data["shortfallFormatted"] == "₹1,000"

    # PDF endpoint must also refuse to generate a quote pretending it fits
    pdf_resp = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "6000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert pdf_resp.status_code == 422
    assert "budgetInr" in pdf_resp.json()["errors"]


@pytest.mark.parametrize(
    ("budget", "expected_eligible", "expected_tier", "expected_total", "expected_rem_or_short", "expected_reduction"),
    [
        ("6999.99", False, None, 0, "₹0.01", None),
        ("7000", True, "starter", 7000, "₹0", "4 fewer posts and 2 fewer reels"),
        ("8999.99", True, "starter", 7000, "₹1,999.99", "4 fewer posts and 2 fewer reels"),
        ("9000", True, "growth", 9000, "₹0", "2 fewer posts and 2 fewer reels"),
        ("13999.99", True, "growth", 9000, "₹4,999.99", "2 fewer posts and 2 fewer reels"),
        ("14000", True, "standard", 14000, "₹0", None),
    ],
)
def test_fit_to_budget_exact_thresholds(
    budget,
    expected_eligible,
    expected_tier,
    expected_total,
    expected_rem_or_short,
    expected_reduction,
):
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": budget,
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["hasEligiblePackage"] is expected_eligible
    assert data["selectedTierId"] == expected_tier
    assert data["totalInr"] == expected_total
    assert data["reductionSummary"] == expected_reduction
    if expected_eligible:
        assert data["budgetRemainingFormatted"] == expected_rem_or_short
    else:
        assert data["shortfallFormatted"] == expected_rem_or_short


def test_decimal_paise_precision_and_indian_formatting():
    assert format_paise_inr(15000000) == "₹1,50,000"
    assert format_paise_inr(1400050) == "₹14,000.50"

    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Kala Studio",
            "serviceId": "social-media-management",
            "budgetInr": "10000.50",
            "pricingMode": "standard",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["isSample"] is False
    assert data["budgetPaise"] == 1000050
    assert data["overBudgetPaise"] == 399950
    assert data["overBudgetFormatted"] == "₹3,999.50"
    assert data["isOverBudget"] is True


@pytest.mark.parametrize(
    ("payload", "expected_error_keys"),
    [
        ({"clientName": "", "serviceId": "", "budgetInr": ""}, {"clientName", "serviceId", "budgetInr"}),
        ({"clientName": "   ", "serviceId": "social-media-management", "budgetInr": "15000"}, {"clientName"}),
        ({"clientName": "Demo Café", "serviceId": "unknown-service", "budgetInr": "15000"}, {"serviceId"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "pricingMode": "invalid"}, {"pricingMode"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "pricingMode": ""}, {"pricingMode"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": None}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "abc"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "0"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": -500}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "NaN"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "Infinity"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "-Infinity"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "1e5"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": True}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000.123"}, {"budgetInr"}),
    ],
)
def test_preview_and_pdf_reject_invalid_inputs(payload, expected_error_keys):
    for endpoint in ("/api/proposals/preview", "/api/proposals/pdf"):
        resp = client.post(endpoint, json=payload)
        assert resp.status_code == 422
        body = resp.json()
        assert expected_error_keys.issubset(set(body["errors"].keys()))


def test_malformed_json_rejected():
    resp = client.post(
        "/api/proposals/preview",
        content="{bad-json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422
    assert "detail" in resp.json()


def test_pdf_standard_endpoint_returns_valid_unicode_client_facing_pdf():
    # Over-budget request (10,000) in standard mode must omit budget & warning from client PDF
    resp = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10000",
            "pricingMode": "standard",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="auraa-proposal-demo-cafe-standard.pdf"'
    )
    assert resp.content.startswith(b"%PDF-")
    assert b"%%EOF" in resp.content[-1024:]

    text = _extract_pdf_text(resp.content)
    assert "AURAA" in text
    assert "SAMPLE PROPOSAL" in text
    assert "Demo Café" in text
    assert "Social Media Management" in text
    assert "Standard" in text
    assert "Social media posts" in text
    assert "Short-form reels" in text
    assert "₹1,000" in text
    assert "₹8,000" in text
    assert "₹1,500" in text
    assert "₹6,000" in text
    assert "₹14,000" in text

    # Client-facing PDF must NOT contain internal budget or over-budget warning
    assert "₹10,000" not in text
    assert "₹4,000" not in text
    assert "over the client" not in text.lower()
    assert "within the client" not in text.lower()


def test_pdf_fit_to_budget_growth_package_says_9000_without_internal_notes():
    resp = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="auraa-proposal-demo-cafe-growth.pdf"'
    )
    assert resp.content.startswith(b"%PDF-")

    text = _extract_pdf_text(resp.content)
    assert "SAMPLE PROPOSAL" in text
    assert "Demo Café" in text
    assert "Growth" in text
    assert "₹6,000" in text
    assert "₹3,000" in text
    assert "₹9,000" in text
    assert "Demo service rates" in text

    # Internal budget comparisons & reductions vs Standard must stay out of client PDF
    assert "₹10,000" not in text
    assert "remaining" not in text.lower()
    assert "fewer" not in text.lower()


def test_pdf_non_sample_starter_and_long_wrapped_name():
    long_name = (
        "Bandra Artisanal Roasters & Neighborhood Bakery Hospitality Group Pvt. Ltd. — "
        "Flagship Sea-Facing Terrace & Espresso Bar"
    )
    resp = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": long_name,
            "serviceId": "social-media-management",
            "budgetInr": "7500",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    text = _extract_pdf_text(resp.content)
    assert "SAMPLE PROPOSAL" not in text
    assert "Starter" in text
    assert "₹4,000" in text
    assert "₹3,000" in text
    assert "₹7,000" in text
    assert "Bandra Artisanal Roasters" in text
    assert "Espresso Bar" in text
    assert "₹7,500" not in text
    assert "₹500" not in text


def test_production_static_serving(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><html><body>Auraa Built</body></html>")
    (assets / "app.js").write_text("console.log('ok');")

    prod_client = TestClient(create_app(dist_dir=tmp_path))
    assert prod_client.get("/").status_code == 200
    assert "Auraa Built" in prod_client.get("/").text
    assert prod_client.get("/assets/app.js").status_code == 200
    assert prod_client.get("/api/health").json() == {"status": "ok"}
    assert prod_client.get("/api/nonexistent").status_code == 404
