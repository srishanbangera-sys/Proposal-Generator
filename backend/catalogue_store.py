"""Database-backed service & rate catalogue operations."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .catalogue import (
    DEMO_SERVICES,
    PackageTier,
    RateItem,
    ServiceDefinition,
    TimelineStep,
)
from .models import CatalogueRateItem, CatalogueService, CatalogueTier


def orm_to_service_definition(row: CatalogueService) -> ServiceDefinition:
    rate_map = {item.item_key: item for item in row.rate_items}
    tiers: list[PackageTier] = []

    for tier_row in sorted(row.tiers, key=lambda t: t.sort_order):
        tier_items: list[RateItem] = []
        for rate_row in sorted(row.rate_items, key=lambda r: r.sort_order):
            qty = int((tier_row.quantities or {}).get(rate_row.item_key, 0))
            tier_items.append(
                RateItem(
                    id=rate_row.item_key,
                    label=rate_row.label,
                    unit_singular=rate_row.unit_singular,
                    unit_plural=rate_row.unit_plural,
                    quantity=qty,
                    unit_paise=int(rate_row.unit_price_paise),
                )
            )
        # Ensure any extra keys in quantities still resolve cleanly if present.
        for key, qty in (tier_row.quantities or {}).items():
            if key not in rate_map:
                continue
        tiers.append(
            PackageTier(
                id=tier_row.tier_key,
                name=tier_row.name,
                summary=tier_row.summary,
                line_items=tuple(tier_items),
            )
        )

    timeline_steps = tuple(
        TimelineStep(when=str(step["when"]), what=str(step["what"]))
        for step in (row.default_timeline or [])
    )

    return ServiceDefinition(
        id=row.id,
        name=row.name,
        duration_label=row.duration_label,
        demo_rates_note=row.demo_rates_note,
        objective=row.default_objective,
        deliverables=tuple(str(d) for d in (row.deliverables or [])),
        timeline=timeline_steps,
        standard_tier_id=row.standard_tier_id,
        tiers=tuple(tiers),
        is_demo=bool(row.is_demo),
    )


async def list_catalogue_services(
    session: AsyncSession,
    *,
    include_inactive: bool = False,
    allow_demo: bool = True,
) -> list[tuple[CatalogueService, ServiceDefinition]]:
    stmt = (
        select(CatalogueService)
        .options(
            selectinload(CatalogueService.rate_items),
            selectinload(CatalogueService.tiers),
        )
        .order_by(CatalogueService.sort_order, CatalogueService.name)
    )
    if not include_inactive:
        stmt = stmt.where(CatalogueService.is_active.is_(True))
    if not allow_demo:
        stmt = stmt.where(CatalogueService.is_demo.is_(False))

    rows = (await session.scalars(stmt)).all()
    return [(row, orm_to_service_definition(row)) for row in rows]


async def get_catalogue_service(
    session: AsyncSession,
    service_id: str,
    *,
    require_active: bool = True,
    allow_demo: bool = True,
) -> tuple[CatalogueService, ServiceDefinition] | None:
    stmt = (
        select(CatalogueService)
        .where(CatalogueService.id == service_id)
        .options(
            selectinload(CatalogueService.rate_items),
            selectinload(CatalogueService.tiers),
        )
    )
    row = await session.scalar(stmt)
    if row is None:
        return None
    if require_active and not row.is_active:
        return None
    if not allow_demo and row.is_demo:
        return None
    return row, orm_to_service_definition(row)


async def seed_demo_catalogue(session: AsyncSession) -> list[str]:
    """Insert or skip demo services; caller enforces non-production environment."""
    seeded: list[str] = []
    for idx, service in enumerate(DEMO_SERVICES.values()):
        existing = await session.scalar(
            select(CatalogueService).where(CatalogueService.id == service.id)
        )
        if existing is not None:
            continue

        row = CatalogueService(
            id=service.id,
            name=service.name,
            duration_label=service.duration_label,
            demo_rates_note=service.demo_rates_note,
            default_objective=service.objective,
            deliverables=list(service.deliverables),
            default_timeline=[{"when": s.when, "what": s.what} for s in service.timeline],
            standard_tier_id=service.standard_tier_id,
            is_demo=True,
            is_active=True,
            sort_order=idx,
        )
        session.add(row)

        standard_tier = next(t for t in service.tiers if t.id == service.standard_tier_id)
        for r_idx, item in enumerate(standard_tier.line_items):
            session.add(
                CatalogueRateItem(
                    service_id=service.id,
                    item_key=item.id,
                    label=item.label,
                    unit_singular=item.unit_singular,
                    unit_plural=item.unit_plural,
                    unit_price_paise=item.unit_paise,
                    sort_order=r_idx,
                )
            )

        for t_idx, tier in enumerate(service.tiers):
            session.add(
                CatalogueTier(
                    service_id=service.id,
                    tier_key=tier.id,
                    name=tier.name,
                    summary=tier.summary,
                    quantities={item.id: item.quantity for item in tier.line_items},
                    sort_order=t_idx,
                )
            )
        seeded.append(service.id)

    await session.commit()
    return seeded

