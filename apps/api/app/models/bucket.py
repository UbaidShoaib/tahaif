"""Custom buckets: a buyer-built hamper or bouquet (ADR 0014, slot layouts ADR 0016)."""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.catalog import Product


class BuilderKind(enum.StrEnum):
    HAMPER = "hamper"
    BOUQUET = "bouquet"
    DEAL = "deal"  # several gifts arranged on a shop counter (ADR 0016)


class ComponentRole(enum.StrEnum):
    ITEM = "item"
    STEM = "stem"
    WRAP = "wrap"
    RIBBON = "ribbon"
    FILLER = "filler"
    # What a deal is made of: each kind has its own place on the counter.
    FLOWERS = "flowers"
    CAKE = "cake"
    BALLOONS = "balloons"
    TOY = "toy"
    TREAT = "treat"


class BucketStatus(enum.StrEnum):
    DRAFT = "draft"
    IN_CART = "in_cart"
    ORDERED = "ordered"


class PieceSize(enum.StrEnum):
    """How much room an item takes, and how much a slot offers."""

    SMALL = "s"
    MEDIUM = "m"
    LARGE = "l"


SIZE_RANK: dict[str, int] = {PieceSize.SMALL: 1, PieceSize.MEDIUM: 2, PieceSize.LARGE: 3}


class CutoutStatus(enum.StrEnum):
    NONE = "none"
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class CutoutSource(enum.StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


class BuilderComponent(UUIDPrimaryKeyMixin, Base):
    """A product that may be dropped into a builder base, and how many of it."""

    __tablename__ = "builder_components"
    __table_args__ = (UniqueConstraint("builder_product_id", "component_product_id"),)

    builder_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), default=ComponentRole.ITEM, nullable=False)
    max_qty: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    size: Mapped[str] = mapped_column(String(1), default=PieceSize.MEDIUM, nullable=False)
    # The item with its background removed, drawn inside the container (ADR 0016).
    cutout_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    cutout_source: Mapped[str | None] = mapped_column(String(10), nullable=True)
    cutout_status: Mapped[str] = mapped_column(String(10), default=CutoutStatus.NONE, nullable=False)

    component: Mapped["Product"] = relationship(foreign_keys=[component_product_id])


class BuilderSlot(UUIDPrimaryKeyMixin, Base):
    """One place inside a builder's container that holds one item (ADR 0016).

    ``x``/``y`` are fractions of the canvas: the point the item stands on. A slot
    takes items of its own size or smaller. ``preset_component_id`` puts an item
    there when a bucket is started; ``preset_locked`` makes it part of the deal
    (included in the base price, and the buyer can't take it out).
    """

    __tablename__ = "builder_slots"

    builder_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(60), nullable=False)
    x: Mapped[float] = mapped_column(Float, nullable=False)
    y: Mapped[float] = mapped_column(Float, nullable=False)
    size: Mapped[str] = mapped_column(String(1), default=PieceSize.MEDIUM, nullable=False)
    z: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rotation: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    # Roles this slot takes; null = any.
    accepts_roles: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    preset_component_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    preset_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CustomBucket(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One bucket being built. Anyone holding the share token can edit it live.

    ``state`` is the list of placed pieces:
    ``[{"key", "component_id", "qty", "x", "y", "rotation", "z", "slot_id", "locked"}]``.
    ``slot_id`` is set when the builder has slots; ``locked`` marks an included item.
    ``version`` goes up by one on every accepted edit, so stale edits are refused.
    """

    __tablename__ = "custom_buckets"

    builder_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # sha256 of the share token; the token itself is only ever in the link.
    share_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    state: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=BucketStatus.DRAFT, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    builder_product: Mapped["Product"] = relationship()
