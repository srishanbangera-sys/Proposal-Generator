"""Initial Auraa Proposal Portal schema (users, sessions, invites, catalogue, proposals).

Revision ID: 0001_initial_portal_schema
Revises:
Create Date: 2026-12-12 11:50:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_portal_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=1024), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="client"),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("business_name", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "accesstoken",
        sa.Column("token", sa.String(length=43), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_index("ix_accesstoken_created_at", "accesstoken", ["created_at"], unique=False)

    op.create_table(
        "invites",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("business_name", sa.String(length=200), nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "invited_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_invites_email", "invites", ["email"], unique=False)

    op.create_table(
        "catalogue_services",
        sa.Column("id", sa.String(length=80), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("duration_label", sa.String(length=60), nullable=False),
        sa.Column("demo_rates_note", sa.String(length=240), nullable=False),
        sa.Column("default_objective", sa.Text(), nullable=False),
        sa.Column("deliverables", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("default_timeline", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "standard_tier_id",
            sa.String(length=40),
            nullable=False,
            server_default="standard",
        ),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "catalogue_rate_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "service_id",
            sa.String(length=80),
            sa.ForeignKey("catalogue_services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_key", sa.String(length=60), nullable=False),
        sa.Column("label", sa.String(length=140), nullable=False),
        sa.Column("unit_singular", sa.String(length=60), nullable=False),
        sa.Column("unit_plural", sa.String(length=60), nullable=False),
        sa.Column("unit_price_paise", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("service_id", "item_key", name="uq_rate_item_service_key"),
    )

    op.create_table(
        "catalogue_tiers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "service_id",
            sa.String(length=80),
            sa.ForeignKey("catalogue_services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tier_key", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("quantities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("service_id", "tier_key", name="uq_tier_service_key"),
    )

    op.create_table(
        "proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "client_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("client_name", sa.String(length=200), nullable=False),
        sa.Column(
            "service_id",
            sa.String(length=80),
            sa.ForeignKey("catalogue_services.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "pricing_mode",
            sa.String(length=30),
            nullable=False,
            server_default="standard",
        ),
        sa.Column("budget_paise", sa.BigInteger(), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("timeline", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.Column("custom_quantities", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("estimate_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("client_feedback", sa.Text(), nullable=True),
        sa.Column("internal_notes", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "approved_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("approved_by_name", sa.String(length=120), nullable=True),
        sa.Column("approved_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_proposals_client_user_id", "proposals", ["client_user_id"], unique=False)
    op.create_index("ix_proposals_status", "proposals", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_proposals_status", table_name="proposals")
    op.drop_index("ix_proposals_client_user_id", table_name="proposals")
    op.drop_table("proposals")
    op.drop_table("catalogue_tiers")
    op.drop_table("catalogue_rate_items")
    op.drop_table("catalogue_services")
    op.drop_index("ix_invites_email", table_name="invites")
    op.drop_table("invites")
    op.drop_index("ix_accesstoken_created_at", table_name="accesstoken")
    op.drop_table("accesstoken")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

