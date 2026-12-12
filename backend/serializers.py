"""Explicit API response serializers keeping client views free of internal notes."""

from __future__ import annotations

from typing import Any

from .catalogue import ServiceDefinition
from .models import CatalogueService, Invite, Proposal, User
from .quotes import (
    format_date_display,
    format_paise_inr,
    format_timeline_text,
    paise_to_inr_number,
)


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "fullName": user.full_name,
        "businessName": user.business_name,
    }


def serialize_service_summary(
    row: CatalogueService,
    service_def: ServiceDefinition,
    default_valid_until: str,
) -> dict[str, Any]:
    return {
        "id": service_def.id,
        "name": service_def.name,
        "durationLabel": service_def.duration_label,
        "demoRatesNote": service_def.demo_rates_note,
        "isDemo": bool(row.is_demo),
        "isActive": bool(row.is_active),
        "defaultObjective": service_def.objective,
        "defaultTimelineText": format_timeline_text(service_def.timeline),
        "defaultValidUntil": default_valid_until,
        "deliverables": list(service_def.deliverables),
        "standardTierId": service_def.standard_tier_id,
        "rateItems": [
            {
                "key": item.item_key,
                "label": item.label,
                "unitSingular": item.unit_singular,
                "unitPlural": item.unit_plural,
                "unitPricePaise": item.unit_price_paise,
                "unitPriceInr": paise_to_inr_number(item.unit_price_paise),
                "unitPriceFormatted": format_paise_inr(item.unit_price_paise),
            }
            for item in sorted(row.rate_items, key=lambda r: r.sort_order)
        ],
        "tiers": [
            {
                "key": tier.tier_key,
                "name": tier.name,
                "summary": tier.summary,
                "quantities": dict(tier.quantities or {}),
            }
            for tier in sorted(row.tiers, key=lambda t: t.sort_order)
        ],
    }


def serialize_client_proposal(proposal: Proposal) -> dict[str, Any]:
    """Client-safe proposal payload. NEVER exposes internal_notes."""
    quote_view = (
        proposal.approved_snapshot
        if proposal.status == "approved" and proposal.approved_snapshot
        else proposal.estimate_snapshot
    )
    return {
        "id": str(proposal.id),
        "status": proposal.status,
        "clientName": proposal.client_name,
        "serviceId": proposal.service_id,
        "pricingMode": proposal.pricing_mode,
        "budgetPaise": proposal.budget_paise,
        "budgetInr": paise_to_inr_number(proposal.budget_paise),
        "budgetFormatted": format_paise_inr(proposal.budget_paise),
        "objective": proposal.objective,
        "timeline": proposal.timeline,
        "timelineText": format_timeline_text(proposal.timeline),
        "validUntil": proposal.valid_until.isoformat(),
        "validUntilFormatted": format_date_display(proposal.valid_until),
        "customQuantities": proposal.custom_quantities,
        "quote": quote_view,
        "canDownloadPdf": (
            proposal.status == "approved" and proposal.approved_snapshot is not None
        ),
        "clientFeedback": proposal.client_feedback,
        "submittedAt": proposal.submitted_at.isoformat() if proposal.submitted_at else None,
        "reviewedAt": proposal.reviewed_at.isoformat() if proposal.reviewed_at else None,
        "approvedAt": proposal.approved_at.isoformat() if proposal.approved_at else None,
        "approvedByName": proposal.approved_by_name,
        "createdAt": proposal.created_at.isoformat(),
        "updatedAt": proposal.updated_at.isoformat(),
    }


def serialize_admin_proposal(
    proposal: Proposal,
    client_user: User | None = None,
) -> dict[str, Any]:
    payload = serialize_client_proposal(proposal)
    payload["clientUserId"] = str(proposal.client_user_id)
    payload["clientEmail"] = client_user.email if client_user else None
    payload["clientFullName"] = client_user.full_name if client_user else None
    payload["clientBusinessName"] = client_user.business_name if client_user else None
    payload["internalNotes"] = proposal.internal_notes
    payload["estimateSnapshot"] = proposal.estimate_snapshot
    payload["approvedSnapshot"] = proposal.approved_snapshot
    return payload


def serialize_invite(invite: Invite) -> dict[str, Any]:
    return {
        "id": str(invite.id),
        "email": invite.email,
        "role": invite.role,
        "fullName": invite.full_name,
        "businessName": invite.business_name,
        "expiresAt": invite.expires_at.isoformat(),
        "acceptedAt": invite.accepted_at.isoformat() if invite.accepted_at else None,
        "createdAt": invite.created_at.isoformat(),
    }

