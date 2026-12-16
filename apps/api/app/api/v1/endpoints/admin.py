"""Admin API: orders, payments, products, catalog set-up (categories, cities, occasions, shops), FX, coupons, users, team.

Staff and admins share most of it. Money settings (FX rates, coupons, refunds), the user
list and roles, the team and the activity log are admins only."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Header, Query, UploadFile, status
from pydantic import BaseModel, Field

from app.core.deps import DB, require_roles
from app.models.catalog import VendorApprovalStatus
from app.models.order import OrderSource, OrderStatus
from app.models.user import ADMIN_ROLES, BACK_OFFICE_ROLES, User, UserRole
from app.schemas.admin import (
    AdminOccasionRead,
    AdminShopRead,
    AdminShopUpdate,
    AdminUserRead,
    CouponCreate,
    CouponRead,
    CouponUpdate,
    FxCurrencyRead,
    FxRateRead,
)
from app.schemas.audit import AuditPage
from app.schemas.bucket import (
    AdminBuilderConfig,
    AdminBuilderSummary,
    BuilderComponentCreate,
    BuilderComponentUpdate,
    BuilderSettingsUpdate,
    BuilderSlotCreate,
    BuilderSlotUpdate,
)
from app.schemas.catalog import (
    AdminCategoryRead,
    AdminCityRead,
    AdminProductDetail,
    OccasionCreate,
    OccasionRead,
    OccasionUpdate,
)
from app.schemas.order import (
    AdminOrderDetail,
    AdminOrderPage,
    ReportedNoteRead,
    StaffNoteCreate,
    StaffNoteRead,
)
from app.schemas.report import CampaignSalesReport
from app.schemas.social_order import (
    AssistedOrderCreate,
    AssistedOrderRead,
    MessageKind,
    WhatsAppMessageRead,
    WhatsAppQueueEntry,
)
from app.schemas.team import TeamMemberAdd, TeamMemberRead, TeamMemberUpdate
from app.schemas.vendor import (
    AdminProductRead,
    AdminVendorApplicationRead,
    VendorApplicationReject,
)
from app.services import (
    admin_order_service,
    audit_service,
    back_office_service,
    builder_admin_service,
    catalog_service,
    note_service,
    report_service,
    social_order_service,
    team_service,
    vendor_application_service,
    whatsapp_bot_service,
)

AdminUser = Annotated[User, require_roles(*BACK_OFFICE_ROLES)]
AdminOnly = Annotated[User, require_roles(*ADMIN_ROLES)]

router = APIRouter(prefix="/admin", tags=["admin"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class PaymentVerify(BaseModel):
    verified: bool


class ProductActiveUpdate(BaseModel):
    is_active: bool


class FxRateOverride(BaseModel):
    quote_currency: str = Field(min_length=3, max_length=3)
    rate: Decimal = Field(gt=0)


# ── Orders ────────────────────────────────────────────────────────────────────

@router.get("/orders", response_model=AdminOrderPage)
async def list_orders(
    admin: AdminUser,
    db: DB,
    status: OrderStatus | None = None,
    q: str | None = Query(  # noqa: B008
        default=None,
        max_length=100,
        description="Order code (as on the receipt, e.g. 3F9A2C1B), any buyer or recipient phone "
        "in any format, buyer name or email, or recipient name",
        examples=["0300 1234567"],
    ),
    placed_from: date | None = Query(default=None, description="First day, Pakistan time"),  # noqa: B008
    placed_to: date | None = Query(default=None, description="Last day (inclusive), Pakistan time"),  # noqa: B008
    offset: int = Query(default=0, ge=0),  # noqa: B008
    limit: int = Query(default=50, ge=1, le=100),  # noqa: B008
) -> AdminOrderPage:
    return await admin_order_service.list_orders(
        db, admin, status=status, q=q, placed_from=placed_from, placed_to=placed_to, offset=offset, limit=limit
    )


@router.get("/orders/{order_id}", response_model=AdminOrderDetail)
async def get_order(order_id: uuid.UUID, admin: AdminUser, db: DB) -> AdminOrderDetail:
    """One order with everything staff need: buyer contact, each recipient's full address and shop,
    payment and receipt, internal notes and a timeline."""
    return await admin_order_service.get_order_detail(db, order_id, admin)


@router.post(
    "/orders/{order_id}/notes", response_model=StaffNoteRead, status_code=status.HTTP_201_CREATED
)
async def add_order_note(
    order_id: uuid.UUID, body: StaffNoteCreate, admin: AdminUser, db: DB
) -> StaffNoteRead:
    """Add an internal note. Never shown to the buyer or recipient; notes can't be edited or deleted."""
    return await admin_order_service.add_staff_note(db, order_id, admin, body.body)


@router.patch("/orders/{order_id}/status", responses={409: {"description": "That status change isn't allowed from the current status"}})
async def update_order_status(
    order_id: uuid.UUID,
    body: OrderStatusUpdate,
    admin: AdminUser,
    db: DB,
) -> dict[str, Any]:
    order = await admin_order_service.set_status(db, admin, order_id, body.status)
    return {"id": str(order.id), "status": order.status}


@router.post("/orders/{order_id}/verify-payment")
async def verify_payment(
    order_id: uuid.UUID,
    body: PaymentVerify,
    admin: AdminUser,
    db: DB,
    background: BackgroundTasks,
) -> dict[str, Any]:
    order = await admin_order_service.verify_payment(db, admin, order_id, body.verified)
    # Orders placed in the WhatsApp bot hear back in the chat (ADR 0013), once committed.
    if notice := whatsapp_bot_service.payment_notice(order, body.verified):
        to, replies = notice
        background.add_task(whatsapp_bot_service.send_payment_notice, order.id, to, replies, body.verified)
    return {"payment_status": order.payments[0].status, "order_status": order.status}


# ── Orders from Instagram / WhatsApp chats (ADR 0009) ─────────────────────────


@router.post("/orders/assisted", response_model=AssistedOrderRead, status_code=status.HTTP_201_CREATED)
async def create_assisted_order(
    body: AssistedOrderCreate,
    admin: AdminUser,
    db: DB,
    idempotency_key: Annotated[str | None, Header(alias="idempotency-key")] = None,
) -> AssistedOrderRead:
    """Place an order for a customer who ordered in an Instagram DM or WhatsApp chat.

    Goes through normal checkout: same prices, city availability, cutoffs and
    coupons. Email is optional. 409 when this buyer already has a live order
    to the same recipient that day (resend with `allow_duplicate: true`).
    COD is refused for surprise gifts. The response includes the WhatsApp
    messages to send, starting with the order summary and its confirm link.
    """
    return await social_order_service.create_assisted_order(db, admin, body, idempotency_key)


@router.get("/orders/{order_id}/whatsapp", response_model=list[WhatsAppMessageRead])
async def order_whatsapp_messages(order_id: uuid.UUID, _admin: AdminUser, db: DB) -> list[WhatsAppMessageRead]:
    """Every WhatsApp message for this order as a wa.me link, with which are due and which were sent."""
    return await social_order_service.order_messages(db, order_id)


@router.post("/orders/{order_id}/whatsapp/{kind}/sent", response_model=WhatsAppMessageRead)
async def mark_whatsapp_sent(
    order_id: uuid.UUID, kind: MessageKind, admin: AdminUser, db: DB
) -> WhatsAppMessageRead:
    """Record that this message was sent by hand, so it leaves the queue. Repeats are harmless."""
    return await social_order_service.mark_sent(db, admin, order_id, kind)


@router.get("/whatsapp/queue", response_model=list[WhatsAppQueueEntry])
async def whatsapp_queue(
    _admin: AdminUser, db: DB, source: OrderSource | None = None
) -> list[WhatsAppQueueEntry]:
    """Messages to send: every WhatsApp message due on open orders from the last 30 days, oldest first."""
    return await social_order_service.queue(db, source)


@router.get("/reports/campaigns", response_model=CampaignSalesReport)
async def campaign_sales_report(
    _admin: AdminUser, db: DB, days: Annotated[int, Query(ge=1, le=365)] = 30
) -> CampaignSalesReport:
    """Sales by channel and reel/campaign over the last `days` days. "Paid" means the
    order moved past payment; revenue counts only those. Cancelled/refunded excluded."""
    return await report_service.campaign_sales(db, days)


# ── Card note reports (ADR 0010) ──────────────────────────────────────────────

@router.get("/note-reports", response_model=list[ReportedNoteRead])
async def list_note_reports(
    _admin: AdminUser,
    db: DB,
    status: Annotated[str, Query(pattern="^(open|all)$")] = "open",
) -> list[ReportedNoteRead]:
    """Reported voice/video notes, most recently reported first. `status=open` (default)
    is the review queue; `all` includes notes already handled."""
    return await note_service.list_reported_notes(db, status)


@router.post("/note-reports/{item_id}/disable", status_code=status.HTTP_204_NO_CONTENT)
async def disable_reported_note(item_id: uuid.UUID, admin: AdminUser, db: DB) -> None:
    """Take the note down: the card's QR link stops playing it. The recording is kept
    as evidence. Closes the open reports as `note_disabled`."""
    await note_service.resolve_reports(db, admin, item_id, disable=True)


@router.post("/note-reports/{item_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
async def dismiss_note_reports(item_id: uuid.UUID, admin: AdminUser, db: DB) -> None:
    """Nothing wrong with the note: close its open reports as `dismissed`."""
    await note_service.resolve_reports(db, admin, item_id, disable=False)


@router.post("/note-reports/{item_id}/restore", status_code=status.HTTP_204_NO_CONTENT)
async def restore_reported_note(item_id: uuid.UUID, admin: AdminUser, db: DB) -> None:
    """Undo a take-down: the QR link plays the note again."""
    await note_service.restore_note(db, admin, item_id)


# ── Vendor applications ───────────────────────────────────────────────────────

@router.get("/vendor-applications", response_model=list[AdminVendorApplicationRead])
async def list_vendor_applications(
    _admin: AdminUser,
    db: DB,
    status: VendorApprovalStatus | None = None,
) -> list[AdminVendorApplicationRead]:
    """Shop applications, newest first. Filter with `status=pending` for the review queue."""
    return await vendor_application_service.list_applications(db, status)


@router.post("/vendor-applications/{vendor_id}/approve", response_model=AdminVendorApplicationRead)
async def approve_vendor_application(
    vendor_id: uuid.UUID, admin: AdminUser, db: DB
) -> AdminVendorApplicationRead:
    """Open the shop and give its owner the vendor role."""
    return await vendor_application_service.approve(db, admin, vendor_id)


@router.post("/vendor-applications/{vendor_id}/reject", response_model=AdminVendorApplicationRead)
async def reject_vendor_application(
    vendor_id: uuid.UUID, body: VendorApplicationReject, admin: AdminUser, db: DB
) -> AdminVendorApplicationRead:
    """Turn the application down; the note is shown to the applicant, who may apply again."""
    return await vendor_application_service.reject(db, admin, vendor_id, body.note)


# ── Products ──────────────────────────────────────────────────────────────────

@router.get("/products", response_model=list[AdminProductRead])
async def list_products(
    _admin: AdminUser,
    db: DB,
    is_active: bool | None = None,
    q: str | None = Query(default=None, max_length=100, examples=["roses"]),  # noqa: B008
    vendor_id: uuid.UUID | None = None,
) -> list[AdminProductRead]:
    """Every product, hidden ones included. `is_active=false` lists what is waiting to be published;
    `q` matches the name or URL name."""
    products = await catalog_service.list_admin_products(db, is_active, q=q, vendor_id=vendor_id)
    return [
        AdminProductRead(
            id=p.id, name=p.name, slug=p.slug, vendor_name=p.vendor.name,
            base_price_pkr=p.base_price_pkr, is_active=p.is_active,
            created_at=p.created_at, updated_at=p.updated_at,
            image_url=next((i.url for i in p.images if i.is_primary), p.images[0].url if p.images else None),
        )
        for p in products
    ]


@router.get("/products/{product_id}", response_model=AdminProductDetail)
async def get_product(product_id: uuid.UUID, _admin: AdminUser, db: DB) -> AdminProductDetail:
    """One product for the editor, hidden or live, with its occasions."""
    return AdminProductDetail.model_validate(await catalog_service.get_admin_product(db, product_id))


@router.patch("/products/{product_id}/active")
async def set_product_active(
    product_id: uuid.UUID,
    body: ProductActiveUpdate,
    admin: AdminUser,
    db: DB,
) -> dict[str, Any]:
    product = await catalog_service.set_product_active(db, product_id, body.is_active, admin)
    return {"id": str(product.id), "is_active": product.is_active}


# ── Cities & categories ──────────────────────────────────────────────────────
# Create and edit go through /cities and /categories (staff only there too); these
# add what the back office needs on top: switched-off rows, usage, and delete.

@router.get("/cities", response_model=list[AdminCityRead])
async def list_cities(_admin: AdminUser, db: DB) -> list[AdminCityRead]:
    """Every city, switched-off ones too, with how many shops, products and deliveries use it."""
    return await catalog_service.list_admin_cities(db)


@router.delete(
    "/cities/{city_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"description": "Still used by a shop, product or delivery; switch it off instead"}},
)
async def delete_city(city_id: uuid.UUID, admin: AdminUser, db: DB) -> None:
    await catalog_service.delete_city(db, city_id, admin)


@router.get("/categories", response_model=list[AdminCategoryRead])
async def list_categories(_admin: AdminUser, db: DB) -> list[AdminCategoryRead]:
    """Every category, flat, switched-off ones too, with product and subcategory counts."""
    return await catalog_service.list_admin_categories(db)


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"description": "Still has products or subcategories; switch it off instead"}},
)
async def delete_category(category_id: uuid.UUID, admin: AdminUser, db: DB) -> None:
    await catalog_service.delete_category(db, category_id, admin)


# ── Build-your-own builders (ADR 0014) ──────────────────────────────────────

@router.get("/builders", response_model=list[AdminBuilderSummary])
async def list_builders(_admin: AdminUser, db: DB) -> list[AdminBuilderSummary]:
    """Every product set up as a builder, hidden ones included, with how many items buyers can add."""
    return await builder_admin_service.list_for_admin(db)


@router.get("/products/{product_id}/builder", response_model=AdminBuilderConfig)
async def get_builder_config(product_id: uuid.UUID, _admin: AdminUser, db: DB) -> AdminBuilderConfig:
    """The product's builder settings and items (an ordinary product has `builder_kind` null)."""
    return await builder_admin_service.get_config(db, product_id)


@router.put("/products/{product_id}/builder", response_model=AdminBuilderConfig)
async def update_builder_settings(
    product_id: uuid.UUID, body: BuilderSettingsUpdate, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Turn a product into a hamper or bouquet builder (or back), and set how many items it holds."""
    return await builder_admin_service.update_settings(db, admin, product_id, body)


@router.post(
    "/products/{product_id}/builder/components",
    response_model=AdminBuilderConfig,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Not a builder yet, another shop's product that isn't delivered in the builder's city, or already added"}},
)
async def add_builder_component(
    product_id: uuid.UUID, body: BuilderComponentCreate, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Let buyers put this product in the builder. It must be from the builder's own shop."""
    return await builder_admin_service.add_component(db, admin, product_id, body)


@router.patch("/products/{product_id}/builder/components/{component_id}", response_model=AdminBuilderConfig)
async def update_builder_component(
    product_id: uuid.UUID, component_id: uuid.UUID, body: BuilderComponentUpdate, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Change an item's role, most allowed, position in the list, or switch it off."""
    return await builder_admin_service.update_component(db, admin, product_id, component_id, body)


@router.delete("/products/{product_id}/builder/components/{component_id}", response_model=AdminBuilderConfig)
async def remove_builder_component(
    product_id: uuid.UUID, component_id: uuid.UUID, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Take the item out. Buckets already in carts keep their copy of it."""
    return await builder_admin_service.remove_component(db, admin, product_id, component_id)


# ── Builder slots, artwork and cutouts (ADR 0016) ───────────────────────────

ArtLayer = Literal["back", "front"]


@router.post(
    "/products/{product_id}/builder/slots",
    response_model=AdminBuilderConfig,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Not a builder yet, or the preset item doesn't fit the slot"}},
)
async def add_builder_slot(
    product_id: uuid.UUID, body: BuilderSlotCreate, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Add a place in the container. With any slot defined, items snap into slots
    instead of being placed freely. A preset item makes the builder a deal."""
    return await builder_admin_service.add_slot(db, admin, product_id, body)


@router.patch(
    "/products/{product_id}/builder/slots/{slot_id}",
    response_model=AdminBuilderConfig,
    responses={409: {"description": "The preset item isn't in this builder or doesn't fit"}},
)
async def update_builder_slot(
    product_id: uuid.UUID, slot_id: uuid.UUID, body: BuilderSlotUpdate, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Move or resize a slot, or change what it starts with. Open buckets follow at once."""
    return await builder_admin_service.update_slot(db, admin, product_id, slot_id, body)


@router.delete("/products/{product_id}/builder/slots/{slot_id}", response_model=AdminBuilderConfig)
async def remove_builder_slot(
    product_id: uuid.UUID, slot_id: uuid.UUID, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Remove a slot. Items sitting in it in open buckets move to another place that fits."""
    return await builder_admin_service.remove_slot(db, admin, product_id, slot_id)


@router.post(
    "/products/{product_id}/builder/art/{layer}",
    response_model=AdminBuilderConfig,
    responses={415: {"description": "Not an image, or the front layer isn't a transparent PNG/WebP"}},
)
async def upload_builder_art(
    product_id: uuid.UUID, layer: ArtLayer, file: UploadFile, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Upload the container picture (max 10 MB, square). `back` sits behind the items;
    `front` is the rim drawn over them and must be a transparent PNG or WebP."""
    return await builder_admin_service.upload_art(db, admin, product_id, layer, file)


@router.delete("/products/{product_id}/builder/art/{layer}", response_model=AdminBuilderConfig)
async def remove_builder_art(
    product_id: uuid.UUID, layer: ArtLayer, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Go back to the built-in drawing for this layer."""
    return await builder_admin_service.remove_art(db, admin, product_id, layer)


@router.post(
    "/products/{product_id}/builder/components/{component_id}/cutout",
    response_model=AdminBuilderConfig,
    responses={415: {"description": "Not a transparent PNG or WebP"}},
)
async def upload_builder_cutout(
    product_id: uuid.UUID, component_id: uuid.UUID, file: UploadFile, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Upload the item with its background removed (transparent PNG/WebP, max 10 MB)."""
    return await builder_admin_service.upload_cutout(db, admin, product_id, component_id, file)


@router.post(
    "/products/{product_id}/builder/components/{component_id}/cutout/generate",
    response_model=AdminBuilderConfig,
    responses={409: {"description": "Automatic cutouts are off, or the product has no photo"}},
)
async def generate_builder_cutout(
    product_id: uuid.UUID, component_id: uuid.UUID, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Queue automatic background removal of the item's main photo. `cutout_status`
    goes `pending`, then `ready` or `failed` within about a minute."""
    return await builder_admin_service.request_cutout(db, admin, product_id, component_id)


@router.delete("/products/{product_id}/builder/components/{component_id}/cutout", response_model=AdminBuilderConfig)
async def remove_builder_cutout(
    product_id: uuid.UUID, component_id: uuid.UUID, admin: AdminUser, db: DB
) -> AdminBuilderConfig:
    """Drop the cutout; the item is drawn as a photo tile again."""
    return await builder_admin_service.remove_cutout(db, admin, product_id, component_id)


# ── Exchange rates ───────────────────────────────────────────────────────────

@router.get("/fx-rates", response_model=list[FxCurrencyRead])
async def list_fx_rates(_admin: AdminUser, db: DB) -> list[FxCurrencyRead]:
    """Each currency buyers can pay in, with its automatic and manual rate and which one is charged."""
    return await back_office_service.list_fx(db)


@router.post("/fx-rates/override", response_model=FxRateRead)
async def override_fx_rate(body: FxRateOverride, admin: AdminOnly, db: DB) -> FxRateRead:
    """Fix a currency's rate by hand; it wins over the automatic one until cleared."""
    return FxRateRead.model_validate(await back_office_service.override_fx(db, admin, body.quote_currency, body.rate))


@router.delete("/fx-rates/override/{quote_currency}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_fx_override(quote_currency: str, admin: AdminOnly, db: DB) -> None:
    """Drop the manual rate and charge the automatic one again."""
    await back_office_service.clear_fx_override(db, admin, quote_currency)


# ── Coupons ───────────────────────────────────────────────────────────────────

@router.get("/coupons", response_model=list[CouponRead])
async def list_coupons(
    _admin: AdminUser, db: DB, q: str | None = Query(default=None, max_length=50)  # noqa: B008
) -> list[CouponRead]:
    """Newest first; `q` matches part of the code."""
    return await back_office_service.list_coupons(db, q)


@router.post(
    "/coupons", response_model=CouponRead, status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "That code is taken"}},
)
async def create_coupon(body: CouponCreate, admin: AdminOnly, db: DB) -> CouponRead:
    return await back_office_service.create_coupon(db, admin, body)


@router.patch("/coupons/{coupon_id}", response_model=CouponRead)
async def update_coupon(coupon_id: uuid.UUID, body: CouponUpdate, admin: AdminOnly, db: DB) -> CouponRead:
    """Change the amount, limits or dates; null removes a limit or date."""
    return await back_office_service.update_coupon(db, admin, coupon_id, body)


@router.patch("/coupons/{coupon_id}/active", response_model=CouponRead)
async def set_coupon_active(coupon_id: uuid.UUID, body: ProductActiveUpdate, admin: AdminOnly, db: DB) -> CouponRead:
    return await back_office_service.set_coupon_active(db, admin, coupon_id, body.is_active)


# ── Users ─────────────────────────────────────────────────────────────────────

@router.get("/users", response_model=list[AdminUserRead])
async def list_users(
    _admin: AdminOnly,
    db: DB,
    q: str | None = Query(default=None, max_length=100, description="Part of the email, name or phone"),  # noqa: B008
    role: UserRole | None = None,
    limit: int = Query(default=50, ge=1, le=200),  # noqa: B008
) -> list[AdminUserRead]:
    return await back_office_service.list_users(db, q=q, role=role, limit=limit)


@router.patch(
    "/users/{user_id}/role", response_model=AdminUserRead,
    responses={
        403: {"description": "Admins only; only a super admin sets or changes admins"},
        409: {"description": "Would leave no active super admin"},
        422: {"description": "Your own role"},
    },
)
async def update_user_role(user_id: uuid.UUID, role: UserRole, admin: AdminOnly, db: DB) -> AdminUserRead:
    return await back_office_service.change_role(db, admin, user_id, role)


# ── Occasions ─────────────────────────────────────────────────────────────────

@router.get("/occasions", response_model=list[AdminOccasionRead])
async def list_occasions(_admin: AdminUser, db: DB) -> list[AdminOccasionRead]:
    """Every occasion, switched-off ones too, with how many products are on its page."""
    return await back_office_service.list_occasions(db)


@router.post(
    "/occasions", response_model=OccasionRead, status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "URL name taken"}},
)
async def create_occasion(body: OccasionCreate, admin: AdminUser, db: DB) -> OccasionRead:
    return OccasionRead.model_validate(await back_office_service.create_occasion(db, admin, body))


@router.patch("/occasions/{occasion_id}", response_model=OccasionRead)
async def update_occasion(occasion_id: uuid.UUID, body: OccasionUpdate, admin: AdminUser, db: DB) -> OccasionRead:
    """Null removes the Urdu name, banner or a date."""
    return OccasionRead.model_validate(await back_office_service.update_occasion(db, admin, occasion_id, body))


# ── Shops ─────────────────────────────────────────────────────────────────────

@router.get("/vendors", response_model=list[AdminShopRead])
async def list_shops(
    _admin: AdminUser, db: DB, q: str | None = Query(default=None, max_length=100)  # noqa: B008
) -> list[AdminShopRead]:
    """Approved shops, open and closed (applications are under /vendor-applications)."""
    return await back_office_service.list_shops(db, q)


@router.patch("/vendors/{vendor_id}", response_model=AdminShopRead)
async def update_shop(vendor_id: uuid.UUID, body: AdminShopUpdate, admin: AdminUser, db: DB) -> AdminShopRead:
    """Edit a shop or close it; closing takes all its products off sale until reopened."""
    return await back_office_service.update_shop(db, admin, vendor_id, body)


# ── Team (admins only) ────────────────────────────────────────────────────────

@router.get("/team", response_model=list[TeamMemberRead])
async def list_team(_admin: AdminOnly, db: DB) -> list[TeamMemberRead]:
    """Everyone with back-office access, including deactivated accounts."""
    return await team_service.list_team(db)


@router.post(
    "/team",
    response_model=TeamMemberRead,
    responses={404: {"description": "No account with that email"}, 409: {"description": "Account can't be added yet"}},
)
async def add_team_member(body: TeamMemberAdd, admin: AdminOnly, db: DB) -> TeamMemberRead:
    """Give an existing, verified account staff or admin access."""
    return await team_service.add_member(db, admin, body)


@router.patch(
    "/team/{user_id}",
    response_model=TeamMemberRead,
    responses={409: {"description": "Would change your own access or leave no active admin"}},
)
async def update_team_member(user_id: uuid.UUID, body: TeamMemberUpdate, admin: AdminOnly, db: DB) -> TeamMemberRead:
    """Change a member's role (`customer` removes them from the team) or (de)activate their account."""
    return await team_service.update_member(db, admin, user_id, body)


# ── Audit log ─────────────────────────────────────────────────────────────────

@router.get("/audit-log", response_model=AuditPage)
async def list_audit_log(
    _admin: AdminOnly,
    db: DB,
    entity: str | None = Query(default=None, examples=["order"]),  # noqa: B008
    entity_id: str | None = Query(default=None, max_length=255),  # noqa: B008
    actor_user_id: uuid.UUID | None = None,
    action: str | None = Query(  # noqa: B008
        default=None, max_length=100, description="Action or prefix, e.g. `payment.` or `product.updated`"
    ),
    offset: int = Query(default=0, ge=0),  # noqa: B008
    limit: int = Query(default=50, ge=1, le=100),  # noqa: B008
) -> AuditPage:
    """Who changed what in the back office, newest first. Admins only: it shows every staff
    member's actions and IP addresses."""
    return await audit_service.search(
        db, entity=entity, entity_id=entity_id, actor_user_id=actor_user_id, action=action, offset=offset, limit=limit
    )
