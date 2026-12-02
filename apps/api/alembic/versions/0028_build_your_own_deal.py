"""add Bouquet Bar's build-your-own deal, with items cut from the shop's photos

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-02

Data only. Adds a builder of the new "deal" kind (gifts arranged on the shop counter,
ADR 0016): seven places and twelve items. Ten items use cut-outs made from the shop's
own photos (apps/web/public/builder/deal); two use drawings until a photo exists.

EVERY PRICE HERE IS A PLACEHOLDER so the builder can be tested. The shop fills in the
real ones in its price sheet; change them in the admin, or in a later migration.

It does nothing without the bouquet-bar vendor and the Lahore city, or when the
builder already exists, and it never changes a product that is already there.
"""

import json
import uuid

import sqlalchemy as sa

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None

VENDOR = "bouquet-bar"
CITY = "lahore"
BUILDER_SLUG = "build-your-own-deal"
PAISA = 100
NOTE = "Part of Build Your Own Deal."

# (slug, name, placeholder price in rupees, role, size, cutout, most per deal)
ITEMS = [
    ("deal-pink-heart-balloons", "Pink Heart Balloons (set of 3)", 1500, "balloons", "l", "/builder/deal/pink-heart-balloons.webp", 2),
    ("deal-red-heart-balloons", "Red Heart Balloons (pair)", 1200, "balloons", "l", "/builder/deal/red-heart-balloons.webp", 2),
    ("deal-pink-balloon-bunch", "Pink & White Balloon Bunch", 1500, "balloons", "l", "/builder/deal/pink-balloon-bunch.webp", 2),
    ("deal-balloon-tower", "Balloon Tower", 2500, "balloons", "l", "/builder/deal/balloon-tower.webp", 2),
    ("deal-pink-rose-hat-box", "Pink Rose Hat Box", 4000, "flowers", "m", "/builder/deal/pink-rose-hat-box.webp", 1),
    ("deal-hundred-rose-bouquet", "100 Rose Bouquet", 18000, "flowers", "l", "/builder/deal/hundred-rose-bouquet.webp", 1),
    ("deal-sunflower-bunch", "Sunflower Bunch", 2500, "flowers", "m", "/builder/deal/sunflower-bunch.webp", 1),
    ("deal-cake-gift-box", "Cake in a Gift Box", 3000, "cake", "m", "/builder/deal/cake-gift-box.webp", 1),
    ("deal-pink-teddy", "Pink Teddy", 3500, "toy", "l", "/builder/deal/pink-teddy.webp", 1),
    ("deal-small-teddy", "Small Teddy", 1500, "toy", "m", "/builder/teddy.svg", 1),
    ("deal-ferrero-heart-box", "Ferrero Heart Box", 2500, "treat", "s", "/builder/deal/ferrero-heart-box.webp", 2),
    ("deal-chocolate-box", "Chocolate Box", 1500, "treat", "s", "/builder/chocolate-box.svg", 2),
]

# (label, x, y, size, z, role): balloons float behind, the rest stands on the counter.
SLOTS = [
    ("Balloons left", 0.22, 0.5, "l", 1, "balloons"),
    ("Balloons right", 0.78, 0.5, "l", 1, "balloons"),
    ("Flowers", 0.22, 0.88, "l", 3, "flowers"),
    ("Soft toy", 0.8, 0.9, "l", 4, "toy"),
    ("Cake", 0.5, 0.9, "m", 5, "cake"),
    ("Treat left", 0.35, 0.95, "s", 6, "treat"),
    ("Treat right", 0.66, 0.95, "s", 6, "treat"),
]


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    vendor_id = scalar("SELECT id FROM vendors WHERE slug = :s", s=VENDOR)
    city_id = scalar("SELECT id FROM cities WHERE slug = :s", s=CITY)
    if vendor_id is None or city_id is None or scalar("SELECT 1 FROM products WHERE slug = :s", s=BUILDER_SLUG):
        return
    category = scalar("SELECT id FROM categories WHERE slug = 'combo-gifts'")

    def add_product(slug: str, name: str, rupees: int, description: str, image: str, **builder: object) -> uuid.UUID:
        product_id = uuid.uuid4()
        db.execute(
            sa.text(
                "INSERT INTO products (id, vendor_id, category_id, name, slug, description, base_price_pkr, "
                "builder_kind, builder_min_items, builder_max_items, created_at, updated_at) VALUES "
                "(:id, :vendor, :category, :name, :slug, :description, :price, :kind, :min, :max, now(), now())"
            ),
            {
                "id": product_id, "vendor": vendor_id, "name": name, "slug": slug,
                # Only the builder itself is filed under a category; its items stay out of category pages.
                "category": category if builder else None,
                "description": description, "price": rupees * PAISA,
                "kind": builder.get("kind"), "min": builder.get("min"), "max": builder.get("max"),
            },
        )
        db.execute(
            sa.text(
                "INSERT INTO product_images (id, product_id, url, alt_text, sort_order, is_primary) "
                "VALUES (:id, :product, :url, :alt, 0, true)"
            ),
            {"id": uuid.uuid4(), "product": product_id, "url": image, "alt": name},
        )
        db.execute(
            sa.text(
                "INSERT INTO product_cities (id, product_id, city_id, delivery_fee_pkr, lead_time_hours) "
                "VALUES (:id, :product, :city, 100000, 24)"
            ),
            {"id": uuid.uuid4(), "product": product_id, "city": city_id},
        )
        return product_id

    builder_id = add_product(
        BUILDER_SLUG, "Build Your Own Deal", 500,
        "Put your own deal together on our counter: pick the flowers, a cake, balloons, a soft toy and treats, "
        "and see it come together before you order.",
        "/catalog/products/pink-birthday-deal-with-teddy.jpg",
        kind="deal", min=2, max=len(SLOTS),
    )
    for order, (slug, name, rupees, role, size, cutout, max_qty) in enumerate(ITEMS):
        item_id = scalar("SELECT id FROM products WHERE slug = :s", s=slug) or add_product(slug, name, rupees, NOTE, cutout)
        db.execute(
            sa.text(
                "INSERT INTO builder_components (id, builder_product_id, component_product_id, role, max_qty, "
                "sort_order, size, cutout_url, cutout_source, cutout_status) VALUES "
                "(:id, :builder, :item, :role, :max_qty, :order, :size, :cutout, 'manual', 'ready')"
            ),
            {
                "id": uuid.uuid4(), "builder": builder_id, "item": item_id, "role": role, "max_qty": max_qty,
                "order": order, "size": size, "cutout": cutout,
            },
        )
    for order, (label, x, y, size, z, role) in enumerate(SLOTS):
        db.execute(
            sa.text(
                "INSERT INTO builder_slots (id, builder_product_id, label, x, y, size, z, accepts_roles, sort_order) "
                "VALUES (:id, :builder, :label, :x, :y, :size, :z, CAST(:roles AS JSONB), :order)"
            ),
            {
                "id": uuid.uuid4(), "builder": builder_id, "label": label, "x": x, "y": y, "size": size, "z": z,
                "roles": json.dumps([role]), "order": order,
            },
        )


def downgrade() -> None:
    # Data only, and prices or places may have been edited since: leave it in place.
    pass
