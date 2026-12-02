"""add every item that could be cut cleanly from the shop's photos to the deal builder

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-02

Data only. Build Your Own Deal (0028) gets 34 more items. Nine are products the shop
already sells and has priced (balloon boxes, the cash bouquet, ...): the builder reuses
those products, so their price stays in one place. The other 25 are new items whose
PRICE IS A PLACEHOLDER for testing, like the ones in 0028.

Several treats are bouquets and hampers, too big for a small place, so the left treat
place becomes a large one. Does nothing without the builder, and skips any item the
builder already has.
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

BUILDER_SLUG = "build-your-own-deal"
PAISA = 100
NOTE = "Part of Build Your Own Deal."
ART = "/builder/deal/"

# Products already in the catalogue: (slug, role, size, cutout).
EXISTING = [
    ("happy-birthday-balloon-box-pink", "flowers", "l", "balloon-box-happy-birthday"),
    ("sorry-balloon-box-black-gold", "flowers", "l", "balloon-box-sorry"),
    ("get-well-soon-balloon-box-purple", "flowers", "l", "balloon-box-get-well-soon"),
    ("congratulations-balloon-box-blue", "flowers", "l", "balloon-box-congratulations"),
    ("balloon-tower-flower-box", "flowers", "l", "balloon-tower-flower-box"),
    ("cash-bouquet", "flowers", "l", "cash-bouquet"),
    ("welcome-flower-tray", "flowers", "l", "welcome-flower-tray"),
    ("chocolate-bouquet-red", "treat", "l", "kitkat-bouquet"),
    ("chocolate-teddy-hamper-red", "treat", "l", "chocolate-teddy-hamper"),
]

# New items: (slug, name, placeholder price in rupees, role, size, cutout, most per deal).
NEW = [
    ("deal-peach-rose-bouquet", "Peach Rose Bouquet", 4500, "flowers", "m", "peach-rose-bouquet", 1),
    ("deal-pink-lily-bouquet", "Pink Lily Bouquet", 8000, "flowers", "l", "pink-lily-bouquet", 1),
    ("deal-red-rose-hat-box", "Red Rose Hat Box", 6000, "flowers", "m", "red-rose-hat-box", 1),
    ("deal-red-rose-bouquet", "Red Rose Bouquet (Black Wrap)", 5000, "flowers", "m", "red-rose-bouquet", 1),
    ("deal-love-rose-bouquet", "Love Rose Bouquet", 5500, "flowers", "m", "love-rose-bouquet", 1),
    ("deal-white-rose-bouquet", "White Rose Bouquet (Black Wrap)", 5500, "flowers", "m", "white-rose-bouquet", 1),
    ("deal-newspaper-bouquet", "Newspaper Wrap Bouquet", 4500, "flowers", "m", "newspaper-bouquet", 1),
    ("deal-white-flower-box", "White Flower Box with Teddy", 5000, "flowers", "m", "white-flower-box", 1),
    ("deal-balloon-box-black-love", "Love Balloon Box (Black)", 7000, "flowers", "l", "balloon-box-black-love", 1),
    ("deal-large-red-heart-balloons", "Large Red Heart Balloons (pair)", 1500, "balloons", "l", "large-red-heart-balloons", 2),
    ("deal-red-black-balloon-tower", "Red & Black Balloon Tower", 2500, "balloons", "l", "red-black-balloon-tower", 2),
    ("deal-black-silver-balloon-bunch", "Black & Silver Balloon Bunch", 1500, "balloons", "l", "black-silver-balloon-bunch", 2),
    ("deal-black-heart-balloons", "Black Heart Balloons (pair)", 1500, "balloons", "l", "black-heart-balloons", 2),
    ("deal-magenta-heart-balloons", "Magenta Heart Balloons (pair)", 1500, "balloons", "l", "magenta-heart-balloons", 2),
    ("deal-pink-hearts-confetti-balloons", "Pink Hearts & Confetti Balloons", 2500, "balloons", "l", "pink-hearts-confetti-balloons", 2),
    ("deal-cake-coral-box", "Cake in a Coral Gift Box", 3000, "cake", "m", "cake-coral-box", 1),
    ("deal-pink-cake-clear-box", "Pink Cake in a Clear Box", 3500, "cake", "m", "pink-cake-clear-box", 1),
    ("deal-cake-black-box", "Cake in a Black Gift Box", 3000, "cake", "m", "cake-black-box", 1),
    ("deal-kitty-cake", "Kitty Theme Cake", 4500, "cake", "m", "kitty-cake", 1),
    ("deal-pink-teddy-sitting", "Pink Teddy (Sitting)", 3500, "toy", "l", "pink-teddy-sitting", 1),
    ("deal-soft-toy-bouquet", "Soft Toy Bouquet", 12000, "toy", "l", "soft-toy-bouquet", 1),
    ("deal-snack-bouquet", "Snack & Chocolate Bouquet", 5000, "treat", "l", "snack-bouquet", 1),
    ("deal-chocolate-basket", "Chocolate Basket", 4500, "treat", "l", "chocolate-basket", 1),
    ("deal-mars-chocolate-bouquet", "Mars Chocolate Bouquet", 5000, "treat", "l", "mars-chocolate-bouquet", 1),
    ("deal-snack-hamper", "Snack Hamper with Teddy", 6000, "treat", "l", "snack-hamper", 1),
]


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    builder_id = scalar("SELECT id FROM products WHERE slug = :s AND builder_kind = 'deal'", s=BUILDER_SLUG)
    if builder_id is None:
        return
    vendor_id = scalar("SELECT vendor_id FROM products WHERE id = :id", id=builder_id)
    order = db.execute(
        sa.text("SELECT COALESCE(MAX(sort_order), 0) FROM builder_components WHERE builder_product_id = :id"),
        {"id": builder_id},
    ).scalar_one()

    def attach(item_id: object, role: str, size: str, cutout: str, max_qty: int) -> None:
        nonlocal order
        if scalar(
            "SELECT 1 FROM builder_components WHERE builder_product_id = :b AND component_product_id = :i",
            b=builder_id, i=item_id,
        ):
            return
        order += 1
        db.execute(
            sa.text(
                "INSERT INTO builder_components (id, builder_product_id, component_product_id, role, max_qty, "
                "sort_order, size, cutout_url, cutout_source, cutout_status) VALUES "
                "(:id, :builder, :item, :role, :max_qty, :order, :size, :cutout, 'manual', 'ready')"
            ),
            {
                "id": uuid.uuid4(), "builder": builder_id, "item": item_id, "role": role, "max_qty": max_qty,
                "order": order, "size": size, "cutout": f"{ART}{cutout}.webp",
            },
        )

    for slug, role, size, cutout in EXISTING:
        item_id = scalar("SELECT id FROM products WHERE slug = :s", s=slug)
        if item_id is not None:
            attach(item_id, role, size, cutout, 1)

    for slug, name, rupees, role, size, cutout, max_qty in NEW:
        item_id = scalar("SELECT id FROM products WHERE slug = :s", s=slug)
        if item_id is None:
            item_id = uuid.uuid4()
            db.execute(
                sa.text(
                    "INSERT INTO products (id, vendor_id, name, slug, description, base_price_pkr, created_at, updated_at) "
                    "VALUES (:id, :vendor, :name, :slug, :description, :price, now(), now())"
                ),
                {"id": item_id, "vendor": vendor_id, "name": name, "slug": slug, "description": NOTE, "price": rupees * PAISA},
            )
            db.execute(
                sa.text(
                    "INSERT INTO product_images (id, product_id, url, alt_text, sort_order, is_primary) "
                    "VALUES (:id, :product, :url, :alt, 0, true)"
                ),
                {"id": uuid.uuid4(), "product": item_id, "url": f"{ART}{cutout}.webp", "alt": name},
            )
            db.execute(
                sa.text(
                    "INSERT INTO product_cities (id, product_id, city_id, delivery_fee_pkr, lead_time_hours) "
                    "SELECT :id, :product, city_id, delivery_fee_pkr, lead_time_hours FROM product_cities "
                    "WHERE product_id = :builder LIMIT 1"
                ),
                {"id": uuid.uuid4(), "product": item_id, "builder": builder_id},
            )
        attach(item_id, role, size, cutout, max_qty)

    # Bouquets and hampers of treats need room: the left treat place becomes a large one.
    db.execute(
        sa.text(
            "UPDATE builder_slots SET size = 'l', label = 'Treats', x = 0.37, y = 0.97 "
            "WHERE builder_product_id = :id AND label = 'Treat left' AND size = 's'"
        ),
        {"id": builder_id},
    )


def downgrade() -> None:
    # Data only, and prices or places may have been edited since: leave it in place.
    pass
