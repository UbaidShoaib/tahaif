"""give the sample build-your-own hamper its places and item artwork

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-02

Data only. The sample hamper shipped before slot layouts existed (ADR 0016), so it
still used free placement. This gives it eight places in the basket, sizes its six
items and points them at the drawn cutouts served by the storefront
(apps/web/public/builder). It does nothing where the sample hamper is absent, where
it already has places, or for an item that already has its own cutout, so a layout
or artwork set up in the admin is never overwritten.
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

BUILDER_SLUG = "sample-build-your-own-hamper"

# (label, x, y, size, z, rotation): where an item stands, back row first.
SLOTS = [
    ("Back left", 0.37, 0.57, "l", 1, -3.0),
    ("Back right", 0.63, 0.57, "l", 1, 3.0),
    ("Left", 0.2, 0.62, "m", 2, -5.0),
    ("Right", 0.8, 0.62, "m", 2, 5.0),
    ("Front left", 0.4, 0.68, "m", 4, 0.0),
    ("Front right", 0.6, 0.68, "m", 4, 0.0),
    ("Left corner", 0.26, 0.665, "s", 5, -6.0),
    ("Right corner", 0.74, 0.665, "s", 5, 6.0),
]

# Item name -> (size, cutout).
ITEMS = {
    "SAMPLE Dark Chocolate Box": ("m", "/builder/chocolate-box.svg"),
    "SAMPLE Truffle Box": ("m", "/builder/truffle-box.svg"),
    "SAMPLE Dates Box": ("m", "/builder/dates-box.svg"),
    "SAMPLE Rose Attar": ("s", "/builder/attar.svg"),
    "SAMPLE Photo Frame": ("l", "/builder/photo-frame.svg"),
    "SAMPLE Musk Perfume": ("s", "/builder/perfume.svg"),
}


def upgrade() -> None:
    db = op.get_bind()
    builder_id = db.execute(
        sa.text("SELECT id FROM products WHERE slug = :slug AND builder_kind IS NOT NULL"), {"slug": BUILDER_SLUG}
    ).scalar()
    if builder_id is None:
        return
    if db.execute(
        sa.text("SELECT 1 FROM builder_slots WHERE builder_product_id = :id LIMIT 1"), {"id": builder_id}
    ).first():
        return

    for name, (size, cutout) in ITEMS.items():
        db.execute(
            sa.text(
                "UPDATE builder_components c SET size = :size, cutout_url = :cutout, "
                "cutout_source = 'manual', cutout_status = 'ready' "
                "FROM products p WHERE p.id = c.component_product_id "
                "AND c.builder_product_id = :id AND p.name = :name AND c.cutout_url IS NULL"
            ),
            {"size": size, "cutout": cutout, "id": builder_id, "name": name},
        )
    for order, (label, x, y, size, z, rotation) in enumerate(SLOTS):
        db.execute(
            sa.text(
                "INSERT INTO builder_slots (id, builder_product_id, label, x, y, size, z, rotation, sort_order) "
                "VALUES (:slot_id, :id, :label, :x, :y, :size, :z, :rotation, :order)"
            ),
            {
                "slot_id": uuid.uuid4(), "id": builder_id, "label": label, "x": x, "y": y,
                "size": size, "z": z, "rotation": rotation, "order": order,
            },
        )


def downgrade() -> None:
    # Data only, and the layout may have been edited since: leave it in place.
    pass
