import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field

# Positions are fractions of the canvas (0 = left/top, 1 = right/bottom), so every
# screen size shows the same arrangement.
Coord = Annotated[float, Field(ge=0, le=1)]

# How much room an item takes and a slot offers: an item fits a slot of its size or larger.
SizeValue = Literal["s", "m", "l"]


class BuilderComponentRead(BaseModel):
    product_id: uuid.UUID
    name: str
    image: str | None
    role: str
    price_pkr: int
    max_qty: int
    size: str = "m"
    cutout: str | None = Field(default=None, description="The item with its background removed, if there is one")
    shop: str | None = Field(
        default=None, description="The shop that makes it, when that isn't the builder's own", examples=["Layers"]
    )


class BuilderSlotRead(BaseModel):
    """One place in the container. It holds one item of its size or smaller."""

    id: uuid.UUID
    label: str
    x: float
    y: float
    size: str
    z: int
    rotation: float
    accepts_roles: list[str] | None = Field(description="null = any role")


class BuilderRead(BaseModel):
    product_id: uuid.UUID
    slug: str
    name: str
    kind: str
    image: str | None
    base_price_pkr: int
    min_items: int
    max_items: int | None
    components: list[BuilderComponentRead]
    slots: list[BuilderSlotRead] = Field(
        default_factory=list, description="Empty = free placement; otherwise items snap into these places"
    )
    art_back: str | None = Field(default=None, description="Container artwork drawn behind the items")
    art_front: str | None = Field(default=None, description="Container rim drawn over the items")
    shop_name: str | None = Field(default=None, description="The shop making it; shown on the sign of a deal's counter")


class BucketPiece(BaseModel):
    key: str
    component_id: uuid.UUID
    qty: int
    x: float
    y: float
    rotation: float = 0
    z: int = 0
    name: str
    image: str | None
    unit_price_pkr: int = Field(description="0 for an item that is included in the deal")
    slot_id: uuid.UUID | None = Field(default=None, description="null = not in a slot (free placement, or doesn't fit)")
    locked: bool = Field(default=False, description="Included in the deal: can't be moved or removed")
    size: str = "m"
    cutout: str | None = None


class BucketRead(BaseModel):
    id: uuid.UUID
    builder: BuilderRead
    status: str
    version: int
    pieces: list[BucketPiece]
    item_count: int
    components_total_pkr: int
    total_pkr: int
    slots_total: int = Field(default=0, description="Places in the container; 0 = free placement")
    slots_free: int = 0
    share_token: str | None = Field(
        default=None,
        description="Only returned when the bucket is created. It is the edit link's secret; "
        "anyone holding it can edit the bucket.",
    )


class BucketLayoutPiece(BaseModel):
    slot_label: str | None = Field(default=None, examples=["Back left"])
    name: str
    qty: int = 1
    x: float
    y: float
    z: int = 0
    rotation: float = 0
    size: str = "m"
    image: str | None = None
    cutout: str | None = None
    included: bool = False


class BucketLayout(BaseModel):
    """How a build-your-own bucket was arranged when it was ordered: the assembly guide."""

    kind: str = Field(default="hamper", examples=["hamper", "bouquet", "deal"])
    art_back: str | None = None
    art_front: str | None = None
    pieces: list[BucketLayoutPiece] = Field(default_factory=list)


class BucketCreate(BaseModel):
    builder_slug: str = Field(max_length=255)


# ── Edits (sent over REST or the WebSocket) ───────────────────────────────────

class AddOp(BaseModel):
    op: Literal["add"]
    component_id: uuid.UUID
    qty: int = Field(default=1, ge=1, le=50)
    x: Coord = 0.5
    y: Coord = 0.5
    slot_id: uuid.UUID | None = Field(
        default=None, description="Where to put it in a builder with slots; omitted = the first free place that fits"
    )
    replace: bool = Field(
        default=False,
        description="In a builder with slots: when the place is taken (or none that fits is free), swap out "
        "the item sitting there instead of refusing. An item included in the deal is never swapped out.",
    )


class MoveOp(BaseModel):
    op: Literal["move"]
    key: str = Field(max_length=32)
    x: Coord = 0.5
    y: Coord = 0.5
    slot_id: uuid.UUID | None = Field(default=None, description="Required in a builder with slots")
    rotation: float = Field(default=0, ge=-360, le=360)
    z: int = Field(default=0, ge=0, le=1000)


class SetQtyOp(BaseModel):
    op: Literal["set_qty"]
    key: str = Field(max_length=32)
    qty: int = Field(ge=1, le=50)


class RemoveOp(BaseModel):
    op: Literal["remove"]
    key: str = Field(max_length=32)


class ClearOp(BaseModel):
    op: Literal["clear"]


BucketOp = Annotated[AddOp | MoveOp | SetQtyOp | RemoveOp | ClearOp, Field(discriminator="op")]


class BucketOpRequest(BaseModel):
    edit: BucketOp


# ── Admin: setting up builders ────────────────────────────────────────────────

BuilderKindValue = Literal["hamper", "bouquet", "deal"]
RoleValue = Literal["item", "stem", "filler", "wrap", "ribbon", "flowers", "cake", "balloons", "toy", "treat"]


class BuilderSettingsUpdate(BaseModel):
    builder_kind: BuilderKindValue | None = Field(
        description="null turns the product back into an ordinary one", examples=["bouquet"]
    )
    min_items: int = Field(default=1, ge=1, le=100)
    max_items: int | None = Field(default=None, ge=1, le=200, description="null = no limit")


class BuilderComponentCreate(BaseModel):
    component_product_id: uuid.UUID
    role: RoleValue = "item"
    max_qty: int = Field(default=10, ge=1, le=100)


class BuilderComponentUpdate(BaseModel):
    role: RoleValue | None = None
    max_qty: int | None = Field(default=None, ge=1, le=100)
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None
    size: SizeValue | None = None


class BuilderSlotCreate(BaseModel):
    label: str = Field(min_length=1, max_length=60, examples=["Back left"])
    x: Coord
    y: Coord
    size: SizeValue = "m"
    z: int = Field(
        default=0, ge=0, le=1199,
        description="Higher is drawn in front; 1101 and up sits in front of the container's front layer",
    )
    rotation: float = Field(default=0, ge=-180, le=180)
    accepts_roles: list[RoleValue] | None = Field(default=None, description="null = any role")
    preset_component_id: uuid.UUID | None = Field(
        default=None, description="Product put here when a bucket is started; must be an item of this builder"
    )
    preset_locked: bool = Field(default=False, description="True = included in the deal; the buyer can't remove it")


class BuilderSlotUpdate(BaseModel):
    """Only the fields sent are changed; send `preset_component_id: null` to empty the slot."""

    label: str | None = Field(default=None, min_length=1, max_length=60)
    x: Coord | None = None
    y: Coord | None = None
    size: SizeValue | None = None
    z: int | None = Field(default=None, ge=0, le=1199)
    rotation: float | None = Field(default=None, ge=-180, le=180)
    accepts_roles: list[RoleValue] | None = None
    preset_component_id: uuid.UUID | None = None
    preset_locked: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None


class AdminBuilderSlotRead(BaseModel):
    id: uuid.UUID
    label: str
    x: float
    y: float
    size: str
    z: int
    rotation: float
    accepts_roles: list[str] | None
    preset_component_id: uuid.UUID | None
    preset_locked: bool
    sort_order: int
    is_active: bool


class AdminBuilderComponentRead(BaseModel):
    id: uuid.UUID
    component_product_id: uuid.UUID
    name: str
    slug: str
    image: str | None
    price_pkr: int
    product_is_active: bool = Field(
        description="False = hidden from the catalog; buyers can still add it here while the item is switched on"
    )
    role: str
    max_qty: int
    sort_order: int
    is_active: bool
    size: str
    cutout: str | None
    cutout_source: str | None = Field(description="auto = background removed by the system; manual = uploaded")
    cutout_status: str = Field(description="none, pending, ready or failed")


class AdminBuilderConfig(BaseModel):
    product_id: uuid.UUID
    vendor_id: uuid.UUID
    builder_kind: str | None
    min_items: int
    max_items: int | None
    art_back: str | None
    art_front: str | None
    components: list[AdminBuilderComponentRead]
    slots: list[AdminBuilderSlotRead]


class AdminBuilderSummary(BaseModel):
    product_id: uuid.UUID
    name: str
    slug: str
    vendor_name: str
    builder_kind: str
    is_active: bool
    base_price_pkr: int
    min_items: int
    max_items: int | None
    component_count: int = Field(description="Switched-on items buyers can add")
    bucket_count: int = Field(description="Buckets ever started from this builder")


class BuilderSummary(BaseModel):
    """A builder buyers can start, for listing on the storefront."""

    slug: str
    name: str
    kind: str
    image: str | None
    base_price_pkr: int
