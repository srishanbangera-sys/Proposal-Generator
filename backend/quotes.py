"""Server-side validation, integer-paise pricing, and single package/quote builder."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import math
import re
import unicodedata
from typing import Any

from .catalogue import (
    SAMPLE_CLIENT_NAMES,
    SERVICES,
    VALID_PRICING_MODES,
    PackageTier,
    ServiceDefinition,
)

_BUDGET_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_MAX_CLIENT_NAME_LEN = 200
_MAX_BUDGET_INR = Decimal("100000000000")  # 10,000 crore sanity limit


class ProposalValidationError(ValueError):
    """Raised when one or more proposal request fields fail validation."""

    def __init__(self, errors: dict[str, str], message: str = "Invalid proposal input.") -> None:
        super().__init__(message)
        self.errors = errors
        self.message = message


@dataclass(frozen=True)
class PricedLineItem:
    id: str
    label: str
    unit_singular: str
    unit_plural: str
    quantity: int
    unit_price_paise: int
    amount_paise: int

    @property
    def unit_price_inr(self) -> int | float:
        return paise_to_inr_number(self.unit_price_paise)

    @property
    def amount_inr(self) -> int | float:
        return paise_to_inr_number(self.amount_paise)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "quantity": self.quantity,
            "unitPricePaise": self.unit_price_paise,
            "unitPriceInr": self.unit_price_inr,
            "unitPriceFormatted": format_paise_inr(self.unit_price_paise),
            "amountPaise": self.amount_paise,
            "amountInr": self.amount_inr,
            "amountFormatted": format_paise_inr(self.amount_paise),
        }


@dataclass(frozen=True)
class PricedPackage:
    tier: PackageTier
    line_items: tuple[PricedLineItem, ...]
    total_paise: int


@dataclass(frozen=True)
class TierReduction:
    id: str
    label: str
    standard_qty: int
    selected_qty: int
    fewer_count: int
    phrase: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "standardQty": self.standard_qty,
            "selectedQty": self.selected_qty,
            "fewerCount": self.fewer_count,
            "phrase": self.phrase,
        }


@dataclass(frozen=True)
class ProposalQuote:
    client_name: str
    service: ServiceDefinition
    pricing_mode: str
    is_sample: bool
    has_eligible_package: bool
    selected_tier: PackageTier | None
    line_items: tuple[PricedLineItem, ...]
    budget_paise: int
    total_paise: int
    over_budget_paise: int
    budget_remaining_paise: int
    minimum_tier: PackageTier
    minimum_package_paise: int
    shortfall_paise: int
    reductions: tuple[TierReduction, ...]
    reduction_summary: str | None

    @property
    def is_over_budget(self) -> bool:
        return self.over_budget_paise > 0

    @property
    def budget_inr(self) -> int | float:
        return paise_to_inr_number(self.budget_paise)

    @property
    def total_inr(self) -> int | float:
        return paise_to_inr_number(self.total_paise)

    @property
    def over_budget_inr(self) -> int | float:
        return paise_to_inr_number(self.over_budget_paise)

    @property
    def budget_remaining_inr(self) -> int | float:
        return paise_to_inr_number(self.budget_remaining_paise)

    @property
    def minimum_package_inr(self) -> int | float:
        return paise_to_inr_number(self.minimum_package_paise)

    @property
    def shortfall_inr(self) -> int | float:
        return paise_to_inr_number(self.shortfall_paise)

    def to_preview_dict(self) -> dict[str, Any]:
        return {
            "clientName": self.client_name,
            "serviceId": self.service.id,
            "serviceName": self.service.name,
            "durationLabel": self.service.duration_label,
            "pricingMode": self.pricing_mode,
            "isSample": self.is_sample,
            "isDemoRates": True,
            "hasEligiblePackage": self.has_eligible_package,
            "selectedTierId": self.selected_tier.id if self.selected_tier else None,
            "selectedTierName": self.selected_tier.name if self.selected_tier else None,
            "selectedTierSummary": self.selected_tier.summary if self.selected_tier else None,
            "objective": self.service.objective,
            "deliverables": list(self.service.deliverables),
            "timeline": [{"when": step.when, "what": step.what} for step in self.service.timeline],
            "lineItems": [item.to_dict() for item in self.line_items],
            "budgetPaise": self.budget_paise,
            "budgetInr": self.budget_inr,
            "budgetFormatted": format_paise_inr(self.budget_paise),
            "totalPaise": self.total_paise,
            "totalInr": self.total_inr,
            "totalFormatted": format_paise_inr(self.total_paise),
            "overBudgetPaise": self.over_budget_paise,
            "overBudgetInr": self.over_budget_inr,
            "overBudgetFormatted": format_paise_inr(self.over_budget_paise),
            "isOverBudget": self.is_over_budget,
            "budgetRemainingPaise": self.budget_remaining_paise,
            "budgetRemainingInr": self.budget_remaining_inr,
            "budgetRemainingFormatted": format_paise_inr(self.budget_remaining_paise),
            "minimumTierName": self.minimum_tier.name,
            "minimumPackagePaise": self.minimum_package_paise,
            "minimumPackageInr": self.minimum_package_inr,
            "minimumPackageFormatted": format_paise_inr(self.minimum_package_paise),
            "shortfallPaise": self.shortfall_paise,
            "shortfallInr": self.shortfall_inr,
            "shortfallFormatted": format_paise_inr(self.shortfall_paise),
            "reductionsFromStandard": [item.to_dict() for item in self.reductions],
            "reductionSummary": self.reduction_summary,
        }


def paise_to_inr_number(paise: int) -> int | float:
    """Convert integer paise to an int when whole rupees, else a float."""
    if paise % 100 == 0:
        return paise // 100
    return float(Decimal(paise) / Decimal(100))


def format_paise_inr(paise: int) -> str:
    """Format integer paise using Indian digit grouping and the ₹ symbol."""
    sign = "-" if paise < 0 else ""
    abs_paise = abs(paise)
    rupees, rem_paise = divmod(abs_paise, 100)

    digits = str(rupees)
    if len(digits) <= 3:
        grouped = digits
    else:
        tail = digits[-3:]
        head = digits[:-3]
        chunks = [head[max(0, i - 2) : i] for i in range(len(head), 0, -2)][::-1]
        grouped = f"{','.join(chunks)},{tail}"

    if rem_paise:
        return f"{sign}₹{grouped}.{rem_paise:02d}"
    return f"{sign}₹{grouped}"


def parse_budget_paise(raw_budget: Any) -> int:
    """Parse and validate budgetInr into positive integer paise."""
    if raw_budget is None or isinstance(raw_budget, bool):
        raise ValueError("Enter the client's budget in rupees.")

    if isinstance(raw_budget, int):
        dec = Decimal(raw_budget)
    elif isinstance(raw_budget, float):
        if not math.isfinite(raw_budget):
            raise ValueError("Budget must be a finite number.")
        dec = Decimal(str(raw_budget))
    elif isinstance(raw_budget, str):
        cleaned = raw_budget.strip().replace(",", "").replace("₹", "").replace(" ", "")
        if cleaned == "":
            raise ValueError("Enter the client's budget in rupees.")
        if not _BUDGET_RE.match(cleaned):
            raise ValueError("Use numbers only, for example 15000.")
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError("Use numbers only, for example 15000.") from exc
    else:
        raise ValueError("Use numbers only, for example 15000.")

    if not dec.is_finite():
        raise ValueError("Budget must be a finite number.")
    if dec <= 0:
        raise ValueError("Budget must be greater than zero.")
    if dec > _MAX_BUDGET_INR:
        raise ValueError("Budget exceeds the maximum supported amount.")

    paise_dec = dec * 100
    if paise_dec != paise_dec.to_integral_value():
        raise ValueError("Use at most two decimal places for budget in rupees.")

    return int(paise_dec)


def normalize_pricing_mode(raw_mode: Any) -> str:
    """Validate and normalize pricingMode, defaulting omitted/None to 'standard'."""
    if raw_mode is None:
        return "standard"
    if not isinstance(raw_mode, str) or raw_mode.strip() not in VALID_PRICING_MODES:
        raise ValueError("Choose Standard package or Fit to budget.")
    return raw_mode.strip()


def validate_proposal_input(
    client_name: Any,
    service_id: Any,
    budget_inr: Any,
    pricing_mode: Any = "standard",
) -> tuple[str, ServiceDefinition, int, str]:
    """Validate and normalize proposal inputs, collecting all field errors."""
    errors: dict[str, str] = {}

    normalized_name = ""
    if not isinstance(client_name, str) or not client_name.strip():
        errors["clientName"] = "Enter the client's name."
    else:
        normalized_name = " ".join(client_name.strip().split())
        if len(normalized_name) > _MAX_CLIENT_NAME_LEN:
            errors["clientName"] = (
                f"Client name must be {_MAX_CLIENT_NAME_LEN} characters or fewer."
            )

    service: ServiceDefinition | None = None
    if not isinstance(service_id, str) or not service_id.strip():
        errors["serviceId"] = "Choose a service."
    else:
        service = SERVICES.get(service_id.strip())
        if service is None:
            errors["serviceId"] = "Selected service is not available."

    budget_paise = 0
    try:
        budget_paise = parse_budget_paise(budget_inr)
    except ValueError as exc:
        errors["budgetInr"] = str(exc)

    normalized_mode = "standard"
    try:
        normalized_mode = normalize_pricing_mode(pricing_mode)
    except ValueError as exc:
        errors["pricingMode"] = str(exc)

    if errors or service is None:
        raise ProposalValidationError(errors)

    return normalized_name, service, budget_paise, normalized_mode


def _price_tier(tier: PackageTier) -> PricedPackage:
    priced_items = tuple(
        PricedLineItem(
            id=item.id,
            label=item.label,
            unit_singular=item.unit_singular,
            unit_plural=item.unit_plural,
            quantity=item.quantity,
            unit_price_paise=item.unit_inr * 100,
            amount_paise=item.quantity * item.unit_inr * 100,
        )
        for item in tier.line_items
    )
    total_paise = sum(item.amount_paise for item in priced_items)
    return PricedPackage(tier=tier, line_items=priced_items, total_paise=total_paise)


def _join_phrases(phrases: list[str]) -> str:
    if not phrases:
        return ""
    if len(phrases) == 1:
        return phrases[0]
    if len(phrases) == 2:
        return f"{phrases[0]} and {phrases[1]}"
    return f"{', '.join(phrases[:-1])}, and {phrases[-1]}"


def _compute_reductions(
    standard_pkg: PricedPackage, selected_pkg: PricedPackage
) -> tuple[tuple[TierReduction, ...], str | None]:
    if selected_pkg.tier.id == standard_pkg.tier.id:
        return (), None

    selected_qty_by_id = {item.id: item.quantity for item in selected_pkg.line_items}
    reductions: list[TierReduction] = []

    for std_item in standard_pkg.line_items:
        selected_qty = selected_qty_by_id.get(std_item.id, 0)
        fewer = std_item.quantity - selected_qty
        if fewer > 0:
            unit = std_item.unit_singular if fewer == 1 else std_item.unit_plural
            reductions.append(
                TierReduction(
                    id=std_item.id,
                    label=std_item.label,
                    standard_qty=std_item.quantity,
                    selected_qty=selected_qty,
                    fewer_count=fewer,
                    phrase=f"{fewer} fewer {unit}",
                )
            )

    if not reductions:
        return (), None

    summary = _join_phrases([item.phrase for item in reductions])
    return tuple(reductions), summary


def build_proposal_quote(
    client_name: Any,
    service_id: Any,
    budget_inr: Any,
    pricing_mode: Any = "standard",
) -> ProposalQuote:
    """Single server-side package selection & quote calculation for preview and PDF."""
    normalized_name, service, budget_paise, normalized_mode = validate_proposal_input(
        client_name=client_name,
        service_id=service_id,
        budget_inr=budget_inr,
        pricing_mode=pricing_mode,
    )

    priced_packages = [_price_tier(tier) for tier in service.tiers]
    packages_by_id = {pkg.tier.id: pkg for pkg in priced_packages}
    standard_pkg = packages_by_id[service.standard_tier_id]
    minimum_pkg = min(priced_packages, key=lambda pkg: pkg.total_paise)
    is_sample = normalized_name.casefold() in SAMPLE_CLIENT_NAMES

    if normalized_mode == "standard":
        selected_pkg = standard_pkg
        total_paise = selected_pkg.total_paise
        over_budget_paise = max(0, total_paise - budget_paise)
        budget_remaining_paise = max(0, budget_paise - total_paise)
        return ProposalQuote(
            client_name=normalized_name,
            service=service,
            pricing_mode=normalized_mode,
            is_sample=is_sample,
            has_eligible_package=True,
            selected_tier=selected_pkg.tier,
            line_items=selected_pkg.line_items,
            budget_paise=budget_paise,
            total_paise=total_paise,
            over_budget_paise=over_budget_paise,
            budget_remaining_paise=budget_remaining_paise,
            minimum_tier=minimum_pkg.tier,
            minimum_package_paise=minimum_pkg.total_paise,
            shortfall_paise=0,
            reductions=(),
            reduction_summary=None,
        )

    # Fit to budget: pick highest-priced curated tier whose total fits within budget.
    eligible = [pkg for pkg in priced_packages if pkg.total_paise <= budget_paise]
    if not eligible:
        shortfall_paise = minimum_pkg.total_paise - budget_paise
        return ProposalQuote(
            client_name=normalized_name,
            service=service,
            pricing_mode=normalized_mode,
            is_sample=is_sample,
            has_eligible_package=False,
            selected_tier=None,
            line_items=(),
            budget_paise=budget_paise,
            total_paise=0,
            over_budget_paise=0,
            budget_remaining_paise=0,
            minimum_tier=minimum_pkg.tier,
            minimum_package_paise=minimum_pkg.total_paise,
            shortfall_paise=shortfall_paise,
            reductions=(),
            reduction_summary=None,
        )

    selected_pkg = max(eligible, key=lambda pkg: pkg.total_paise)
    total_paise = selected_pkg.total_paise
    budget_remaining_paise = budget_paise - total_paise
    reductions, reduction_summary = _compute_reductions(standard_pkg, selected_pkg)

    return ProposalQuote(
        client_name=normalized_name,
        service=service,
        pricing_mode=normalized_mode,
        is_sample=is_sample,
        has_eligible_package=True,
        selected_tier=selected_pkg.tier,
        line_items=selected_pkg.line_items,
        budget_paise=budget_paise,
        total_paise=total_paise,
        over_budget_paise=0,
        budget_remaining_paise=budget_remaining_paise,
        minimum_tier=minimum_pkg.tier,
        minimum_package_paise=minimum_pkg.total_paise,
        shortfall_paise=0,
        reductions=reductions,
        reduction_summary=reduction_summary,
    )


def build_pdf_filename(client_name: str, tier_id: str | None = None) -> str:
    """Build a safe ASCII attachment filename for the generated proposal PDF."""
    ascii_name = (
        unicodedata.normalize("NFKD", client_name)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    tier_slug = re.sub(r"[^a-z0-9]+", "-", (tier_id or "").lower()).strip("-")

    parts = ["auraa-proposal"]
    if slug:
        parts.append(slug[:50].rstrip("-"))
    if tier_slug:
        parts.append(tier_slug)
    return f"{'-'.join(parts)}.pdf"
