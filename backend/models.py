"""SQLAlchemy ORM models for users, sessions, invites, catalogue, and proposals."""

from __future__ import annotations

from datetime import date, datetime
import uuid

from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyBaseAccessTokenTable
from fastapi_users_db_sqlalchemy.generics import GUID, TIMESTAMPAware, now_utc
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class User(SQLAlchemyBaseUserTableUUID, Base):
    __tablename__ = "users"

    role: Mapped[str] = mapped_column(String(20), nullable=False, default="client")
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    business_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMPAware(timezone=True),
        nullable=False,
        default=now_utc,
        server_default=func.now(),
    )

    proposals: Mapped[list["Proposal"]] = relationship(
        back_populates="client_user",
        foreign_keys="Proposal.client_user_id",
    )


class AccessToken(SQLAlchemyBaseAccessTokenTable[uuid.UUID], Base):
    __tablename__ = "accesstoken"

    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )


class Invite(Base):
    __tablename__ = "invites"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID, primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    business_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    invited_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        TIMESTAMPAware(timezone=True), nullable=False
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMPAware(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMPAware(timezone=True),
        nullable=False,
        default=now_utc,
        server_default=func.now(),
    )


class CatalogueService(Base):
    __tablename__ = "catalogue_services"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    duration_label: Mapped[str] = mapped_column(String(60), nullable=False)
    demo_rates_note: Mapped[str] = mapped_column(String(240), nullable=False)
    default_objective: Mapped[str] = mapped_column(Text, nullable=False)
    deliverables: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False)
    default_timeline: Mapped[list[dict[str, str]]] = mapped_column(
        JSON_VARIANT, nullable=False
    )
    standard_tier_id: Mapped[str] = mapped_column(
        String(40), nullable=False, default="standard"
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMPAware(timezone=True),
        nullable=False,
        default=now_utc,
        server_default=func.now(),
        onupdate=now_utc,
    )

    rate_items: Mapped[list["CatalogueRateItem"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
        order_by="CatalogueRateItem.sort_order",
    )
    tiers: Mapped[list["CatalogueTier"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
        order_by="CatalogueTier.sort_order",
    )


class CatalogueRateItem(Base):
    __tablename__ = "catalogue_rate_items"
    __table_args__ = (
        UniqueConstraint("service_id", "item_key", name="uq_rate_item_service_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        GUID, primary_key=True, default=uuid.uuid4
    )
    service_id: Mapped[str] = mapped_column(
        String(80),
        ForeignKey("catalogue_services.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_key: Mapped[str] = mapped_column(String(60), nullable=False)
    label: Mapped[str] = mapped_column(String(140), nullable=False)
    unit_singular: Mapped[str] = mapped_column(String(60), nullable=False)
    unit_plural: Mapped[str] = mapped_column(String(60), nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    service: Mapped["CatalogueService"] = relationship(back_populates="rate_items")


class CatalogueTier(Base):
    __tablename__ = "catalogue_tiers"
    __table_args__ = (
        UniqueConstraint("service_id", "tier_key", name="uq_tier_service_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        GUID, primary_key=True, default=uuid.uuid4
    )
    service_id: Mapped[str] = mapped_column(
        String(80),
        ForeignKey("catalogue_services.id", ondelete="CASCADE"),
        nullable=False,
    )
    tier_key: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    quantities: Mapped[dict[str, int]] = mapped_column(JSON_VARIANT, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    service: Mapped["CatalogueService"] = relationship(back_populates="tiers")


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID, primary_key=True, default=uuid.uuid4
    )
    client_user_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="draft", index=True
    )
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    service_id: Mapped[str] = mapped_column(
        String(80),
        ForeignKey("catalogue_services.id", ondelete="RESTRICT"),
        nullable=False,
    )
    pricing_mode: Mapped[str] = mapped_column(
        String(30), nullable=False, default="standard"
    )
    budget_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    timeline: Mapped[list[dict[str, str]]] = mapped_column(
        JSON_VARIANT, nullable=False
    )
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    custom_quantities: Mapped[dict[str, int] | None] = mapped_column(
        JSON_VARIANT, nullable=True
    )
    estimate_snapshot: Mapped[dict] = mapped_column(JSON_VARIANT, nullable=False)

    client_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    submitted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMPAware(timezone=True), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMPAware(timezone=True), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMPAware(timezone=True), nullable=True
    )
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approved_snapshot: Mapped[dict | None] = mapped_column(
        JSON_VARIANT, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMPAware(timezone=True),
        nullable=False,
        default=now_utc,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMPAware(timezone=True),
        nullable=False,
        default=now_utc,
        server_default=func.now(),
        onupdate=now_utc,
    )

    client_user: Mapped["User"] = relationship(
        back_populates="proposals",
        foreign_keys=[client_user_id],
    )
    approved_by: Mapped["User | None"] = relationship(
        foreign_keys=[approved_by_id],
    )
