"""Authenticated client proposal, live estimate preview, and approved PDF routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import require_active_user
from .catalogue_store import get_catalogue_service, list_catalogue_services
from .config import Settings, get_settings
from .db import get_async_session
from .models import Proposal, User
from .pdf import render_proposal_pdf_from_snapshot
from .quotes import (
    ProposalValidationError,
    build_pdf_filename,
    build_proposal_quote_for_service,
    default_valid_until_date,
    format_paise_inr,
)
from .serializers import serialize_client_proposal, serialize_service_summary

router = APIRouter(prefix="/api", tags=["proposals"])


class ProposalEstimateRequest(BaseModel):
    clientName: Any = None
    serviceId: Any = None
    budgetInr: Any = None
    pricingMode: Any = None
    customQuantities: Any = None
    objective: Any = None
    timelineText: Any = None
    validUntil: Any = None


def _allow_demo_in_env(settings: Settings) -> bool:
    return not settings.is_production


async def _load_owned_or_admin_proposal(
    session: AsyncSession,
    proposal_id: uuid.UUID,
    user: User,
) -> Proposal:
    proposal = await session.scalar(select(Proposal).where(Proposal.id == proposal_id))
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found.",
        )
    if user.role != "admin" and proposal.client_user_id != user.id:
        # Return 404 rather than leaking whether another client's UUID exists.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found.",
        )
    return proposal


@router.get("/services")
async def list_services(
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    _ = user
    allow_demo = _allow_demo_in_env(settings)
    items = await list_catalogue_services(
        session,
        include_inactive=False,
        allow_demo=allow_demo,
    )
    default_valid = default_valid_until_date().isoformat()
    return [
        serialize_service_summary(row, service_def, default_valid)
        for row, service_def in items
    ]


@router.post("/proposals/preview")
async def preview_proposal_estimate(
    payload: ProposalEstimateRequest,
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _ = user
    allow_demo = _allow_demo_in_env(settings)
    service_def = None
    missing_msg = "Choose a service."

    if isinstance(payload.serviceId, str) and payload.serviceId.strip():
        found = await get_catalogue_service(
            session,
            payload.serviceId.strip(),
            require_active=True,
            allow_demo=allow_demo,
        )
        if found is None:
            missing_msg = (
                "Selected service is unavailable. Contact an administrator if rates are not yet configured."
            )
        else:
            _, service_def = found

    quote = build_proposal_quote_for_service(
        service_def,
        client_name=payload.clientName,
        budget_inr=payload.budgetInr,
        pricing_mode=payload.pricingMode,
        custom_quantities=payload.customQuantities,
        objective=payload.objective,
        timeline_text=payload.timelineText,
        valid_until=payload.validUntil,
        missing_service_message=missing_msg,
    )
    return quote.to_preview_dict()


@router.get("/proposals")
async def list_my_proposals(
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(
            select(Proposal)
            .where(Proposal.client_user_id == user.id)
            .order_by(Proposal.updated_at.desc())
        )
    ).all()
    return [serialize_client_proposal(row) for row in rows]


@router.post("/proposals", status_code=status.HTTP_201_CREATED)
async def create_proposal_draft(
    payload: ProposalEstimateRequest,
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    allow_demo = _allow_demo_in_env(settings)
    service_def = None
    missing_msg = "Choose a service."

    if isinstance(payload.serviceId, str) and payload.serviceId.strip():
        found = await get_catalogue_service(
            session,
            payload.serviceId.strip(),
            require_active=True,
            allow_demo=allow_demo,
        )
        if found is None:
            missing_msg = "Selected service is unavailable."
        else:
            _, service_def = found

    quote = build_proposal_quote_for_service(
        service_def,
        client_name=payload.clientName,
        budget_inr=payload.budgetInr,
        pricing_mode=payload.pricingMode,
        custom_quantities=payload.customQuantities,
        objective=payload.objective,
        timeline_text=payload.timelineText,
        valid_until=payload.validUntil,
        missing_service_message=missing_msg,
    )

    estimate = quote.to_preview_dict()
    custom_map = (
        {item.id: item.quantity for item in quote.line_items}
        if quote.is_customized
        else None
    )

    proposal = Proposal(
        client_user_id=user.id,
        status="draft",
        client_name=quote.client_name,
        service_id=quote.service.id,
        pricing_mode=quote.pricing_mode,
        budget_paise=quote.budget_paise,
        objective=quote.objective,
        timeline=[{"when": s.when, "what": s.what} for s in quote.timeline],
        valid_until=quote.valid_until,
        custom_quantities=custom_map,
        estimate_snapshot=estimate,
    )
    session.add(proposal)
    await session.commit()
    await session.refresh(proposal)
    return serialize_client_proposal(proposal)


@router.get("/proposals/{proposal_id}")
async def get_proposal_detail(
    proposal_id: uuid.UUID,
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    proposal = await _load_owned_or_admin_proposal(session, proposal_id, user)
    return serialize_client_proposal(proposal)


@router.patch("/proposals/{proposal_id}")
async def update_client_proposal(
    proposal_id: uuid.UUID,
    payload: ProposalEstimateRequest,
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    proposal = await _load_owned_or_admin_proposal(session, proposal_id, user)
    if proposal.client_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning client can edit this draft via client routes.",
        )
    if proposal.status not in {"draft", "changes_requested"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Proposal is locked while in review or after approval.",
        )

    allow_demo = _allow_demo_in_env(settings)
    service_def = None
    missing_msg = "Choose a service."
    if isinstance(payload.serviceId, str) and payload.serviceId.strip():
        found = await get_catalogue_service(
            session,
            payload.serviceId.strip(),
            require_active=True,
            allow_demo=allow_demo,
        )
        if found is None:
            missing_msg = "Selected service is unavailable."
        else:
            _, service_def = found

    quote = build_proposal_quote_for_service(
        service_def,
        client_name=payload.clientName,
        budget_inr=payload.budgetInr,
        pricing_mode=payload.pricingMode,
        custom_quantities=payload.customQuantities,
        objective=payload.objective,
        timeline_text=payload.timelineText,
        valid_until=payload.validUntil,
        missing_service_message=missing_msg,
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

    await session.commit()
    await session.refresh(proposal)
    return serialize_client_proposal(proposal)


@router.post("/proposals/{proposal_id}/submit")
async def submit_proposal_for_review(
    proposal_id: uuid.UUID,
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    proposal = await _load_owned_or_admin_proposal(session, proposal_id, user)
    if proposal.client_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning client can submit this proposal.",
        )
    if proposal.status not in {"draft", "changes_requested"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only drafts or change-requested proposals can be submitted for review.",
        )

    allow_demo = _allow_demo_in_env(settings)
    found = await get_catalogue_service(
        session,
        proposal.service_id,
        require_active=True,
        allow_demo=allow_demo,
    )
    if found is None:
        raise ProposalValidationError(
            {"serviceId": "Selected service is no longer active."}
        )
    _, service_def = found

    # Re-evaluate against active catalogue before entering review.
    quote = build_proposal_quote_for_service(
        service_def,
        client_name=proposal.client_name,
        budget_inr=proposal.budget_paise / 100,
        pricing_mode=proposal.pricing_mode,
        custom_quantities=proposal.custom_quantities,
        objective=proposal.objective,
        timeline_text="\n".join(
            f"{step['when']}: {step['what']}" for step in proposal.timeline
        ),
        valid_until=proposal.valid_until.isoformat(),
    )
    if not quote.has_eligible_package:
        raise ProposalValidationError(
            {
                "budgetInr": (
                    f"Cannot submit for review: minimum curated package is "
                    f"{quote.minimum_tier.name} at {format_paise_inr(quote.minimum_package_paise)}."
                )
            }
        )

    proposal.estimate_snapshot = quote.to_preview_dict()
    proposal.status = "in_review"
    proposal.submitted_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(proposal)
    return serialize_client_proposal(proposal)


@router.get("/proposals/{proposal_id}/pdf")
async def download_approved_proposal_pdf(
    proposal_id: uuid.UUID,
    user: User = Depends(require_active_user),
    session: AsyncSession = Depends(get_async_session),
) -> Response:
    proposal = await _load_owned_or_admin_proposal(session, proposal_id, user)
    if proposal.status != "approved" or not proposal.approved_snapshot:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Official PDF is available only after an admin approves this proposal.",
        )

    snapshot = proposal.approved_snapshot
    pdf_bytes = render_proposal_pdf_from_snapshot(snapshot)
    filename = build_pdf_filename(
        str(snapshot.get("clientName", proposal.client_name)),
        snapshot.get("selectedTierId"),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )

