"""Admin-only review queue, approval snapshots, catalogue management, and invites."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_user_invite, require_admin
from .catalogue_store import get_catalogue_service, list_catalogue_services
from .config import Settings, get_settings
from .db import get_async_session
from .models import (
    CatalogueRateItem,
    CatalogueService,
    CatalogueTier,
    Invite,
    Proposal,
    User,
)
from .quotes import (
    ProposalValidationError,
    build_proposal_quote_for_service,
    default_valid_until_date,
    format_paise_inr,
    format_timeline_text,
    paise_to_inr_number,
)
from .serializers import (
    serialize_admin_proposal,
    serialize_invite,
    serialize_service_summary,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,78}[a-z0-9]$")


class AdminProposalEditRequest(BaseModel):
    clientName: Any = None
    serviceId: Any = None
    budgetInr: Any = None
    pricingMode: Any = None
    customQuantities: Any = None
    objective: Any = None
    timelineText: Any = None
    validUntil: Any = None
    clientFeedback: str | None = None
    internalNotes: str | None = None


class AdminRequestChangesPayload(BaseModel):
    clientFeedback: str
    internalNotes: str | None = None


class AdminApprovePayload(BaseModel):
    clientName: Any = None
    serviceId: Any = None
    budgetInr: Any = None
    pricingMode: Any = None
    customQuantities: Any = None
    objective: Any = None
    timelineText: Any = None
    validUntil: Any = None
    clientFeedback: str | None = None
    internalNotes: str | None = None


class RateItemPayload(BaseModel):
    key: str
    label: str
    unitSingular: str
    unitPlural: str
    unitPriceInr: int


class TierPayload(BaseModel):
    key: str
    name: str
    summary: str
    quantities: dict[str, int]


class AdminServiceUpsertPayload(BaseModel):
    id: str | None = None
    name: str
    durationLabel: str
    demoRatesNote: str = ""
    defaultObjective: str
    deliverables: list[str]
    defaultTimelineText: str
    standardTierId: str = "standard"
    isDemo: bool = False
    isActive: bool = True
    rateItems: list[RateItemPayload]
    tiers: list[TierPayload]


class AdminInviteCreatePayload(BaseModel):
    email: str
    role: str = "client"
    fullName: str
    businessName: str | None = None


async def _load_proposal_with_owner(
    session: AsyncSession, proposal_id: uuid.UUID
) -> tuple[Proposal, User | None]:
    proposal = await session.scalar(select(Proposal).where(Proposal.id == proposal_id))
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found.",
        )
    owner = await session.scalar(select(User).where(User.id == proposal.client_user_id))
    return proposal, owner


def _allow_demo_in_env(settings: Settings) -> bool:
    return not settings.is_production


@router.get("/proposals")
async def list_admin_proposals(
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
    session: AsyncSession = Depends(get_async_session),
) -> list[dict[str, Any]]:
    stmt = select(Proposal, User).join(
        User, User.id == Proposal.client_user_id, isouter=True
    ).order_by(Proposal.updated_at.desc())

    if status_filter and status_filter != "all":
        stmt = stmt.where(Proposal.status == status_filter)

    rows = (await session.execute(stmt)).all()
    query_text = (q or "").strip().lower()
    results: list[dict[str, Any]] = []

    for proposal, owner in rows:
        if query_text:
            haystack = " ".join(
                filter(
                    None,
                    [
                        proposal.client_name,
                        proposal.service_id,
                        owner.email if owner else "",
                        owner.full_name if owner else "",
                        owner.business_name if owner else "",
                    ],
                )
            ).lower()
            if query_text not in haystack:
                continue
        results.append(serialize_admin_proposal(proposal, owner))
    return results


@router.get("/proposals/{proposal_id}")
async def get_admin_proposal_detail(
    proposal_id: uuid.UUID,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    proposal, owner = await _load_proposal_with_owner(session, proposal_id)
    return serialize_admin_proposal(proposal, owner)


@router.patch("/proposals/{proposal_id}")
async def admin_update_proposal(
    proposal_id: uuid.UUID,
    payload: AdminProposalEditRequest,
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    proposal, owner = await _load_proposal_with_owner(session, proposal_id)
    if proposal.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved proposals have an immutable snapshot and cannot be edited.",
        )

    service_id = payload.serviceId if payload.serviceId is not None else proposal.service_id
    found = await get_catalogue_service(
        session,
        str(service_id),
        require_active=False,
        allow_demo=_allow_demo_in_env(settings),
    )
    service_def = found[1] if found else None

    quote = build_proposal_quote_for_service(
        service_def,
        client_name=payload.clientName if payload.clientName is not None else proposal.client_name,
        budget_inr=(
            payload.budgetInr
            if payload.budgetInr is not None
            else paise_to_inr_number(proposal.budget_paise)
        ),
        pricing_mode=payload.pricingMode if payload.pricingMode is not None else proposal.pricing_mode,
        custom_quantities=(
            payload.customQuantities
            if "customQuantities" in payload.model_fields_set
            else proposal.custom_quantities
        ),
        objective=payload.objective if payload.objective is not None else proposal.objective,
        timeline_text=(
            payload.timelineText
            if payload.timelineText is not None
            else format_timeline_text(proposal.timeline)
        ),
        valid_until=(
            payload.validUntil
            if payload.validUntil is not None
            else proposal.valid_until.isoformat()
        ),
    )

    proposal.client_name = quote.client_name
    proposal.service_id = quote.service.id
    proposal.pricing_mode = quote.pricing_mode
    proposal.budget_paise = quote.budget_paise
    proposal.objective = quote.objective
    proposal.timeline = [{"when": s.when, "what": s.what} for s in quote.timeline]
    proposal.valid_until = quote.valid_until
    proposal.custom_quantities = (
        {item.id: item.quantity for item in quote.line_items}
        if quote.is_customized
        else None
    )
    proposal.estimate_snapshot = quote.to_preview_dict()
    if payload.clientFeedback is not None:
        proposal.client_feedback = payload.clientFeedback.strip() or None
    if payload.internalNotes is not None:
        proposal.internal_notes = payload.internalNotes.strip() or None

    await session.commit()
    await session.refresh(proposal)
    return serialize_admin_proposal(proposal, owner)


@router.post("/proposals/{proposal_id}/request-changes")
async def admin_request_changes(
    proposal_id: uuid.UUID,
    payload: AdminRequestChangesPayload,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    proposal, owner = await _load_proposal_with_owner(session, proposal_id)
    if proposal.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved proposals cannot be returned for changes.",
        )

    feedback = payload.clientFeedback.strip()
    if not feedback:
        raise ProposalValidationError(
            {"clientFeedback": "Enter clear feedback explaining the requested changes."}
        )

    proposal.status = "changes_requested"
    proposal.client_feedback = feedback
    if payload.internalNotes is not None:
        proposal.internal_notes = payload.internalNotes.strip() or None
    proposal.reviewed_at = datetime.now(timezone.utc)

    await session.commit()
    await session.refresh(proposal)
    return serialize_admin_proposal(proposal, owner)


@router.post("/proposals/{proposal_id}/approve")
async def admin_approve_proposal(
    proposal_id: uuid.UUID,
    payload: AdminApprovePayload,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    proposal, owner = await _load_proposal_with_owner(session, proposal_id)
    if proposal.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This proposal has already been approved and locked.",
        )

    service_id = payload.serviceId if payload.serviceId is not None else proposal.service_id
    found = await get_catalogue_service(
        session,
        str(service_id),
        require_active=False,
        allow_demo=_allow_demo_in_env(settings),
    )
    service_def = found[1] if found else None

    quote = build_proposal_quote_for_service(
        service_def,
        client_name=payload.clientName if payload.clientName is not None else proposal.client_name,
        budget_inr=(
            payload.budgetInr
            if payload.budgetInr is not None
            else paise_to_inr_number(proposal.budget_paise)
        ),
        pricing_mode=payload.pricingMode if payload.pricingMode is not None else proposal.pricing_mode,
        custom_quantities=(
            payload.customQuantities
            if "customQuantities" in payload.model_fields_set
            else proposal.custom_quantities
        ),
        objective=payload.objective if payload.objective is not None else proposal.objective,
        timeline_text=(
            payload.timelineText
            if payload.timelineText is not None
            else format_timeline_text(proposal.timeline)
        ),
        valid_until=(
            payload.validUntil
            if payload.validUntil is not None
            else proposal.valid_until.isoformat()
        ),
    )
    if not quote.has_eligible_package:
        raise ProposalValidationError(
            {
                "budgetInr": (
                    f"Cannot approve without an eligible package (minimum is "
                    f"{format_paise_inr(quote.minimum_package_paise)})."
                )
            }
        )

    now = datetime.now(timezone.utc)
    snapshot = quote.to_approved_snapshot(
        approved_by_name=admin_user.full_name,
        approved_at=now,
    )

    proposal.client_name = quote.client_name
    proposal.service_id = quote.service.id
    proposal.pricing_mode = quote.pricing_mode
    proposal.budget_paise = quote.budget_paise
    proposal.objective = quote.objective
    proposal.timeline = [{"when": s.when, "what": s.what} for s in quote.timeline]
    proposal.valid_until = quote.valid_until
    proposal.custom_quantities = (
        {item.id: item.quantity for item in quote.line_items}
        if quote.is_customized
        else None
    )
    proposal.estimate_snapshot = quote.to_preview_dict()
    proposal.approved_snapshot = snapshot
    proposal.status = "approved"
    proposal.reviewed_at = now
    proposal.approved_at = now
    proposal.approved_by_id = admin_user.id
    proposal.approved_by_name = admin_user.full_name
    if payload.clientFeedback is not None:
        proposal.client_feedback = payload.clientFeedback.strip() or None
    if payload.internalNotes is not None:
        proposal.internal_notes = payload.internalNotes.strip() or None

    await session.commit()
    await session.refresh(proposal)
    return serialize_admin_proposal(proposal, owner)


@router.get("/catalogue")
async def admin_list_catalogue(
    session: AsyncSession = Depends(get_async_session),
) -> list[dict[str, Any]]:
    items = await list_catalogue_services(
        session,
        include_inactive=True,
        allow_demo=True,
    )
    default_valid = default_valid_until_date().isoformat()
    return [
        serialize_service_summary(row, service_def, default_valid)
        for row, service_def in items
    ]


def _validate_service_payload(
    service_id: str,
    payload: AdminServiceUpsertPayload,
    settings: Settings,
) -> tuple[list[dict[str, str]], list[str]]:
    if not _SLUG_RE.match(service_id):
        raise ProposalValidationError(
            {"id": "Service ID must be lowercase letters, numbers, and hyphens (3-80 chars)."}
        )
    if settings.is_production and payload.isDemo and payload.isActive:
        raise ProposalValidationError(
            {"isDemo": "Fictional demo services cannot be activated in production."}
        )
    if not payload.name.strip() or not payload.durationLabel.strip():
        raise ProposalValidationError({"name": "Service name and duration are required."})
    if not payload.defaultObjective.strip():
        raise ProposalValidationError({"defaultObjective": "Default objective is required."})
    if not payload.rateItems:
        raise ProposalValidationError({"rateItems": "Define at least one deliverable rate item."})
    if not payload.tiers:
        raise ProposalValidationError({"tiers": "Define at least one package tier."})

    rate_keys = {item.key.strip() for item in payload.rateItems}
    if any(not k for k in rate_keys) or len(rate_keys) != len(payload.rateItems):
        raise ProposalValidationError({"rateItems": "Rate item keys must be unique and non-empty."})
    for item in payload.rateItems:
        if item.unitPriceInr <= 0:
            raise ProposalValidationError(
                {"rateItems": f"Unit price for {item.label} must be greater than ₹0."}
            )

    tier_keys = {tier.key.strip() for tier in payload.tiers}
    if payload.standardTierId not in tier_keys:
        raise ProposalValidationError(
            {"standardTierId": "Standard tier ID must match one of the configured tiers."}
        )
    for tier in payload.tiers:
        for qty_key, qty_val in tier.quantities.items():
            if qty_key not in rate_keys:
                raise ProposalValidationError(
                    {"tiers": f"Tier '{tier.name}' references unknown item '{qty_key}'."}
                )
            if qty_val < 0:
                raise ProposalValidationError(
                    {"tiers": f"Tier '{tier.name}' cannot have negative quantities."}
                )

    timeline_steps: list[dict[str, str]] = []
    for idx, raw_line in enumerate(payload.defaultTimelineText.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if ":" in line:
            when_part, what_part = line.split(":", 1)
            if when_part.strip() and what_part.strip():
                timeline_steps.append(
                    {"when": when_part.strip()[:40], "what": what_part.strip()}
                )
                continue
        timeline_steps.append({"when": f"Step {idx}", "what": line})

    if not timeline_steps:
        raise ProposalValidationError(
            {"defaultTimelineText": "Provide at least one default timeline step."}
        )

    deliverables = [d.strip() for d in payload.deliverables if d.strip()]
    if not deliverables:
        raise ProposalValidationError({"deliverables": "Provide at least one deliverable bullet."})

    return timeline_steps, deliverables


@router.post("/catalogue/services", status_code=status.HTTP_201_CREATED)
async def admin_create_service(
    payload: AdminServiceUpsertPayload,
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    service_id = (payload.id or "").strip().lower()
    timeline_steps, deliverables = _validate_service_payload(service_id, payload, settings)

    existing = await session.scalar(
        select(CatalogueService).where(CatalogueService.id == service_id)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Service '{service_id}' already exists.",
        )

    row = CatalogueService(
        id=service_id,
        name=payload.name.strip(),
        duration_label=payload.durationLabel.strip(),
        demo_rates_note=payload.demoRatesNote.strip(),
        default_objective=payload.defaultObjective.strip(),
        deliverables=deliverables,
        default_timeline=timeline_steps,
        standard_tier_id=payload.standardTierId.strip(),
        is_demo=bool(payload.isDemo),
        is_active=bool(payload.isActive),
    )
    session.add(row)
    for idx, item in enumerate(payload.rateItems):
        session.add(
            CatalogueRateItem(
                service_id=service_id,
                item_key=item.key.strip(),
                label=item.label.strip(),
                unit_singular=item.unitSingular.strip(),
                unit_plural=item.unitPlural.strip(),
                unit_price_paise=int(item.unitPriceInr) * 100,
                sort_order=idx,
            )
        )
    for idx, tier in enumerate(payload.tiers):
        session.add(
            CatalogueTier(
                service_id=service_id,
                tier_key=tier.key.strip(),
                name=tier.name.strip(),
                summary=tier.summary.strip(),
                quantities={k: int(v) for k, v in tier.quantities.items()},
                sort_order=idx,
            )
        )

    await session.commit()
    found = await get_catalogue_service(
        session, service_id, require_active=False, allow_demo=True
    )
    assert found is not None
    return serialize_service_summary(
        found[0], found[1], default_valid_until_date().isoformat()
    )


@router.put("/catalogue/services/{service_id}")
async def admin_update_service(
    service_id: str,
    payload: AdminServiceUpsertPayload,
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    timeline_steps, deliverables = _validate_service_payload(service_id, payload, settings)
    found = await get_catalogue_service(
        session, service_id, require_active=False, allow_demo=True
    )
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )
    row, _ = found

    row.name = payload.name.strip()
    row.duration_label = payload.durationLabel.strip()
    row.demo_rates_note = payload.demoRatesNote.strip()
    row.default_objective = payload.defaultObjective.strip()
    row.deliverables = deliverables
    row.default_timeline = timeline_steps
    row.standard_tier_id = payload.standardTierId.strip()
    row.is_demo = bool(payload.isDemo)
    row.is_active = bool(payload.isActive)

    # Replace child rate items & tiers cleanly (existing approved proposal snapshots remain frozen).
    row.rate_items.clear()
    row.tiers.clear()
    await session.flush()

    for idx, item in enumerate(payload.rateItems):
        row.rate_items.append(
            CatalogueRateItem(
                service_id=service_id,
                item_key=item.key.strip(),
                label=item.label.strip(),
                unit_singular=item.unitSingular.strip(),
                unit_plural=item.unitPlural.strip(),
                unit_price_paise=int(item.unitPriceInr) * 100,
                sort_order=idx,
            )
        )
    for idx, tier in enumerate(payload.tiers):
        row.tiers.append(
            CatalogueTier(
                service_id=service_id,
                tier_key=tier.key.strip(),
                name=tier.name.strip(),
                summary=tier.summary.strip(),
                quantities={k: int(v) for k, v in tier.quantities.items()},
                sort_order=idx,
            )
        )

    await session.commit()
    refreshed = await get_catalogue_service(
        session, service_id, require_active=False, allow_demo=True
    )
    assert refreshed is not None
    return serialize_service_summary(
        refreshed[0], refreshed[1], default_valid_until_date().isoformat()
    )


@router.get("/invites")
async def admin_list_invites(
    session: AsyncSession = Depends(get_async_session),
) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(select(Invite).order_by(Invite.created_at.desc()))
    ).all()
    return [serialize_invite(row) for row in rows]


@router.post("/invites", status_code=status.HTTP_201_CREATED)
async def admin_create_invite(
    payload: AdminInviteCreatePayload,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        invite, raw_token = await create_user_invite(
            session,
            email=payload.email,
            role=payload.role,
            full_name=payload.fullName,
            business_name=payload.businessName,
            invited_by_id=admin_user.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    data = serialize_invite(invite)
    data["invitePath"] = f"/accept-invite?token={raw_token}"
    data["inviteUrl"] = f"{settings.public_base_url}/accept-invite?token={raw_token}"
    return data
