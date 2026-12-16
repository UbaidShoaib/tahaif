"""put 18 Layers cakes in the build-your-own deal

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-16

Data only, for the "build-your-own-deal" builder.

18 of the bakery's cakes (migration 0030) become cakes a buyer can pick, at their catalogue
prices, each with a cut-out made from its photo (apps/web/public/builder/items). The other six
are left out because their photos are taken from above or show the tin, and do not sit on a
counter. They are listed ahead of the older cake items.

The cakes belong to another shop than the builder. That is allowed since the ADR 0014 addendum of
this date: the builder's shop collects them and delivers the deal itself, so a cake only goes in
when it is delivered in a city the builder is.

It does nothing without the builder, skips cakes that are missing or hidden, and is safe to run twice.
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

BUILDER_SLUG = "build-your-own-deal"
ART = "/builder/items/"

# Catalogue products, all medium cake pieces; the cut-out is named after the product.
CAKES = [
    "layers-lotus-cake",
    "layers-ferrero-rocher-cake",
    "layers-three-milk-cake",
    "layers-nutella-cake",
    "layers-pistachio-cake",
    "layers-raffaello-cake",
    "layers-salted-caramel-cake",
    "layers-belgian-malt-cake",
    "layers-dairy-milk-cake",
    "layers-hersheys-cake",
    "layers-ferrero-classic-cake",
    "layers-heaven-cake",
    "layers-coffee-cake",
    "layers-honey-cake",
    "layers-london-cheesecake",
    "layers-lotus-three-milk-cake",
    "layers-pistachio-three-milk-cake",
    "layers-parisian-7-layers-cake",
]

DELIVERED_TOGETHER = """
SELECT p.id FROM products p
WHERE p.slug = :s AND p.is_active AND p.builder_kind IS NULL
  AND EXISTS (
    SELECT 1 FROM product_cities theirs
    JOIN product_cities ours ON ours.city_id = theirs.city_id
    WHERE theirs.product_id = p.id AND theirs.is_available
      AND ours.product_id = :b AND ours.is_available
  )
"""


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    builder_id = scalar("SELECT id FROM products WHERE slug = :s AND builder_kind = 'deal'", s=BUILDER_SLUG)
    if builder_id is None:
        return

    wanted = [
        (slug, item_id)
        for slug in CAKES
        if (item_id := scalar(DELIVERED_TOGETHER, s=slug, b=builder_id))
        and not scalar(
            "SELECT 1 FROM builder_components WHERE builder_product_id = :b AND component_product_id = :i",
            b=builder_id, i=item_id,
        )
    ]
    if not wanted:
        return

    # Ahead of the cakes already there, or at the end when there are none.
    first = scalar(
        "SELECT COALESCE((SELECT min(sort_order) FROM builder_components WHERE builder_product_id = :b "
        "AND role = 'cake'), (SELECT COALESCE(max(sort_order), -1) + 1 FROM builder_components "
        "WHERE builder_product_id = :b))",
        b=builder_id,
    )
    assert isinstance(first, int)
    db.execute(
        sa.text(
            "UPDATE builder_components SET sort_order = sort_order + :n "
            "WHERE builder_product_id = :b AND sort_order >= :first"
        ),
        {"n": len(wanted), "b": builder_id, "first": first},
    )
    for offset, (slug, item_id) in enumerate(wanted):
        db.execute(
            sa.text(
                "INSERT INTO builder_components (id, builder_product_id, component_product_id, role, max_qty, "
                "sort_order, size, cutout_url, cutout_source, cutout_status) VALUES "
                "(:id, :builder, :item, 'cake', 1, :order, 'm', :cutout, 'manual', 'ready')"
            ),
            {
                "id": uuid.uuid4(), "builder": builder_id, "item": item_id,
                "order": first + offset, "cutout": f"{ART}{slug}.webp",
            },
        )


def downgrade() -> None:
    # Data only, and the builder may have been edited since: leave it in place.
    pass
