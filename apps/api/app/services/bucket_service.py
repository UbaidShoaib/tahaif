"""Custom buckets: buyer-built hampers and bouquets, editable live by everyone
holding the share link (ADR 0014).

The server owns the bucket. Each edit is checked against the current state
(component allowed, limits respected), applied, and given the next version
number; prices always come from the database, never from the client.

A builder with slots (ADR 0016) is "slotted": every piece is one item sitting in
one slot that fits it, a bucket starts with the slots' preset items in place, and
a locked preset is part of the deal (free to the buyer, can't be moved or removed).
A builder without slots keeps free placement.
"""

import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bucket import (
    SIZE_RANK,
    BucketStatus,
    BuilderComponent,
    BuilderSlot,
    CustomBucket,
)
from app.models.catalog import Product
from app.repositories.bucket_repository import BucketRepository, BuilderRepository
from app.schemas.bucket import (
    AddOp,
    BucketOp,
    BucketPiece,
    BucketRead,
    BuilderComponentRead,
    BuilderRead,
    BuilderSlotRead,
    ClearOp,
    MoveOp,
    RemoveOp,
    SetQtyOp,
)
from app.schemas.cart import CartRead
from app.services import cart_service
from app.services.cart_service import CartOwner, hash_token

BUCKET_TTL = timedelta(days=30)

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bucket not found")
_BUILDER_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Builder not found")


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _image(product: Product) -> str | None:
    primary = next((img for img in product.images if img.is_primary), None)
    chosen = primary or (product.images[0] if product.images else None)
    return chosen.url if chosen else None


def fits(component: BuilderComponent, slot: BuilderSlot) -> bool:
    """An item goes in a slot of its size or larger that takes its role."""
    if SIZE_RANK.get(component.size, 2) > SIZE_RANK.get(slot.size, 2):
        return False
    return not slot.accepts_roles or component.role in slot.accepts_roles


@dataclass
class _Builder:
    base: Product
    components: dict[uuid.UUID, BuilderComponent]
    slots: dict[uuid.UUID, BuilderSlot]
    shop_name: str | None = None

    @property
    def slotted(self) -> bool:
        return bool(self.slots)

    def slot_of(self, piece: dict[str, Any]) -> BuilderSlot | None:
        raw = piece.get("slot_id")
        return self.slots.get(uuid.UUID(raw)) if raw else None

    def free_slot(
        self, state: list[dict[str, Any]], component: BuilderComponent, wanted: uuid.UUID | None = None
    ) -> BuilderSlot | None:
        """The slot to put ``component`` in: ``wanted`` if given, else the snuggest free one."""
        taken = {p.get("slot_id") for p in state}
        if wanted is not None:
            slot = self.slots.get(wanted)
            if slot is None:
                raise _conflict("That place isn't part of this bucket any more")
            if not fits(component, slot):
                raise _conflict(f"{component.component.name} doesn't fit in {slot.label}")
            if str(slot.id) in taken:
                raise _conflict(f"{slot.label} is already taken")
            return slot
        free = [sl for sl in self.slots.values() if str(sl.id) not in taken and fits(component, sl)]
        # Smallest slot first, so a small item doesn't use up the room for a large one.
        return min(free, key=lambda sl: (SIZE_RANK.get(sl.size, 2), sl.sort_order, sl.label), default=None)

    def make_room(
        self, state: list[dict[str, Any]], component: BuilderComponent, wanted: uuid.UUID | None = None
    ) -> list[dict[str, Any]]:
        """``state`` with a place cleared for ``component``, for a swap.

        With ``wanted`` it is that place; otherwise nothing changes while a free place
        fits, and when none does, the snuggest taken one gives way. Items that come
        with the deal are never moved out.
        """
        by_slot = {p.get("slot_id"): p for p in state}
        if wanted is not None:
            slot = self.slots.get(wanted)
            candidates = [slot] if slot is not None and fits(component, slot) else []
        elif any(str(sl.id) not in by_slot and fits(component, sl) for sl in self.slots.values()):
            return state
        else:
            candidates = [sl for sl in self.slots.values() if fits(component, sl)]
        swappable = [sl for sl in candidates if (p := by_slot.get(str(sl.id))) is not None and not p.get("locked")]
        out = min(swappable, key=lambda sl: (SIZE_RANK.get(sl.size, 2), sl.sort_order, sl.label), default=None)
        return state if out is None else [p for p in state if p.get("slot_id") != str(out.id)]

    def presets(self) -> list[dict[str, Any]]:
        """The pieces a new bucket starts with."""
        state: list[dict[str, Any]] = []
        for slot in self.slots.values():
            c = self.usable(slot.preset_component_id) if slot.preset_component_id else None
            if c and fits(c, slot):
                state.append(_slotted_piece(c, slot, locked=slot.preset_locked))
        return state

    def settle(self, state: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """``state`` as a slotted builder holds it: one item per piece, each in a live slot.

        Pieces placed before the builder had slots (or whose slot was removed) move
        to a free place that fits; ones with nowhere to go stay loose (``slot_id``
        None) and must be removed before checkout.
        """
        if not self.slotted:
            return state
        settled: list[dict[str, Any]] = []
        homeless: list[dict[str, Any]] = []
        for p in state:
            if uuid.UUID(p["component_id"]) not in self.components:
                continue
            if self.slot_of(p) is not None and p.get("qty", 1) == 1:
                settled.append(dict(p))
                continue
            for i in range(p.get("qty", 1)):
                homeless.append({**p, "key": p["key"] if i == 0 else f"{p['key']}-{i}", "qty": 1, "slot_id": None})
        for p in homeless:
            slot = self.free_slot(settled, self.components[uuid.UUID(p["component_id"])])
            settled.append({**p, "slot_id": str(slot.id) if slot else None, "locked": False})
        return settled

    def other_shop(self, component: BuilderComponent) -> str | None:
        """The name of the shop that makes an item, when it isn't the builder's own."""
        product = component.component
        return product.vendor.name if product.vendor_id != self.base.vendor_id else None

    def usable(self, component_id: uuid.UUID) -> BuilderComponent | None:
        # The item's own switch decides; its product may be hidden from the catalog
        # (a single stem isn't sold on its own) and still go in buckets.
        c = self.components.get(component_id)
        return c if c and c.is_active else None

    def to_read(self) -> BuilderRead:
        return BuilderRead(
            product_id=self.base.id,
            slug=self.base.slug,
            name=self.base.name,
            kind=self.base.builder_kind or "",
            image=_image(self.base),
            base_price_pkr=self.base.base_price_pkr,
            min_items=self.base.builder_min_items or 1,
            max_items=self.base.builder_max_items,
            components=[
                BuilderComponentRead(
                    product_id=c.component_product_id,
                    name=c.component.name,
                    image=_image(c.component),
                    role=c.role,
                    price_pkr=c.component.base_price_pkr,
                    max_qty=c.max_qty,
                    size=c.size,
                    cutout=c.cutout_url,
                    shop=self.other_shop(c),
                )
                for c in self.components.values()
                if self.usable(c.component_product_id)
            ],
            slots=[
                BuilderSlotRead(
                    id=sl.id, label=sl.label, x=sl.x, y=sl.y, size=sl.size, z=sl.z,
                    rotation=sl.rotation, accepts_roles=sl.accepts_roles,
                )
                for sl in self.slots.values()
            ],
            art_back=self.base.builder_art_back_url,
            art_front=self.base.builder_art_front_url,
            shop_name=self.shop_name,
        )


def _slotted_piece(c: BuilderComponent, slot: BuilderSlot, *, locked: bool = False) -> dict[str, Any]:
    return {
        "key": secrets.token_hex(4),
        "component_id": str(c.component_product_id),
        "qty": 1,
        "x": slot.x,
        "y": slot.y,
        "rotation": slot.rotation,
        "z": slot.z,
        "slot_id": str(slot.id),
        "locked": locked,
    }


async def _load_builder(db: AsyncSession, base: Product) -> _Builder:
    repo = BuilderRepository(db)
    components = await repo.list_components(base.id)
    slots = await repo.list_slots(base.id, active_only=True)
    return _Builder(
        base=base,
        components={c.component_product_id: c for c in components},
        slots={sl.id: sl for sl in slots},
        shop_name=await repo.shop_name(base.vendor_id),
    )


def _bucket_to_read(bucket: CustomBucket, builder: _Builder, share_token: str | None = None) -> BucketRead:
    pieces: list[BucketPiece] = []
    for p in builder.settle(bucket.state):
        c = builder.components.get(uuid.UUID(p["component_id"]))
        if not c:
            continue
        # The slot decides where a piece sits, so a layout fix in the admin shows at once.
        slot = builder.slot_of(p)
        locked = bool(p.get("locked")) and slot is not None
        pieces.append(BucketPiece(
            key=p["key"],
            component_id=c.component_product_id,
            qty=p["qty"],
            x=slot.x if slot else p["x"],
            y=slot.y if slot else p["y"],
            rotation=slot.rotation if slot else p.get("rotation", 0),
            z=slot.z if slot else p.get("z", 0),
            name=c.component.name,
            image=_image(c.component),
            unit_price_pkr=0 if locked else c.component.base_price_pkr,
            slot_id=slot.id if slot else None,
            locked=locked,
            size=c.size,
            cutout=c.cutout_url,
        ))
    components_total = sum(p.unit_price_pkr * p.qty for p in pieces)
    return BucketRead(
        id=bucket.id,
        builder=builder.to_read(),
        status=bucket.status,
        version=bucket.version,
        pieces=pieces,
        item_count=sum(p.qty for p in pieces),
        components_total_pkr=components_total,
        total_pkr=builder.base.base_price_pkr + components_total,
        slots_total=len(builder.slots),
        slots_free=len(builder.slots) - sum(1 for p in pieces if p.slot_id),
        share_token=share_token,
    )


async def get_builder(db: AsyncSession, slug: str) -> BuilderRead:
    base = await BuilderRepository(db).get_base_by_slug(slug)
    if not base or not base.is_active:
        raise _BUILDER_NOT_FOUND
    return (await _load_builder(db, base)).to_read()


async def create_bucket(db: AsyncSession, owner: CartOwner, builder_slug: str) -> BucketRead:
    base = await BuilderRepository(db).get_base_by_slug(builder_slug)
    if not base or not base.is_active:
        raise _BUILDER_NOT_FOUND
    builder = await _load_builder(db, base)
    if not builder.to_read().components:
        raise _conflict("This builder isn't ready yet: it has nothing to put in it")
    token = secrets.token_urlsafe(24)
    bucket = await BucketRepository(db).create(
        builder_product_id=base.id,
        owner_user_id=owner.user_id,
        share_token_hash=hash_token(token),
        state=builder.presets(),
        version=0,
        status=BucketStatus.DRAFT,
        expires_at=datetime.now(UTC) + BUCKET_TTL,
    )
    return _bucket_to_read(bucket, builder, share_token=token)


async def _authorized(
    db: AsyncSession, bucket_id: uuid.UUID, token: str, *, for_update: bool = False
) -> CustomBucket:
    bucket = await BucketRepository(db).get(bucket_id, for_update=for_update)
    if (
        not bucket
        or not hmac.compare_digest(bucket.share_token_hash, hash_token(token))
        or (bucket.expires_at is not None and bucket.expires_at < datetime.now(UTC))
    ):
        raise _NOT_FOUND
    return bucket


async def get_bucket(db: AsyncSession, bucket_id: uuid.UUID, token: str) -> BucketRead:
    bucket = await _authorized(db, bucket_id, token)
    return _bucket_to_read(bucket, await _load_builder(db, bucket.builder_product))


def _check_limits(builder: _Builder, state: list[dict[str, Any]], component_id: uuid.UUID) -> None:
    c = builder.components[component_id]
    of_this = sum(p["qty"] for p in state if p["component_id"] == str(component_id))
    if of_this > c.max_qty:
        raise _conflict(f"At most {c.max_qty} × {c.component.name}")
    max_items = builder.base.builder_max_items
    if max_items is not None and sum(p["qty"] for p in state) > max_items:
        raise _conflict(f"This {builder.base.builder_kind} holds at most {max_items} items")


def _find(state: list[dict[str, Any]], key: str) -> dict[str, Any]:
    piece = next((p for p in state if p["key"] == key), None)
    if piece is None:
        # Usually someone else removed it a moment earlier.
        raise _conflict("That piece is no longer in the bucket")
    return piece


def _apply(builder: _Builder, state: list[dict[str, Any]], edit: BucketOp) -> list[dict[str, Any]]:
    """The bucket's pieces after ``edit``, or an HTTP 409 if it isn't allowed."""
    if builder.slotted:
        return _apply_slotted(builder, builder.settle(state), edit)
    state = [dict(p) for p in state]
    if isinstance(edit, AddOp):
        if not builder.usable(edit.component_id):
            raise _conflict("That item can't go in this bucket")
        state.append({
            "key": secrets.token_hex(4),
            "component_id": str(edit.component_id),
            "qty": edit.qty,
            "x": edit.x,
            "y": edit.y,
            "rotation": 0,
            "z": max((p.get("z", 0) for p in state), default=0) + 1,
        })
        _check_limits(builder, state, edit.component_id)
    elif isinstance(edit, MoveOp):
        piece = _find(state, edit.key)
        piece.update(x=edit.x, y=edit.y, rotation=edit.rotation, z=edit.z)
    elif isinstance(edit, SetQtyOp):
        piece = _find(state, edit.key)
        piece["qty"] = edit.qty
        _check_limits(builder, state, uuid.UUID(piece["component_id"]))
    elif isinstance(edit, RemoveOp):
        _find(state, edit.key)
        state = [p for p in state if p["key"] != edit.key]
    elif isinstance(edit, ClearOp):
        state = []
    return state


def _apply_slotted(builder: _Builder, state: list[dict[str, Any]], edit: BucketOp) -> list[dict[str, Any]]:
    """``_apply`` for a builder with slots: one item per piece, each in a slot that fits."""
    if isinstance(edit, AddOp):
        c = builder.usable(edit.component_id)
        if not c:
            raise _conflict("That item can't go in this bucket")
        if edit.replace:
            state = builder.make_room(state, c, edit.slot_id)
        for i in range(edit.qty):
            slot = builder.free_slot(state, c, edit.slot_id if i == 0 else None)
            if slot is None:
                raise _conflict(f"No place left that fits {c.component.name}")
            state.append(_slotted_piece(c, slot))
        _check_limits(builder, state, edit.component_id)
    elif isinstance(edit, MoveOp):
        piece = _find(state, edit.key)
        if piece.get("locked"):
            raise _conflict("That item comes with the deal and stays where it is")
        if edit.slot_id is None:
            raise _conflict("Pick a place for it")
        if piece.get("slot_id") != str(edit.slot_id):
            others = [p for p in state if p["key"] != edit.key]
            slot = builder.free_slot(others, builder.components[uuid.UUID(piece["component_id"])], edit.slot_id)
            assert slot is not None
            piece.update(slot_id=str(slot.id), x=slot.x, y=slot.y, rotation=slot.rotation, z=slot.z)
    elif isinstance(edit, SetQtyOp):
        raise _conflict("Add or remove items one at a time")
    elif isinstance(edit, RemoveOp):
        if _find(state, edit.key).get("locked"):
            raise _conflict("That item comes with the deal and can't be removed")
        state = [p for p in state if p["key"] != edit.key]
    elif isinstance(edit, ClearOp):
        # Back to how the bucket started: the deal's own items stay.
        state = builder.presets()
    return state


async def apply_edit(db: AsyncSession, bucket_id: uuid.UUID, token: str, edit: BucketOp) -> BucketRead:
    """Apply one edit and return the bucket as everyone should now see it."""
    bucket = await _authorized(db, bucket_id, token, for_update=True)
    if bucket.status != BucketStatus.DRAFT:
        raise _conflict("This bucket is already in a cart and can't be changed")
    if not bucket.builder_product.builder_kind or not bucket.builder_product.is_active:
        raise _conflict("This builder isn't available any more")
    builder = await _load_builder(db, bucket.builder_product)
    bucket.state = _apply(builder, bucket.state, edit)
    bucket.version += 1
    await db.flush()
    return _bucket_to_read(bucket, builder)


async def add_to_cart(db: AsyncSession, owner: CartOwner, bucket_id: uuid.UUID, token: str) -> CartRead:
    """Put the finished bucket in the caller's cart as one line, and lock it.

    One person pays: a bucket started by a signed-in buyer can only be checked out
    by them; a guest-started bucket by whoever holds the link.
    """
    bucket = await _authorized(db, bucket_id, token, for_update=True)
    if bucket.status != BucketStatus.DRAFT:
        raise _conflict("This bucket is already in a cart")
    if bucket.owner_user_id is not None and bucket.owner_user_id != owner.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the person who started this bucket can check it out",
        )
    builder = await _load_builder(db, bucket.builder_product)
    if not builder.base.is_active or not builder.base.builder_kind:
        raise _BUILDER_NOT_FOUND
    read = _bucket_to_read(bucket, builder)
    if any(not builder.usable(p.component_id) for p in read.pieces):
        raise _conflict("Some items in this bucket are no longer available")
    if builder.slotted and any(p.slot_id is None for p in read.pieces):
        raise _conflict("Some items no longer fit in this bucket. Remove them first")
    # Items that come with the deal don't count: the buyer still has to choose something.
    min_items = builder.to_read().min_items
    if sum(p.qty for p in read.pieces if not p.locked) < min_items:
        raise _conflict(f"Add at least {min_items} items first")

    # One line per product (and per included/chosen), however many slots it sits in.
    components: dict[tuple[uuid.UUID, bool], dict[str, object]] = {}
    for p in read.pieces:
        line = components.setdefault((p.component_id, p.locked), {
            "product_id": str(p.component_id), "name": p.name, "qty": 0,
            "unit_price_pkr": p.unit_price_pkr, "included": p.locked,
            # Another shop's item: whoever packs the order needs to know where to collect it.
            **({"shop": shop} if (shop := builder.other_shop(builder.components[p.component_id])) else {}),
        })
        line["qty"] = int(str(line["qty"])) + p.qty
    customization: dict[str, object] = {
        "bucket_id": str(bucket.id),
        "bucket_kind": builder.base.builder_kind,
        "components": list(components.values()),
        "components_total_pkr": read.components_total_pkr,
        # Where everything sits, frozen now, so the shop can put it together the same way.
        "layout": {
            "kind": builder.base.builder_kind,
            "art_back": builder.base.builder_art_back_url,
            "art_front": builder.base.builder_art_front_url,
            "pieces": [
                {
                    "slot_label": builder.slots[p.slot_id].label if p.slot_id else None,
                    "name": p.name, "qty": p.qty, "x": p.x, "y": p.y, "z": p.z, "rotation": p.rotation,
                    "size": p.size, "image": p.image, "cutout": p.cutout, "included": p.locked,
                }
                for p in sorted(read.pieces, key=lambda p: p.z)
            ],
        },
    }
    cart = await cart_service.add_bucket_line(db, owner, builder.base, customization)
    bucket.status = BucketStatus.IN_CART
    await db.flush()
    return cart
