"""Server-side validation, integer-paise pricing, and single package/quote builder."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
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
    TimelineStep,
)

_BUDGET_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MAX_CLIENT_NAME_LEN = 200
_MAX_OBJECTIVE_LEN = 600
_MAX_TIMELINE_LEN = 1200
_MAX_TIMELINE_STEPS = 15
_MAX_QTY_PER_ITEM = 1000
_MAX_BUDGET_INR = Decimal("100000000000")  # 10,000 crore sanity limit
_DEFAULT_VALIDITY_DAYS = 14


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
    recommended_quantity: int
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
            "recommendedQuantity": self.recommended_quantity,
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
    is_customized: bool
    selected_tier: PackageTier | None
    objective: str
    timeline: tuple[TimelineStep, ...]
    valid_until: date
    next_steps: tuple[str, ...]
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

    @property
    def valid_until_iso(self) -> str:
        return self.valid_until.isoformat()

    @property
    def valid_until_formatted(self) -> str:
        return format_date_display(self.valid_until)

    def to_preview_dict(self) -> dict[str, Any]:
        return {
            "clientName": self.client_name,
            "serviceId": self.service.id,
            "serviceName": self.service.name,
            "durationLabel": self.service.duration_label,
            "demoRatesNote": self.service.demo_rates_note,
            "pricingMode": self.pricing_mode,
            "isSample": self.is_sample,
            "isDemoRates": self.service.is_demo,
            "isEstimate": True,
            "hasEligiblePackage": self.has_eligible_package,
            "isCustomized": self.is_customized,
            "selectedTierId": self.selected_tier.id if self.selected_tier else None,
            "selectedTierName": self.selected_tier.name if self.selected_tier else None,
            "selectedTierSummary": self.selected_tier.summary if self.selected_tier else None,
            "objective": self.objective,
            "deliverables": list(self.service.deliverables),
            "timeline": [{"when": step.when, "what": step.what} for step in self.timeline],
            "timelineText": format_timeline_text(self.timeline),
            "validUntil": self.valid_until_iso,
            "validUntilFormatted": self.valid_until_formatted,
            "nextSteps": list(self.next_steps),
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

    def to_approved_snapshot(
        self,
        *,
        approved_by_name: str,
        approved_at: datetime,
    ) -> dict[str, Any]:
        """Build an immutable client-facing quote snapshot (no internal budget or notes)."""
        if not self.has_eligible_package or self.selected_tier is None:
            raise ValueError("Cannot build an approved snapshot without an eligible package.")

        return {
            "clientName": self.client_name,
            "serviceId": self.service.id,
            "serviceName": self.service.name,
            "durationLabel": self.service.duration_label,
            "ratesNote": self.service.demo_rates_note,
            "isDemoRates": self.service.is_demo,
            "isSample": self.is_sample,
            "pricingMode": self.pricing_mode,
            "selectedTierId": self.selected_tier.id,
            "selectedTierName": self.selected_tier.name,
            "selectedTierSummary": self.selected_tier.summary,
            "isCustomized": self.is_customized,
            "objective": self.objective,
            "deliverables": list(self.service.deliverables),
            "timeline": [{"when": step.when, "what": step.what} for step in self.timeline],
            "timelineText": format_timeline_text(self.timeline),
            "validUntil": self.valid_until_iso,
            "validUntilFormatted": self.valid_until_formatted,
            "nextSteps": list(self.next_steps),
            "lineItems": [item.to_dict() for item in self.line_items],
            "totalPaise": self.total_paise,
            "totalInr": self.total_inr,
            "totalFormatted": format_paise_inr(self.total_paise),
            "approvedAt": approved_at.isoformat(),
            "approvedByName": approved_by_name,
        }


def default_valid_until_date(today: date | None = None) -> date:
    base = today if today is not None else date.today()
    return base + timedelta(days=_DEFAULT_VALIDITY_DAYS)


def format_date_display(value: date) -> str:
    return f"{value.day} {value.strftime('%b %Y')}"


def format_timeline_text(steps: tuple[TimelineStep, ...] | list[dict[str, str]]) -> str:
    lines: list[str] = []
    for step in steps:
        if isinstance(step, dict):
            lines.append(f"{step['when']}: {step['what']}")
        else:
            lines.append(f"{step.when}: {step.what}")
    return "\n".join(lines)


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


def parse_objective(raw_objective: Any, service: ServiceDefinition | None) -> str:
    if raw_objective is None:
        return service.objective if service is not None else ""
    if not isinstance(raw_objective, str) or not raw_objective.strip():
        raise ValueError("Enter the proposal objective.")
    normalized = " ".join(raw_objective.strip().split())
    if len(normalized) > _MAX_OBJECTIVE_LEN:
        raise ValueError(f"Objective must be {_MAX_OBJECTIVE_LEN} characters or fewer.")
    return normalized


def parse_timeline(
    raw_timeline: Any, service: ServiceDefinition | None
) -> tuple[TimelineStep, ...]:
    if raw_timeline is None:
        return service.timeline if service is not None else ()
    if not isinstance(raw_timeline, str) or not raw_timeline.strip():
        raise ValueError("Enter at least one delivery timeline milestone.")
    if len(raw_timeline) > _MAX_TIMELINE_LEN:
        raise ValueError(
            f"Delivery timeline must be {_MAX_TIMELINE_LEN} characters or fewer."
        )

    lines = [line.strip() for line in raw_timeline.splitlines() if line.strip()]
    if not lines:
        raise ValueError("Enter at least one delivery timeline milestone.")
    if len(lines) > _MAX_TIMELINE_STEPS:
        raise ValueError(
            f"Use {_MAX_TIMELINE_STEPS} or fewer delivery timeline milestones."
        )

    steps: list[TimelineStep] = []
    for idx, line in enumerate(lines, start=1):
        if ":" in line:
            when_part, what_part = line.split(":", 1)
            when = when_part.strip()[:40]
            what = what_part.strip()
            if when and what:
                steps.append(TimelineStep(when=when, what=what))
                continue
        steps.append(TimelineStep(when=f"Step {idx}", what=line))
    return tuple(steps)


def parse_valid_until(raw_date: Any) -> date:
    if raw_date is None:
        return default_valid_until_date()
    if isinstance(raw_date, date) and not isinstance(raw_date, datetime):
        return raw_date
    if not isinstance(raw_date, str) or not raw_date.strip():
        raise ValueError("Choose a quote validity date.")
    cleaned = raw_date.strip()
    if not _ISO_DATE_RE.match(cleaned):
        raise ValueError("Use YYYY-MM-DD format for the quote validity date.")
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError("Choose a valid calendar date.") from exc


def parse_custom_quantities(
    raw_quantities: Any,
    recommended_pkg: PricedPackage,
) -> dict[str, int]:
    """Validate optional custom line-item quantities as whole integers >= 0."""
    if raw_quantities is None:
        return {}
    if not isinstance(raw_quantities, dict):
        raise ValueError("Deliverable quantities must be provided per item.")

    allowed_ids = {item.id for item in recommended_pkg.line_items}
    parsed: dict[str, int] = {}

    for raw_key, raw_val in raw_quantities.items():
        if not isinstance(raw_key, str) or raw_key not in allowed_ids:
            raise ValueError("Unknown deliverable item for the selected service.")

        if isinstance(raw_val, bool) or raw_val is None:
            raise ValueError("Enter whole numbers (0 or more) for deliverable quantities.")
        if isinstance(raw_val, int):
            qty = raw_val
        elif isinstance(raw_val, str):
            stripped = raw_val.strip()
            if not re.fullmatch(r"\d+", stripped):
                raise ValueError("Enter whole numbers (0 or more) for deliverable quantities.")
            qty = int(stripped)
        else:
            raise ValueError("Enter whole numbers (0 or more) for deliverable quantities.")

        if qty < 0 or qty > _MAX_QTY_PER_ITEM:
            raise ValueError(
                f"Quantities must be whole numbers between 0 and {_MAX_QTY_PER_ITEM}."
            )
        parsed[raw_key] = qty

    return parsed


def validate_proposal_fields(
    *,
    client_name: Any,
    service: ServiceDefinition | None,
    budget_inr: Any,
    pricing_mode: Any = "standard",
    objective: Any = None,
    timeline_text: Any = None,
    valid_until: Any = None,
    missing_service_message: str = "Selected service is not available.",
) -> tuple[str, ServiceDefinition, int, str, str, tuple[TimelineStep, ...], date]:
    """Validate and normalize proposal inputs against a resolved ServiceDefinition."""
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

    if service is None:
        errors["serviceId"] = missing_service_message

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

    resolved_objective = ""
    try:
        resolved_objective = parse_objective(objective, service)
    except ValueError as exc:
        errors["objective"] = str(exc)

    resolved_timeline: tuple[TimelineStep, ...] = ()
    try:
        resolved_timeline = parse_timeline(timeline_text, service)
    except ValueError as exc:
        errors["timelineText"] = str(exc)

    resolved_valid_until = default_valid_until_date()
    try:
        resolved_valid_until = parse_valid_until(valid_until)
    except ValueError as exc:
        errors["validUntil"] = str(exc)

    if errors or service is None:
        raise ProposalValidationError(errors)

    return (
        normalized_name,
        service,
        budget_paise,
        normalized_mode,
        resolved_objective,
        resolved_timeline,
        resolved_valid_until,
    )


def _price_tier(tier: PackageTier) -> PricedPackage:
    priced_items = tuple(
        PricedLineItem(
            id=item.id,
            label=item.label,
            unit_singular=item.unit_singular,
            unit_plural=item.unit_plural,
            quantity=item.quantity,
            recommended_quantity=item.quantity,
            unit_price_paise=item.unit_paise,
            amount_paise=item.quantity * item.unit_paise,
        )
        for item in tier.line_items
    )
    total_paise = sum(item.amount_paise for item in priced_items)
    return PricedPackage(tier=tier, line_items=priced_items, total_paise=total_paise)


def _apply_custom_quantities(
    recommended_pkg: PricedPackage,
    custom_quantities: Any,
) -> tuple[tuple[PricedLineItem, ...], int, bool]:
    try:
        parsed_overrides = parse_custom_quantities(custom_quantities, recommended_pkg)
    except ValueError as exc:
        raise ProposalValidationError({"customQuantities": str(exc)}, message=str(exc)) from exc

    if not parsed_overrides:
        return recommended_pkg.line_items, recommended_pkg.total_paise, False

    items: list[PricedLineItem] = []
    for base in recommended_pkg.line_items:
        qty = parsed_overrides.get(base.id, base.recommended_quantity)
        items.append(
            PricedLineItem(
                id=base.id,
                label=base.label,
                unit_singular=base.unit_singular,
                unit_plural=base.unit_plural,
                quantity=qty,
                recommended_quantity=base.recommended_quantity,
                unit_price_paise=base.unit_price_paise,
                amount_paise=qty * base.unit_price_paise,
            )
        )

    if sum(item.quantity for item in items) <= 0:
        msg = "Keep at least one deliverable with a quantity of 1 or more."
        raise ProposalValidationError({"customQuantities": msg}, message=msg)

    is_customized = any(item.quantity != item.recommended_quantity for item in items)
    total_paise = sum(item.amount_paise for item in items)
    return tuple(items), total_paise, is_customized


def _join_phrases(phrases: list[str]) -> str:
    if not phrases:
        return ""
    if len(phrases) == 1:
        return phrases[0]
    if len(phrases) == 2:
        return f"{phrases[0]} and {phrases[1]}"
    return f"{', '.join(phrases[:-1])}, and {phrases[-1]}"


def _compute_reductions(
    standard_pkg: PricedPackage,
    effective_items: tuple[PricedLineItem, ...],
    tier_id: str,
) -> tuple[tuple[TierReduction, ...], str | None]:
    if tier_id == standard_pkg.tier.id:
        return (), None

    selected_qty_by_id = {item.id: item.quantity for item in effective_items}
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


def _build_next_steps(
    valid_until: date,
    timeline: tuple[TimelineStep, ...],
    tier_name: str | None,
) -> tuple[str, ...]:
    first_milestone = timeline[0].when if timeline else "Week 1"
    package_phrase = f"the {tier_name} package scope" if tier_name else "the proposal scope"
    return (
        f"Review {package_phrase}, deliverables, and pricing above.",
        f"Confirm written approval on or before {format_date_display(valid_until)}.",
        f"Share brand assets and key contacts to kick off {first_milestone}.",
    )


def build_proposal_quote_for_service(
    service: ServiceDefinition | None,
    *,
    client_name: Any,
    budget_inr: Any,
    pricing_mode: Any = "standard",
    custom_quantities: Any = None,
    objective: Any = None,
    timeline_text: Any = None,
    valid_until: Any = None,
    missing_service_message: str = "Selected service is not available.",
) -> ProposalQuote:
    """Single server-side package selection & quote calculation from a ServiceDefinition."""
    (
        normalized_name,
        resolved_service,
        budget_paise,
        normalized_mode,
        resolved_objective,
        resolved_timeline,
        resolved_valid_until,
    ) = validate_proposal_fields(
        client_name=client_name,
        service=service,
        budget_inr=budget_inr,
        pricing_mode=pricing_mode,
        objective=objective,
        timeline_text=timeline_text,
        valid_until=valid_until,
        missing_service_message=missing_service_message,
    )

    priced_packages = [_price_tier(tier) for tier in resolved_service.tiers]
    if not priced_packages:
        raise ProposalValidationError(
            {"serviceId": "Service has no configured package tiers."}
        )

    packages_by_id = {pkg.tier.id: pkg for pkg in priced_packages}
    standard_pkg = packages_by_id.get(
        resolved_service.standard_tier_id,
        max(priced_packages, key=lambda pkg: pkg.total_paise),
    )
    minimum_pkg = min(priced_packages, key=lambda pkg: pkg.total_paise)
    is_sample = resolved_service.is_demo and (
        normalized_name.casefold() in SAMPLE_CLIENT_NAMES
    )

    if normalized_mode == "standard":
        selected_pkg = standard_pkg
        effective_items, total_paise, is_customized = _apply_custom_quantities(
            selected_pkg, custom_quantities
        )
        over_budget_paise = max(0, total_paise - budget_paise)
        budget_remaining_paise = max(0, budget_paise - total_paise)
        return ProposalQuote(
            client_name=normalized_name,
            service=resolved_service,
            pricing_mode=normalized_mode,
            is_sample=is_sample,
            has_eligible_package=True,
            is_customized=is_customized,
            selected_tier=selected_pkg.tier,
            objective=resolved_objective,
            timeline=resolved_timeline,
            valid_until=resolved_valid_until,
            next_steps=_build_next_steps(
                resolved_valid_until, resolved_timeline, selected_pkg.tier.name
            ),
            line_items=effective_items,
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

    # Fit to budget: pick highest-priced curated tier whose base total fits within budget.
    eligible = [pkg for pkg in priced_packages if pkg.total_paise <= budget_paise]
    if not eligible:
        shortfall_paise = minimum_pkg.total_paise - budget_paise
        return ProposalQuote(
            client_name=normalized_name,
            service=resolved_service,
            pricing_mode=normalized_mode,
            is_sample=is_sample,
            has_eligible_package=False,
            is_customized=False,
            selected_tier=None,
            objective=resolved_objective,
            timeline=resolved_timeline,
            valid_until=resolved_valid_until,
            next_steps=_build_next_steps(resolved_valid_until, resolved_timeline, None),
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
    effective_items, total_paise, is_customized = _apply_custom_quantities(
        selected_pkg, custom_quantities
    )
    over_budget_paise = max(0, total_paise - budget_paise)
    budget_remaining_paise = max(0, budget_paise - total_paise)
    reductions, reduction_summary = (
        ((), None)
        if is_customized
        else _compute_reductions(standard_pkg, effective_items, selected_pkg.tier.id)
    )

    return ProposalQuote(
        client_name=normalized_name,
        service=resolved_service,
        pricing_mode=normalized_mode,
        is_sample=is_sample,
        has_eligible_package=True,
        is_customized=is_customized,
        selected_tier=selected_pkg.tier,
        objective=resolved_objective,
        timeline=resolved_timeline,
        valid_until=resolved_valid_until,
        next_steps=_build_next_steps(
            resolved_valid_until, resolved_timeline, selected_pkg.tier.name
        ),
        line_items=effective_items,
        budget_paise=budget_paise,
        total_paise=total_paise,
        over_budget_paise=over_budget_paise,
        budget_remaining_paise=budget_remaining_paise,
        minimum_tier=minimum_pkg.tier,
        minimum_package_paise=minimum_pkg.total_paise,
        shortfall_paise=0,
        reductions=reductions,
        reduction_summary=reduction_summary,
    )


def build_proposal_quote(
    client_name: Any,
    service_id: Any,
    budget_inr: Any,
    pricing_mode: Any = "standard",
    custom_quantities: Any = None,
    objective: Any = None,
    timeline_text: Any = None,
    valid_until: Any = None,
    services_map: dict[str, ServiceDefinition] | None = None,
) -> ProposalQuote:
    """Resolve a service ID from a map (default DEMO_SERVICES) and compute quote."""
    catalogue = services_map if services_map is not None else SERVICES
    if not isinstance(service_id, str) or not service_id.strip():
        service = None
        msg = "Choose a service."
    else:
        service = catalogue.get(service_id.strip())
        msg = "Selected service is not available."

    return build_proposal_quote_for_service(
        service,
        client_name=client_name,
        budget_inr=budget_inr,
        pricing_mode=pricing_mode,
        custom_quantities=custom_quantities,
        objective=objective,
        timeline_text=timeline_text,
        valid_until=valid_until,
        missing_service_message=msg,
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
