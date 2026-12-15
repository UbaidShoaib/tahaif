import uuid
from datetime import date

from pydantic import BaseModel, Field

from app.core.phone import OptionalTypedPhone


class CartItemAdd(BaseModel):
    product_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    qty: int = Field(default=1, ge=1, le=10)
    delivery_date: date | None = None
    greeting_message: str | None = Field(default=None, max_length=500)
    recipient_name: str | None = Field(default=None, max_length=255)
    recipient_phone: OptionalTypedPhone = Field(default=None, max_length=30)


class CartItemUpdate(BaseModel):
    qty: int = Field(ge=0, le=10)
    delivery_date: date | None = None
    greeting_message: str | None = Field(default=None, max_length=500)
    recipient_name: str | None = Field(default=None, max_length=255)
    recipient_phone: OptionalTypedPhone = Field(default=None, max_length=30)


class CartItemRead(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_slug: str
    product_image: str | None
    variant_id: uuid.UUID | None
    variant_name: str | None
    qty: int
    unit_price_pkr: int
    line_total_pkr: int
    delivery_date: date | None
    greeting_message: str | None
    recipient_name: str | None
    recipient_phone: str | None
    bucket_contents: list[str] = Field(
        default_factory=list,
        description="What is inside a build-your-own line, one entry per item; empty for an ordinary product",
        examples=[["1 × Pink Lily Bouquet", "2 × Heart Balloons"]],
    )


class CartRead(BaseModel):
    id: uuid.UUID | None
    item_count: int
    subtotal_pkr: int
    items: list[CartItemRead]
    guest_token: str | None = Field(
        default=None,
        description="Guest carts only: send back as the X-Cart-Token header on cart and checkout calls. "
        "Absent for signed-in carts (a guest cart sent with a signed-in request is merged into it).",
    )
