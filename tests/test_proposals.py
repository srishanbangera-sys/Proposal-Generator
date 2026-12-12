"""Backend tests for the Auraa Proposal Generator API, packages, custom scope, and PDF builder."""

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


def test_health_and_services_catalogue():
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    services = client.get("/api/services")
    assert services.status_code == 200
    items = services.json()
    assert [item["id"] for item in items] == [
        "social-media-management",
        "website-landing-page",
    ]
    for item in items:
        assert item["defaultObjective"]
        assert item["defaultTimelineText"]
        assert item["defaultValidUntil"]
        assert item["demoRatesNote"]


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
    assert data["isCustomized"] is False
    assert data["selectedTierId"] == "standard"
    assert data["selectedTierName"] == "Standard"
    assert data["reductionSummary"] is None
    assert data["reductionsFromStandard"] == []
    assert len(data["nextSteps"]) == 3

    assert data["lineItems"] == [
        {
            "id": "post",
            "label": "Social media posts",
            "quantity": 8,
            "recommendedQuantity": 8,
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
            "recommendedQuantity": 4,
            "unitPricePaise": 150000,
            "unitPriceInr": 1500,
            "unitPriceFormatted": "₹1,500",
            "amountPaise": 600000,
            "amountInr": 6000,
            "amountFormatted": "₹6,000",
        },
    ]
    assert data["budgetInr"] == 15000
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
    assert data["totalInr"] == 14000
    assert data["overBudgetInr"] == 4000
    assert data["overBudgetFormatted"] == "₹4,000"
    assert data["budgetRemainingInr"] == 0
    assert data["isOverBudget"] is True


def test_fit_to_budget_10000_picks_growth_and_customizes_scope():
    # Original Growth recommendation: ₹9,000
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
    assert data["selectedTierId"] == "growth"
    assert data["selectedTierName"] == "Growth"
    assert data["isCustomized"] is False
    assert data["totalInr"] == 9000
    assert data["budgetRemainingInr"] == 1000
    assert data["reductionSummary"] == "2 fewer posts and 2 fewer reels"

    # Add 1 post (6 -> 7): ₹10,000 total, package remains Growth
    plus_one = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10000",
            "pricingMode": "fit_to_budget",
            "customQuantities": {"post": 7, "reel": 2},
        },
    )
    assert plus_one.status_code == 200
    p1_data = plus_one.json()
    assert p1_data["selectedTierId"] == "growth"
    assert p1_data["isCustomized"] is True
    assert p1_data["totalInr"] == 10000
    assert p1_data["totalFormatted"] == "₹10,000"
    assert p1_data["budgetRemainingInr"] == 0
    assert p1_data["isOverBudget"] is False

    # Download PDF for customized Growth package -> must say ₹10,000 and 7 posts
    pdf_resp = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10000",
            "pricingMode": "fit_to_budget",
            "customQuantities": {"post": 7, "reel": 2},
        },
    )
    assert pdf_resp.status_code == 200
    pdf_text = _extract_pdf_text(pdf_resp.content)
    assert "Growth (Custom scope)" in pdf_text
    assert "₹7,000" in pdf_text
    assert "₹3,000" in pdf_text
    assert "₹10,000" in pdf_text
    assert "Next Steps" in pdf_text

    # Add 2nd post (7 -> 8): ₹11,000 total -> goes over budget, stays on Growth
    over = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "10000",
            "pricingMode": "fit_to_budget",
            "customQuantities": {"post": 8, "reel": 2},
        },
    )
    assert over.status_code == 200
    over_data = over.json()
    assert over_data["selectedTierId"] == "growth"
    assert over_data["isCustomized"] is True
    assert over_data["totalInr"] == 11000
    assert over_data["isOverBudget"] is True
    assert over_data["overBudgetInr"] == 1000
    assert over_data["overBudgetFormatted"] == "₹1,000"


def test_fit_to_budget_15000_and_6000():
    resp_15 = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "15000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp_15.status_code == 200
    assert resp_15.json()["selectedTierId"] == "standard"
    assert resp_15.json()["totalInr"] == 14000

    resp_6 = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "6000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp_6.status_code == 200
    d6 = resp_6.json()
    assert d6["hasEligiblePackage"] is False
    assert d6["minimumTierName"] == "Starter"
    assert d6["minimumPackageFormatted"] == "₹7,000"
    assert d6["shortfallFormatted"] == "₹1,000"

    pdf_6 = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": "Demo Café",
            "serviceId": "social-media-management",
            "budgetInr": "6000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert pdf_6.status_code == 422


@pytest.mark.parametrize(
    ("budget", "expected_eligible", "expected_tier", "expected_total", "expected_rem_or_short"),
    [
        ("6999.99", False, None, 0, "₹0.01"),
        ("7000", True, "starter", 7000, "₹0"),
        ("8999.99", True, "starter", 7000, "₹1,999.99"),
        ("9000", True, "growth", 9000, "₹0"),
        ("13999.99", True, "growth", 9000, "₹4,999.99"),
        ("14000", True, "standard", 14000, "₹0"),
    ],
)
def test_fit_to_budget_exact_thresholds(
    budget, expected_eligible, expected_tier, expected_total, expected_rem_or_short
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
    if expected_eligible:
        assert data["budgetRemainingFormatted"] == expected_rem_or_short
    else:
        assert data["shortfallFormatted"] == expected_rem_or_short


def test_editable_proposal_details_and_next_steps_in_preview_and_pdf():
    payload = {
        "clientName": "Demo Café",
        "serviceId": "social-media-management",
        "budgetInr": "15000",
        "pricingMode": "standard",
        "objective": "Drive weekend footfall and direct espresso pre-orders.",
        "timelineText": "Phase 1: Audit and shoot\nPhase 2: Launch daily reels",
        "validUntil": "2026-12-31",
    }
    prev = client.post("/api/proposals/preview", json=payload)
    assert prev.status_code == 200
    pdata = prev.json()
    assert pdata["objective"] == "Drive weekend footfall and direct espresso pre-orders."
    assert pdata["timeline"] == [
        {"when": "Phase 1", "what": "Audit and shoot"},
        {"when": "Phase 2", "what": "Launch daily reels"},
    ]
    assert pdata["validUntil"] == "2026-12-31"
    assert pdata["validUntilFormatted"] == "31 Dec 2026"
    assert any("31 Dec 2026" in step for step in pdata["nextSteps"])
    assert any("Phase 1" in step for step in pdata["nextSteps"])

    pdf = client.post("/api/proposals/pdf", json=payload)
    assert pdf.status_code == 200
    pdf_text = _extract_pdf_text(pdf.content)
    assert "Drive weekend footfall" in pdf_text
    assert "Phase 1" in pdf_text
    assert "Launch daily reels" in pdf_text
    assert "31 Dec 2026" in pdf_text
    assert "Next Steps" in pdf_text


def test_website_landing_page_service_pricing_and_isolation():
    # Fit at 15,000 picks Growth (5 sections * 2000 + 2 revisions * 1500 = 13,000)
    resp = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Naya Roasters",
            "serviceId": "website-landing-page",
            "budgetInr": "15000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["serviceId"] == "website-landing-page"
    assert data["serviceName"] == "Website Landing Page"
    assert data["selectedTierId"] == "growth"
    assert data["totalInr"] == 13000
    assert data["totalFormatted"] == "₹13,000"
    assert data["budgetRemainingInr"] == 2000
    assert data["reductionSummary"] == "2 fewer sections and 1 fewer revision round"
    assert [(i["id"], i["quantity"], i["amountInr"]) for i in data["lineItems"]] == [
        ("section", 5, 10000),
        ("revision_round", 2, 3000),
    ]

    # Social media item keys must be rejected on Website Landing Page
    bleed = client.post(
        "/api/proposals/preview",
        json={
            "clientName": "Naya Roasters",
            "serviceId": "website-landing-page",
            "budgetInr": "15000",
            "pricingMode": "standard",
            "customQuantities": {"post": 8, "reel": 4},
        },
    )
    assert bleed.status_code == 422
    assert "customQuantities" in bleed.json()["errors"]

    pdf_resp = client.post(
        "/api/proposals/pdf",
        json={
            "clientName": "Naya Roasters",
            "serviceId": "website-landing-page",
            "budgetInr": "15000",
            "pricingMode": "fit_to_budget",
        },
    )
    assert pdf_resp.status_code == 200
    pdf_text = _extract_pdf_text(pdf_resp.content)
    assert "Website Landing Page" in pdf_text
    assert "Landing page sections" in pdf_text
    assert "₹10,000" in pdf_text
    assert "₹3,000" in pdf_text
    assert "₹13,000" in pdf_text
    assert "₹15,000" not in pdf_text


@pytest.mark.parametrize(
    ("payload", "expected_error_keys"),
    [
        ({"clientName": "", "serviceId": "", "budgetInr": ""}, {"clientName", "serviceId", "budgetInr"}),
        ({"clientName": "   ", "serviceId": "social-media-management", "budgetInr": "15000"}, {"clientName"}),
        ({"clientName": "Demo Café", "serviceId": "unknown-service", "budgetInr": "15000"}, {"serviceId"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "pricingMode": "invalid"}, {"pricingMode"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "0"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "Infinity"}, {"budgetInr"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "objective": "   "}, {"objective"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "timelineText": "  \n  "}, {"timelineText"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "validUntil": "2026-02-30"}, {"validUntil"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "customQuantities": {"post": 1.5}}, {"customQuantities"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "customQuantities": {"post": -1}}, {"customQuantities"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "customQuantities": {"post": 0, "reel": 0}}, {"customQuantities"}),
        ({"clientName": "Demo Café", "serviceId": "social-media-management", "budgetInr": "15000", "customQuantities": {"post": True}}, {"customQuantities"}),
    ],
)
def test_preview_and_pdf_reject_invalid_inputs(payload, expected_error_keys):
    for endpoint in ("/api/proposals/preview", "/api/proposals/pdf"):
        resp = client.post(endpoint, json=payload)
        assert resp.status_code == 422
        body = resp.json()
        assert expected_error_keys.issubset(set(body["errors"].keys()))


def test_pdf_growth_9000_clean_client_facing_pdf():
    assert format_paise_inr(15000000) == "₹1,50,000"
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
    text = _extract_pdf_text(resp.content)
    assert "Growth" in text
    assert "₹9,000" in text
    assert "Next Steps" in text
    assert "₹10,000" not in text
    assert "remaining" not in text.lower()
    assert "fewer" not in text.lower()


def test_production_static_serving(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><html><body>Auraa Built</body></html>")
    (assets / "app.js").write_text("console.log('ok');")

    prod_client = TestClient(create_app(dist_dir=tmp_path))
    assert prod_client.get("/").status_code == 200
    assert prod_client.get("/assets/app.js").status_code == 200
    assert prod_client.get("/api/health").json() == {"status": "ok"}
