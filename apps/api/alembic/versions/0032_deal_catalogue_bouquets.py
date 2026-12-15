"""put Bouquet Bar's own bouquets in its build-your-own deal, and give the places more room

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-16

Data only, for the "build-your-own-deal" builder.

1. 31 bouquets and rose boxes from the shop's catalogue (migration 0031) become things a buyer can
   pick as the deal's flowers, at their catalogue prices. Each has a cut-out made from its photo
   (apps/web/public/builder/items). Two of the 33 are left out because their photos could not be
   cut out cleanly: the Happy Birthday rose box and the three pink roses held in a hand.
   They are listed first; the older items keep their order after them.
2. The places are spread out so the cake and the flowers are no longer hidden behind the treats.
   A place is only moved if it is still exactly where migrations 0028/0029 put it, so a layout
   changed in the admin is left alone.

It does nothing without the builder, skips products that are missing, and is safe to run twice.
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

BUILDER_SLUG = "build-your-own-deal"
ART = "/builder/items/"

# Catalogue products, all large flower pieces; the cut-out is named after the product.
BOUQUETS = [
    "rose-box-with-heart-balloons",
    "red-rose-bouquet-black-polka-dot",
    "tall-pink-lily-bouquet",
    "heart-rose-box",
    "sunflower-rose-bouquet-red",
    "pink-lily-rose-bouquet",
    "sunflower-teddy-bouquet",
    "red-lily-teddy-bouquet",
    "pink-lily-teddy-bouquet",
    "rose-mixed-flower-bouquet-black",
    "black-white-bouquet-newspaper-wrap",
    "mixed-rose-bouquet-pink",
    "blue-rose-bouquet",
    "pink-lily-gladiolus-bouquet",
    "round-mixed-rose-bouquet-black",
    "red-rose-bouquet-cream",
    "sunflower-bouquet-brown",
    "white-rose-bouquet",
    "white-flower-bouquet-black",
    "pink-rose-bouquet-white",
    "mixed-flower-bouquet-dusty-pink",
    "large-red-rose-bouquet-black",
    "red-white-flower-bouquet-black-cream",
    "red-white-flower-bouquet-white-gold",
    "maroon-white-flower-bouquet-grey",
    "maroon-white-flower-bouquet-red",
    "sunflower-rose-bouquet-black",
    "pink-white-flower-bouquet-pink-polka-dot",
    "sunflower-bouquet-black",
    "chocolate-rose-bouquet-black",
    "pink-rose-bouquet-pink-polka-dot",
]

# label: ((x, y, z) as migrations 0028/0029 left it, (x, y, z) now)
PLACES = {
    "Balloons left": ((0.22, 0.5, 1), (0.2, 0.5, 1)),
    "Balloons right": ((0.78, 0.5, 1), (0.8, 0.5, 1)),
    "Flowers": ((0.22, 0.88, 3), (0.18, 0.85, 3)),
    "Soft toy": ((0.8, 0.9, 4), (0.82, 0.86, 3)),
    "Cake": ((0.5, 0.9, 5), (0.63, 0.93, 5)),
    "Treats": ((0.37, 0.97, 6), (0.41, 0.95, 6)),
    "Treat right": ((0.66, 0.95, 6), (0.8, 0.975, 7)),
}


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    builder_id = scalar("SELECT id FROM products WHERE slug = :s AND builder_kind = 'deal'", s=BUILDER_SLUG)
    if builder_id is None:
        return
    vendor_id = scalar("SELECT vendor_id FROM products WHERE id = :id", id=builder_id)

    # Only the shop's own products go in its builder, so the deal stays one delivery (ADR 0014).
    wanted = [
        (slug, item_id)
        for slug in BOUQUETS
        if (item_id := scalar("SELECT id FROM products WHERE slug = :s AND vendor_id = :v", s=slug, v=vendor_id))
        and not scalar(
            "SELECT 1 FROM builder_components WHERE builder_product_id = :b AND component_product_id = :i",
            b=builder_id, i=item_id,
        )
    ]
    if wanted:
        db.execute(
            sa.text("UPDATE builder_components SET sort_order = sort_order + :n WHERE builder_product_id = :b"),
            {"n": len(wanted), "b": builder_id},
        )
    for order, (slug, item_id) in enumerate(wanted):
        db.execute(
            sa.text(
                "INSERT INTO builder_components (id, builder_product_id, component_product_id, role, max_qty, "
                "sort_order, size, cutout_url, cutout_source, cutout_status) VALUES "
                "(:id, :builder, :item, 'flowers', 1, :order, 'l', :cutout, 'manual', 'ready')"
            ),
            {"id": uuid.uuid4(), "builder": builder_id, "item": item_id, "order": order, "cutout": f"{ART}{slug}.webp"},
        )

    for label, ((x0, y0, z0), (x1, y1, z1)) in PLACES.items():
        db.execute(
            sa.text(
                "UPDATE builder_slots SET x = :x1, y = :y1, z = :z1 WHERE builder_product_id = :b AND label = :label "
                "AND abs(x - :x0) < 0.001 AND abs(y - :y0) < 0.001 AND z = :z0"
            ),
            {"b": builder_id, "label": label, "x0": x0, "y0": y0, "z0": z0, "x1": x1, "y1": y1, "z1": z1},
        )


def downgrade() -> None:
    # Data only, and the builder may have been edited since: leave it in place.
    pass
