"""Setting up build-your-own builders from the admin (ADR 0014).

A builder is an ordinary product with ``builder_kind`` set, plus the list of
products buyers may put in it. Items come from the builder's own vendor, or from
another shop that delivers in a city the builder does: the builder's shop collects
those, so every bucket is still one delivery. Every change is recorded in the audit log.

A builder can also have slots (ADR 0016): places in the container that each hold
one item of a size, optionally pre-filled to make a deal; plus the artwork that
makes it look real: container layers and a background-free cutout per item.
"""

import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations import s3_client
from app.models.bucket import (
    SIZE_RANK,
    BuilderComponent,
    BuilderSlot,
    CutoutSource,
    CutoutStatus,
)
from app.models.catalog import Product
from app.models.user import User
from app.repositories.bucket_repository import BuilderRepository
from app.schemas.bucket import (
    AdminBuilderComponentRead,
    AdminBuilderConfig,
    AdminBuilderSlotRead,
    AdminBuilderSummary,
    BuilderComponentCreate,
    BuilderComponentUpdate,
    BuilderSettingsUpdate,
    BuilderSlotCreate,
    BuilderSlotUpdate,
    BuilderSummary,
)
from app.services import audit_service


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _image(product: Product) -> str | None:
    primary = next((img for img in product.images if img.is_primary), None)
    chosen = primary or (product.images[0] if product.images else None)
    return chosen.url if chosen else None


def _component_read(c: BuilderComponent) -> AdminBuilderComponentRead:
    return AdminBuilderComponentRead(
        id=c.id,
        component_product_id=c.component_product_id,
        name=c.component.name,
        slug=c.component.slug,
        image=_image(c.component),
        price_pkr=c.component.base_price_pkr,
        product_is_active=c.component.is_active,
        role=c.role,
        max_qty=c.max_qty,
        sort_order=c.sort_order,
        is_active=c.is_active,
        size=c.size,
        cutout=c.cutout_url,
        cutout_source=c.cutout_source,
        cutout_status=c.cutout_status,
    )


def _slot_read(slot: BuilderSlot) -> AdminBuilderSlotRead:
    return AdminBuilderSlotRead(
        id=slot.id, label=slot.label, x=slot.x, y=slot.y, size=slot.size, z=slot.z, rotation=slot.rotation,
        accepts_roles=slot.accepts_roles, preset_component_id=slot.preset_component_id,
        preset_locked=slot.preset_locked, sort_order=slot.sort_order, is_active=slot.is_active,
    )


async def _base(repo: BuilderRepository, product_id: uuid.UUID) -> Product:
    product = await repo.get_base(product_id)
    if not product:
        raise _not_found("Product")
    return product


async def get_config(db: AsyncSession, product_id: uuid.UUID) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    product = await _base(repo, product_id)
    components = await repo.list_components(product.id)
    return AdminBuilderConfig(
        product_id=product.id,
        vendor_id=product.vendor_id,
        builder_kind=product.builder_kind,
        min_items=product.builder_min_items or 1,
        max_items=product.builder_max_items,
        art_back=product.builder_art_back_url,
        art_front=product.builder_art_front_url,
        components=[_component_read(c) for c in components],
        slots=[_slot_read(sl) for sl in await repo.list_slots(product.id)],
    )


async def update_settings(
    db: AsyncSession, actor: User, product_id: uuid.UUID, body: BuilderSettingsUpdate
) -> AdminBuilderConfig:
    """Make a product a builder (or stop it being one) and set how many items it holds."""
    repo = BuilderRepository(db)
    product = await _base(repo, product_id)
    if body.max_items is not None and body.max_items < body.min_items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The most items can't be fewer than the least",
        )
    if body.builder_kind and await repo.is_component_anywhere(product.id):
        raise _conflict("This product is an item in another builder, so it can't be a builder itself")

    fields = ["builder_kind", "builder_min_items", "builder_max_items"]
    before = audit_service.snapshot(product, fields)
    product.builder_kind = body.builder_kind
    product.builder_min_items = body.min_items if body.builder_kind else None
    product.builder_max_items = body.max_items if body.builder_kind else None
    await db.flush()
    await audit_service.record(
        db, actor, "builder.updated", "product", product.id,
        before=before, after=audit_service.snapshot(product, fields),
    )
    return await get_config(db, product.id)


async def add_component(
    db: AsyncSession, actor: User, product_id: uuid.UUID, body: BuilderComponentCreate
) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    base = await _base(repo, product_id)
    if not base.builder_kind:
        raise _conflict("Make this product a builder first")
    item = await repo.get_base(body.component_product_id)
    if not item:
        raise _not_found("Item product")
    if item.id == base.id:
        raise _conflict("A builder can't contain itself")
    if item.builder_kind:
        raise _conflict("A builder can't go inside another builder")
    if item.vendor_id != base.vendor_id and not await repo.share_a_city(base.id, item.id):
        # The builder's shop collects another shop's item and delivers the lot itself.
        raise _conflict("Another shop's item must be delivered in a city this builder is, so it's still one delivery")
    existing = await repo.list_components(base.id)
    if any(c.component_product_id == item.id for c in existing):
        raise _conflict(f"{item.name} is already in this builder")

    component = await repo.add_component(
        builder_product_id=base.id,
        component_product_id=item.id,
        role=body.role,
        max_qty=body.max_qty,
        sort_order=max((c.sort_order for c in existing), default=-1) + 1,
        is_active=True,
        # The worker picks up pending cutouts and removes the photo's background.
        cutout_status=CutoutStatus.PENDING if get_settings().cutout_auto_enabled else CutoutStatus.NONE,
    )
    await audit_service.record(
        db, actor, "builder.item_added", "product", base.id,
        after={"item": item.name, "role": body.role, "max_qty": body.max_qty},
        context={"builder_component_id": component.id},
    )
    return await get_config(db, base.id)


async def update_component(
    db: AsyncSession, actor: User, product_id: uuid.UUID, component_id: uuid.UUID, body: BuilderComponentUpdate
) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    component = await repo.get_component(product_id, component_id)
    if not component:
        raise _not_found("Item")
    fields = ["role", "max_qty", "sort_order", "is_active", "size"]
    before = audit_service.snapshot(component, fields)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(component, field, value)
    await db.flush()
    await audit_service.record(
        db, actor, "builder.item_updated", "product", product_id,
        before=before, after=audit_service.snapshot(component, fields),
        context={"item": component.component.name},
    )
    return await get_config(db, product_id)


async def remove_component(
    db: AsyncSession, actor: User, product_id: uuid.UUID, component_id: uuid.UUID
) -> AdminBuilderConfig:
    """Take an item out of the builder. Buckets already in carts keep their copy of it;
    open buckets just stop showing it."""
    repo = BuilderRepository(db)
    component = await repo.get_component(product_id, component_id)
    if not component:
        raise _not_found("Item")
    name = component.component.name
    await repo.delete_component(component)
    await audit_service.record(db, actor, "builder.item_removed", "product", product_id, before={"item": name})
    return await get_config(db, product_id)


# ── Slots (ADR 0016) ─────────────────────────────────────────────────────────

_SLOT_FIELDS = [
    "label", "x", "y", "size", "z", "rotation", "accepts_roles",
    "preset_component_id", "preset_locked", "sort_order", "is_active",
]


async def _check_preset(repo: BuilderRepository, slot: BuilderSlot) -> None:
    """A slot's preset must be one of the builder's items, and fit the slot."""
    if slot.preset_component_id is None:
        slot.preset_locked = False
        return
    components = await repo.list_components(slot.builder_product_id)
    c = next((c for c in components if c.component_product_id == slot.preset_component_id), None)
    if c is None:
        raise _conflict("Add that product to this builder's items first")
    if SIZE_RANK.get(c.size, 2) > SIZE_RANK.get(slot.size, 2):
        raise _conflict(f"{c.component.name} is too big for {slot.label}")
    if slot.accepts_roles and c.role not in slot.accepts_roles:
        raise _conflict(f"{slot.label} doesn't take a {c.role}")


async def add_slot(
    db: AsyncSession, actor: User, product_id: uuid.UUID, body: BuilderSlotCreate
) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    base = await _base(repo, product_id)
    if not base.builder_kind:
        raise _conflict("Make this product a builder first")
    existing = await repo.list_slots(base.id)
    slot = BuilderSlot(
        builder_product_id=base.id,
        sort_order=max((sl.sort_order for sl in existing), default=-1) + 1,
        is_active=True,
        **body.model_dump(),
    )
    await _check_preset(repo, slot)
    db.add(slot)
    await db.flush()
    await audit_service.record(
        db, actor, "builder.slot_added", "product", base.id,
        after=audit_service.snapshot(slot, _SLOT_FIELDS), context={"builder_slot_id": slot.id},
    )
    return await get_config(db, base.id)


async def update_slot(
    db: AsyncSession, actor: User, product_id: uuid.UUID, slot_id: uuid.UUID, body: BuilderSlotUpdate
) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    slot = await repo.get_slot(product_id, slot_id)
    if not slot:
        raise _not_found("Slot")
    before = audit_service.snapshot(slot, _SLOT_FIELDS)
    # exclude_unset, not exclude_none: null is how a preset or role filter is cleared.
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field not in ("preset_component_id", "accepts_roles"):
            continue
        setattr(slot, field, value)
    await _check_preset(repo, slot)
    await db.flush()
    await audit_service.record(
        db, actor, "builder.slot_updated", "product", product_id,
        before=before, after=audit_service.snapshot(slot, _SLOT_FIELDS), context={"builder_slot_id": slot.id},
    )
    return await get_config(db, product_id)


async def remove_slot(
    db: AsyncSession, actor: User, product_id: uuid.UUID, slot_id: uuid.UUID
) -> AdminBuilderConfig:
    """Take a place out of the container. Items sitting there in open buckets move to
    another place that fits, or are flagged for the buyer to remove."""
    repo = BuilderRepository(db)
    slot = await repo.get_slot(product_id, slot_id)
    if not slot:
        raise _not_found("Slot")
    label = slot.label
    await repo.delete_slot(slot)
    await audit_service.record(db, actor, "builder.slot_removed", "product", product_id, before={"slot": label})
    return await get_config(db, product_id)


# ── Artwork (ADR 0016) ───────────────────────────────────────────────────────

async def upload_art(
    db: AsyncSession, actor: User, product_id: uuid.UUID, layer: str, file: UploadFile
) -> AdminBuilderConfig:
    """Set the container picture: ``back`` is drawn behind the items, ``front`` (the rim,
    transparent above it) over them, so items look like they sit inside."""
    repo = BuilderRepository(db)
    base = await _base(repo, product_id)
    if not base.builder_kind:
        raise _conflict("Make this product a builder first")
    url = await s3_client.upload_builder_image(
        str(base.id), f"art-{layer}", await file.read(), file.content_type or "", needs_alpha=layer == "front"
    )
    field = f"builder_art_{layer}_url"
    before = audit_service.snapshot(base, [field])
    setattr(base, field, url)
    await db.flush()
    await audit_service.record(
        db, actor, "builder.art_updated", "product", base.id,
        before=before, after=audit_service.snapshot(base, [field]),
    )
    return await get_config(db, base.id)


async def remove_art(db: AsyncSession, actor: User, product_id: uuid.UUID, layer: str) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    base = await _base(repo, product_id)
    field = f"builder_art_{layer}_url"
    before = audit_service.snapshot(base, [field])
    setattr(base, field, None)
    await db.flush()
    await audit_service.record(db, actor, "builder.art_updated", "product", base.id, before=before, after={field: None})
    return await get_config(db, base.id)


async def upload_cutout(
    db: AsyncSession, actor: User, product_id: uuid.UUID, component_id: uuid.UUID, file: UploadFile
) -> AdminBuilderConfig:
    """Set an item's cutout by hand. A hand-made cutout is never replaced automatically."""
    repo = BuilderRepository(db)
    component = await repo.get_component(product_id, component_id)
    if not component:
        raise _not_found("Item")
    url = await s3_client.upload_builder_image(
        str(component.component_product_id), "cutout", await file.read(), file.content_type or "", needs_alpha=True
    )
    component.cutout_url = url
    component.cutout_source = CutoutSource.MANUAL
    component.cutout_status = CutoutStatus.READY
    await db.flush()
    await audit_service.record(
        db, actor, "builder.cutout_uploaded", "product", product_id,
        after={"cutout_url": url}, context={"item": component.component.name},
    )
    return await get_config(db, product_id)


async def request_cutout(
    db: AsyncSession, actor: User, product_id: uuid.UUID, component_id: uuid.UUID
) -> AdminBuilderConfig:
    """Queue the item's main photo for automatic background removal (replaces any cutout)."""
    if not get_settings().cutout_auto_enabled:
        raise _conflict("Automatic cutouts are switched off. Upload one instead")
    repo = BuilderRepository(db)
    component = await repo.get_component(product_id, component_id)
    if not component:
        raise _not_found("Item")
    if not _image(component.component):
        raise _conflict("This product has no photo to cut out")
    component.cutout_status = CutoutStatus.PENDING
    await db.flush()
    await audit_service.record(
        db, actor, "builder.cutout_requested", "product", product_id, context={"item": component.component.name}
    )
    return await get_config(db, product_id)


async def remove_cutout(
    db: AsyncSession, actor: User, product_id: uuid.UUID, component_id: uuid.UUID
) -> AdminBuilderConfig:
    repo = BuilderRepository(db)
    component = await repo.get_component(product_id, component_id)
    if not component:
        raise _not_found("Item")
    component.cutout_url = None
    component.cutout_source = None
    component.cutout_status = CutoutStatus.NONE
    await db.flush()
    await audit_service.record(
        db, actor, "builder.cutout_removed", "product", product_id, context={"item": component.component.name}
    )
    return await get_config(db, product_id)


async def list_for_admin(db: AsyncSession) -> list[AdminBuilderSummary]:
    repo = BuilderRepository(db)
    bases = await repo.list_bases(active_only=False)
    components = await repo.component_counts()
    buckets = await repo.bucket_counts()
    return [
        AdminBuilderSummary(
            product_id=p.id,
            name=p.name,
            slug=p.slug,
            vendor_name=p.vendor.name,
            builder_kind=p.builder_kind or "",
            is_active=p.is_active,
            base_price_pkr=p.base_price_pkr,
            min_items=p.builder_min_items or 1,
            max_items=p.builder_max_items,
            component_count=components.get(p.id, 0),
            bucket_count=buckets.get(p.id, 0),
        )
        for p in bases
    ]


async def list_public(db: AsyncSession) -> list[BuilderSummary]:
    """Live builders that have something to put in them."""
    repo = BuilderRepository(db)
    components = await repo.component_counts()
    return [
        BuilderSummary(
            slug=p.slug, name=p.name, kind=p.builder_kind or "", image=_image(p), base_price_pkr=p.base_price_pkr
        )
        for p in await repo.list_bases(active_only=True)
        if components.get(p.id, 0) > 0
    ]
