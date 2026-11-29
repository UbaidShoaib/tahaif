"""builder slots, item sizes, cutouts and container artwork

Revision ID: 0024
Revises: 0023
Create Date: 2026-11-30

A builder can now define slots: places inside its container that each hold one
item of a given size, optionally pre-filled (a deal). Items get a size and a
background-free cutout image; the base gets back and front artwork (ADR 0016).
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("builder_art_back_url", sa.String(1024), nullable=True))
    op.add_column("products", sa.Column("builder_art_front_url", sa.String(1024), nullable=True))
    op.add_column("builder_components", sa.Column("size", sa.String(1), nullable=False, server_default="m"))
    op.add_column("builder_components", sa.Column("cutout_url", sa.String(1024), nullable=True))
    op.add_column("builder_components", sa.Column("cutout_source", sa.String(10), nullable=True))
    op.add_column(
        "builder_components", sa.Column("cutout_status", sa.String(10), nullable=False, server_default="none")
    )
    op.create_table(
        "builder_slots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "builder_product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("label", sa.String(60), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("size", sa.String(1), nullable=False, server_default="m"),
        sa.Column("z", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rotation", sa.Float(), nullable=False, server_default="0"),
        sa.Column("accepts_roles", postgresql.JSONB(), nullable=True),
        sa.Column(
            "preset_component_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("preset_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_table("builder_slots")
    op.drop_column("builder_components", "cutout_status")
    op.drop_column("builder_components", "cutout_source")
    op.drop_column("builder_components", "cutout_url")
    op.drop_column("builder_components", "size")
    op.drop_column("products", "builder_art_front_url")
    op.drop_column("products", "builder_art_back_url")
